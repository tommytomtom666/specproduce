"""Release lock for production orders and cost per agent and step."""
import json
from unittest import mock

from langchain_core.messages import AIMessage

from .ai import costs
from .pipeline import workflow
from .production import production
from .models import Order, Usage, Version
from . import tests

RED = {"id": "A1", "kind": "F", "text": "Carries 300 N", "status": "violated", "metric": "fem_arm_safety", "op": ">=", "target": 1.5, "actual": 1.2}
WISH = RED | {"id": "A2", "kind": "W", "text": "Light"}
TRIAL = {"id": "A3", "kind": "M", "text": "Quiet enough", "status": "trial"}


class ReleaseLock(tests.Basis):
    SHEET_METAL = tests.Production.SHEET_METAL

    def order(self, *checks, status="done", **m):
        v = tests.Production.order(self)
        old = v.data("measurement.json")
        (v.folder / "measurement.json").write_text(json.dumps(old | {"checks": list(checks)} | m), encoding="utf-8")
        Version.objects.filter(pk=v.pk).update(status=status)
        production.put_choice(v.design, "K02", process=["milling"])
        v.refresh_from_db()
        return v

    def release(self, v, **data):
        return self.client.post(f"/version/{v.pk}/order", {"qty": 1, **data})

    def test_violated_requirement_blocks_the_release(self):
        for status in ("done", "deviation"):
            v = self.order(RED, WISH, status=status)
            self.assertContains(self.client.get(f"/version/{v.pk}/process_plan"), "disabled")
            r = self.release(v, confirmed="on")   # a tick does not get around it either
            self.assertContains(r, "Carries 300 N (actual 1.2, target &gt;= 1.5)")
            self.assertNotContains(r, "Light")
        v = self.order(RED | {"status": "missing", "actual": None})
        self.assertContains(self.release(v), "no measured value")
        self.assertEqual(Order.objects.count(), 0)

    def test_wish_does_not_block(self):
        self.assertIn("HX-Redirect", self.release(self.order(WISH, RED | {"status": "met"})))

    def test_invalid_or_unfinished_model(self):
        for kw in ({"valid": False, "invalid_parts": ["K01.1"]}, {"status": "error"}, {"status": "model"}):
            with self.assertRaises(production.NotReleasable):
                production.release_version(self.order(**kw), 1, confirmed=True)

    def test_what_no_test_verifies_needs_a_person(self):
        v = self.order(TRIAL, RED | {"status": "met"})
        r = self.release(v)
        self.assertContains(r, "Quiet enough")
        self.assertContains(r, 'name="confirmed"')
        self.assertEqual(Order.objects.count(), 0)
        self.assertIn("HX-Redirect", self.release(v, confirmed="on"))
        a = Order.objects.get()
        self.assertEqual(a.confirmed, [{"id": "A3", "text": "Quiet enough"}])
        self.assertContains(self.client.get(f"/order/{a.number}/"), "Confirmed by hand")

    def test_critical_defect_of_the_acceptance(self):
        v = self.order()
        defect = {"severity": "critical", "site": "K01", "findings": "Hand can get into the fan", "correction": "Guard"}
        write = lambda model: (v.folder / "acceptance.json").write_text(json.dumps({"model": model, "rounds": [{"defects": [defect], "visual_verdicts": [], "pending": []}]}))  # noqa: E731
        write(v.fingerprint())
        self.assertContains(self.release(v), "Hand can get into the fan")
        write("another model")
        self.assertIn("HX-Redirect", self.release(v))


class Costs(tests.Basis):
    def test_estimate(self):
        u = {"input_tokens": 1_600_000, "output_tokens": 100_000, "input_token_details": {"cache_read": 1_000_000, "cache_creation": 0, "ephemeral_5m_input_tokens": 200_000}}
        self.assertEqual(costs.split(u), {"fresh": 400_000, "cache_written": 200_000, "cache_read": 1_000_000, "output": 100_000})
        v = self.version()
        for _ in range(2):
            costs.record(v, 1, "analysis", "Analysis agent", u, "claude-opus-5-6")
        r = Usage.objects.get()
        self.assertEqual((r.calls, r.fresh), (2, 800_000))
        self.assertAlmostEqual(r.dollars, 2 * (1.6 + 1.0 + 0.2 + 2.0))
        with self.settings(SPECPRODUCE_PRICES="1,1,1,1"):
            self.assertEqual(costs.price("claude-opus-5-6"), (1, 1, 1, 1))
        self.assertEqual(costs.price("anthropic/claude-opus-5.6")[0], 4)
        self.assertEqual(costs.price("moonshotai/kimi-k3.1-pro")[3], 10)
        costs.record(v, 2, "B1", "Code agent", u, "a/something-new-20261023", billed=0.5)   # the amount from the provider needs no price list
        self.assertEqual((costs.overview(v)["incomplete"], round(costs.overview(v)["dollars"], 2)), (False, 10.1))
        self.assertEqual(costs.overview(v)["agents"][1]["model"], "a/something-new")
        costs.record(v, 2, "B1", "Code agent", u, "a/something-new")
        self.assertTrue(costs.overview(v)["incomplete"])

    def test_sub_agent_has_its_own_row(self):
        say = lambda text="", *tools: AIMessage(text, tool_calls=[{"name": n, "args": a, "id": str(i)} for i, (n, a) in enumerate(tools)],  # noqa: E731
                                                usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}, response_metadata={"model_name": "claude-opus-5-6"})
        run = [(False, [say("", ("task", {"subagent_type": "concept-reviewer"}))]), (True, [say("Finding")]), (False, [say("Done")])]
        v = self.version()
        with mock.patch.object(workflow, "_steps_start", return_value=iter(run)):
            self.assertEqual(workflow._drive(None, "x", v, 1, "analysis"), "Done")
        self.assertEqual({(r.agent, r.step, r.calls) for r in Usage.objects.all()}, {("Analysis agent", "analysis", 2), ("Concept reviewer", "analysis", 1)})
        page = self.client.get(f"/design/{v.design_id}/")
        self.assertContains(page, "Concept reviewer")
        self.assertContains(page, "for this version")
