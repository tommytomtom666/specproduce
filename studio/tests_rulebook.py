"""Rulebook: calculation core, pages, configurator, check on the model and handover to the agents. Without API calls."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from .ai import agents
from .design import extract, knowledge
from .engine import execution, parts
from .pipeline import workflow
from .spec import configurator, rule_overview, rulebook, specification
from .cad import rules as core
from .models import Design, Project
from .tests import ANALYSIS, SPEC, Basis, Playbook, write

TABLE = Path(__file__).parent / "example" / "7_rule_table"


def rule(nr, when, then, **more):
    v = lambda listing: [dict(zip(("quantity", "op", "value"), x)) for x in listing]  # noqa: E731
    return {"id": f"RB-{nr:02d}", "name": f"Rule {nr}", "when": v(when), "then": v(then)} | more


def param(name, start, end, **more):
    return {"name": name, "min": start, "max": end, "description": name} | more


class Choices(SimpleTestCase):
    """A whole number with names: a list in the configurator, and rules speak of the names."""
    HEATER = param("heater", 1, 3, integer=True, value=1, unit="", choices=["Water coil", "Electric heater", "Rotary wheel"])
    BOTH = param("both", 0, 1, integer=True, value=0, unit="", choices=["Supply air only", "Combined unit"])
    SPEC_ = {"designation": "Unit", "parameter": [HEATER, BOTH], "requirements": []}

    def test_configurator_offers_a_list(self):
        k = configurator.from_specification(self.SPEC_)
        fields = {f["name"]: f for g in configurator.view(k, self.SPEC_) for f in g["fields"]}
        self.assertEqual([(a["value"], a["name"]) for a in fields["heater"]["choices"]], [(1, "Water coil"), (2, "Electric heater"), (3, "Rotary wheel")])
        self.assertFalse(fields["both"]["option"])   # a list with two names, no Yes and No
        with self.assertRaises(ValueError):
            configurator.adopt(self.SPEC_, {"heater": "2.5"}, k)

    def test_rules_keep_to_the_list_and_every_choice_is_tried(self):
        r = [rule(1, [("both", "==", 1)], [("heater", ">=", 3)])]
        self.assertEqual(core.solve(r, {"heater": 1, "both": 1}, self.SPEC_["parameter"], {})[0]["heater"], 3)
        self.assertEqual(rulebook.amount(self.HEATER, 3), "Rotary wheel")
        tried = [{"when": {"heater": 2, "both": 1}}]
        self.assertEqual(specification.untested_options(self.SPEC_ | {"requirements": [{"scenarios": tried}]}), ["No scenario ever switches heater to Rotary wheel. Every new option needs a requirement with the method scenario"])


class Core(SimpleTestCase):
    P = [param("length", 800, 2400), param("props", 0, 2, integer=True), param("thickness", 16, 28)]
    W = {"length": 1200, "props": 0, "thickness": 19}

    def solve(self, rules, **wish):
        return core.solve(rules, self.W | wish, self.P, {"thickness": [16, 19, 22, 25]})[0]

    def test_threshold_chain_and_selection(self):
        r = [rule(1, [("length", ">", 1500)], [("props", ">=", 1)]), rule(2, [("props", ">=", 1)], [("thickness", ">=", 20)])]
        self.assertEqual(self.solve(r, length=1500), self.W | {"length": 1500})
        self.assertEqual(self.solve(r, length=1501), {"length": 1501, "props": 1, "thickness": 22})   # next value of the selection
        self.assertEqual(self.solve(r, length=1501, props=2)["props"], 2)   # more than required stays

    def test_formula(self):
        r = [rule(1, [], [("props", ">=", "round_up(length / 900) - 1")])]
        self.assertEqual([self.solve(r, length=x)["props"] for x in (900, 901, 1800, 1801)], [0, 1, 1, 2])
        for evil in ("__import__('os')", "length ** 2", "length.real", "min(length)", "1 +", "open(length)"):
            with self.assertRaises(ValueError):
                core.names(evil)

    def test_contradiction(self):
        for r, text in (([rule(1, [], [("thickness", ">=", 25)]), rule(2, [], [("thickness", "<=", 19)])], "contradict each other"),
                        ([rule(1, [], [("props", ">=", 3)])], "this model can do 0 to 2"),
                        ([rule(1, [("thickness", ">=", 19)], [("thickness", "<=", 16)])], "no stable solution")):
            with self.assertRaisesMessage(core.Contradiction, text):
                self.solve(r)

    def test_check_spec_am_model(self):
        r = [rule(1, [("length", ">", 1000)], [("mass_kg", "<=", 25), ("fem_x_safety", ">=", 2)], design="Table"), rule(2, [("length", ">", 2000)], [("mass_kg", "<=", 1)]),
             rule(3, [], [("exists_es_not", "<=", 1)])]
        self.assertEqual([z["status"] for z in core.check(r, self.W, {"mass_kg": 30}, True)], ["violated", "pending", "manual"])
        self.assertEqual([z["status"] for z in core.check(r, self.W, {"mass_kg": 20})], ["met", "missing", "manual"])


    def test_forbidden_combination(self):
        r = [rule(1, [("length", ">", 2000), ("thickness", "<", 19)], [], forbid=True, text="Too thin for this length")]
        self.assertEqual(self.solve(r, length=2000, thickness=16)["thickness"], 16)
        with self.assertRaisesMessage(core.Contradiction, "Too thin for this length"):
            self.solve(r, length=2001, thickness=16)
        heavy = [rule(1, [("mass_kg", ">", 25)], [], forbid=True)]
        self.assertEqual([(z["status"], z["op"], z["target"]) for z in core.check(heavy, self.W, {"mass_kg": 30})], [("violated", "<=", 25)])
        self.assertEqual(core.check(heavy, self.W, {"mass_kg": 20}), [])

    def test_what_is_still_possible(self):
        r = [rule(1, [("length", ">", 1500), ("thickness", "<", 19)], [], forbid=True), rule(2, [("length", ">", 1800)], [("props", ">=", 1)]), rule(3, [("length", ">", "1900.5")], [("thickness", "<=", 22)])]
        length, props, thick = ({"name": p["name"], "min": p["min"], "max": p["max"], "integer": p.get("integer")} for p in self.P)
        left = lambda f, **w: core.possible(r, self.W | w, self.P, f, {"thickness": [16, 19, 22, 25]})  # noqa: E731
        thick["selection"] = [16, 19, 22, 25]
        self.assertIsNone(left(length))
        self.assertEqual(left(length, thickness=16), {"min": 800, "max": 1500})
        self.assertEqual(left(thick, length=1600), {"options": [19, 22, 25]})
        self.assertEqual(left(thick, length=2000), {"options": [19, 22]})
        self.assertIsNone(left(props))
        self.assertEqual(left(props, length=1900), {"options": [1, 2]})

    def test_functions(self):
        self.assertEqual(core.calculate("sqrt(abs(0 - 16)) + max(1, 2)", {}), 6)
        with self.assertRaises(core.Contradiction):
            core.calculate("sqrt(0 - 1)", {})
        for bad in ("round_up(1, 2)", "sqrt(1, 2)", "max(1)"):
            with self.assertRaises(ValueError):
                core.names(bad)


class Page(Basis):
    FORM = {"name": "Thick panel", "when_quantity": ["width", ""], "when_op": [">", ">"], "when_value": ["100,5", ""],
            "then_quantity": ["thickness", ""], "then_op": [">=", ">="], "then_value": ["6", ""], "active": "on", "assumption": "on"}

    def test_create_new_change_delete(self):
        p = Project.create_new("P")
        url = f"/project/{p.pk}/rulebook"
        self.assertContains(self.client.get(url), "No rules yet")
        self.client.post(url + "/store", self.FORM)
        self.assertEqual(rulebook.load(p).rules[0].when[0].value, 100.5)
        r = self.client.get(url)
        self.assertContains(r, "above 100.5")
        self.assertContains(r, "1 rule is based")
        self.assertContains(self.client.get(url + "?rule=RB-01"), 'value="100.5"')
        self.client.post(url + "/store", self.FORM | {"id": "RB-01", "name": "New name", "design": "Another part"})
        self.assertEqual([(r.id, r.name) for r in rulebook.load(p).rules], [("RB-01", "New name")])
        self.assertEqual(rulebook.for_(Design.objects.create(project=p, title="x", description="x")), [])   # applies only to another design
        r = self.client.post(url + "/store", self.FORM | {"then_value": ["thickness ** 2", ""]})
        self.assertContains(r, "may contain only numbers", status_code=400)
        self.assertContains(r, "thickness ** 2", status_code=400)   # Input is kept
        self.assertContains(self.client.post(url + ".yaml", {"text": "rules: [{id: x}]"}), "Not saved", status_code=400)
        self.client.post(url + "/delete", {"id": "RB-01"})
        self.assertEqual(rulebook.load(p).rules, [])
        rulebook.file(p).write_text("rules: [", encoding="utf-8")
        self.assertContains(self.client.get(url), "The rulebook is faulty")


class Configure(Basis):
    def test_rule_puts_ein_and_takes_go_back(self):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        spec = v.data("spec.json")
        a, b = [p for p in spec["parameter"] if p["min"] < p["value"] < p["max"]][:2]
        limit, target = (a["value"] + a["max"]) / 2, (b["value"] + b["max"]) / 2
        book = rulebook.Rulebook(rules=[rule(1, [(a["name"], ">", limit)], [(b["name"], ">=", target)]), rule(2, [], [("mass_kg", "<=", 0.0001)])])
        rulebook.save(v.design.project, book)
        self.assertContains(self.client.get(f"/project/{v.design.project_id}/"), "has changed since version 1")
        # Preview: note at the field and one line per rule
        r = self.client.post(f"/version/{v.pk}/preview", {a["name"]: a["max"]}, headers={"HX-Request": "true"})
        self.assertContains(r, "The rulebook applies")
        self.assertContains(r, f'id="rule-{b["name"]}" hx-swap-oob="true"')
        self.assertContains(r, "Will be built as")
        # New version: set, checked on the model and named in the text
        self.addCleanup(setattr, workflow, "launch", workflow.launch)
        workflow.launch = lambda *a, **k: None
        self.client.post(f"/version/{v.pk}/parameter", {a["name"]: a["max"]})
        n = v.design.versions.last()
        values = lambda x: {p["name"]: p["value"] for p in x.data("spec.json")["parameter"]}  # noqa: E731
        self.assertEqual((n.number, values(n)[b["name"]]), (2, target))
        self.assertIn("(rulebook)", n.instruction)
        m = execution.quick_build(n.folder)
        self.assertEqual({p["id"]: p["status"] for p in m["checks"] if p.get("rule")}, {"RB-01": "met", "RB-02": "violated"})
        self.assertIn("RB-02", [p["id"] for p in execution.violated(m)])
        # When the condition is gone again, the original value applies
        res = rulebook.new_dimensions(n, {a["name"]: a["value"]})
        self.assertEqual({p["name"]: p["value"] for p in res.spec["parameter"]}, values(v))
        # Impossible to meet: message instead of a build
        rulebook.save(v.design.project, rulebook.Rulebook(rules=[rule(1, [], [(b["name"], ">=", b["max"] + 1)])]))
        self.assertContains(self.client.post(f"/version/{v.pk}/preview", {}), "this model can")
        self.assertEqual(self.client.post(f"/version/{v.pk}/parameter", {}).status_code, 400)
        self.assertEqual(self.client.get(f"/project/{v.design.project_id}/").status_code, 200)


class Precise(Basis):
    """Combinations that are not offered, hidden fields, trying out a rule, a sentence becomes a rule."""
    def built(self):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        return v, {p["name"]: p for p in v.data("spec.json")["parameter"]}

    def test_old_rules_stay_the_same(self):
        self.assertEqual(set(rulebook.Rule(**rule(1, [], [("a", ">=", 1)])).model_dump()) & {"forbid", "hide"}, set())
        for bad in ({"forbid": True}, {"when": [{"quantity": "a", "op": ">", "value": 1}], "forbid": True, "hide": ["b"]}):
            with self.assertRaises(ValueError):
                rulebook.Rule(**rule(1, [], []) | bad)

    def test_forbid_and_hide_in_the_configurator(self):
        v, p = self.built()
        url, w = f"/project/{v.design.project_id}/rulebook", p["width"]
        limit = (w["value"] + w["max"]) / 2
        form = {"name": "Not that wide", "text": "Too wide for the drill", "when_quantity": ["width"], "when_op": [">"], "when_value": [str(limit)], "then_quantity": [""], "then_op": [">="], "then_value": [""], "active": "on"}
        r = self.client.post(url + "/try", form | {"forbid": "on"})
        self.assertContains(r, "random settings")
        self.assertEqual(rulebook.load(v.design.project).rules, [])   # trying out saves nothing
        self.client.post(url + "/store", form | {"forbid": "on"})
        self.client.post(url + "/store", form | {"name": "Hide", "when_quantity": [], "when_op": [], "when_value": [], "then_quantity": ["depth"], "then_op": ["hidden"]})
        a, b = rulebook.load(v.design.project).rules
        self.assertEqual((a.forbid, b.hide, b.then), (True, ["depth"], []))
        page = self.client.get(url)
        self.assertContains(page, "This combination is not offered")
        self.assertContains(page, "is not shown")
        self.assertContains(self.client.get(url + "?rule=RB-02"), '<option value="hidden" selected>')
        page = self.client.get(f"/project/{v.design.project_id}/")
        self.assertContains(page, 'id="rule-depth"  data-hidden')
        self.assertContains(page, f"Now possible: {w['min']:g} to {limit:g} mm")
        r = self.client.post(f"/version/{v.pk}/preview", {"width": w["max"]}, headers={"HX-Request": "true"})
        self.assertContains(r, "Too wide for the drill")
        self.assertContains(r, f"Now possible: {w['min']:g} to {limit:g} mm")
        self.assertEqual(self.client.post(f"/version/{v.pk}/parameter", {"width": w["max"]}).status_code, 400)

    def test_trial_names_conflicts_and_unknown_quantities(self):
        v, p = self.built()
        w = p["width"]
        project = v.design.project
        rulebook.save(project, rulebook.Rulebook(rules=[rule(1, [], [("width", "<=", w["value"])])]))
        x, = rulebook.trial(project, rulebook.Rule(**rule(2, [("depth", ">", p["depth"]["value"])], [("width", ">=", w["max"])])))
        self.assertIn("contradict", x["conflict"])
        self.assertTrue(0 < x["blocked"] < 100)
        x, = rulebook.trial(project, rulebook.Rule(**rule(2, [("moon", ">", 1)], [("width", ">=", 1)])))
        self.assertEqual(x["unknown"], ["moon"])
        x, = rulebook.trial(project, rulebook.Rule(**rule(2, [], [], hide=["mass_kg"])))
        self.assertEqual(x["not_parameter"], ["mass_kg"])

    def test_overview_shows_tree_and_what_is_wrong(self):
        v, p = self.built()
        url, project = f"/project/{v.design.project_id}/rulebook", v.design.project
        save = lambda *rules: rulebook.save(project, rulebook.Rulebook(rules=[rulebook.Rule(**r) for r in rules]))  # noqa: E731
        save(rule(1, [("width", ">", 60)], [("thickness", ">=", 5)]))
        r = self.client.get(url)
        self.assertContains(r, 'id="RB-01"')
        self.assertContains(r, "All rules fit together.")
        save(rule(1, [("width", ">", 60)], [("thickness", ">=", 5)]), rule(2, [("width", ">", 60)], [("thickness", ">=", 5)]), rule(3, [("widht", ">", 60)], [("thickness", ">=", 5)]),
             rule(4, [("width", ">", 99999)], [("thickness", ">=", 5)]), rule(5, [("width", ">", 70)], [("thickness", "<=", 4)]), rule(6, [], [("thickness", ">=", 4)], design="Gone"), rule(7, [], [("fem_lug_safety", ">=", 2)]))
        report = rule_overview.check(project, rulebook.load(project), rulebook.sizes(project))
        found = {n: " ".join(t) for n, t in report.by_rule().items()}
        for n, text in (("RB-02", "says the same as RB-01"), ("RB-03", "uses widht"), ("RB-04", "never applies, "), ("RB-05", "contradict each other"), ("RB-06", "does not exist")):
            self.assertIn(text, found[n])
        self.assertNotIn("RB-07", found)
        self.assertLess(report.offered, 100)
        self.assertContains(self.client.get(url + "?view=table"), "please check")
        self.assertContains(self.client.post(url + "/store", Page.FORM | {"when_value": ["1.500", ""]}), "can be read in two ways", status_code=400)
        self.assertContains(self.client.post(url + "/store", Page.FORM | {"when_quantity": ["Width", ""]}), "Width is not a name of a quantity", status_code=400)

    def test_a_sentence_fills_in_the_form(self):
        v, p = self.built()
        url = f"/project/{v.design.project_id}/rulebook"
        row = rulebook.SuggestedRow(quantity="width", op=">", value="85,5")
        a = rulebook.RuleSuggestion(possible=True, understood="I took 5 mm.", name="Wide needs thick", text="Wide ones are thicker.", when=[row], then=[rulebook.SuggestedRow(quantity="thickness", op=">=", value="5")],
                                    forbid=False, hide=[], reason="", limit_assumed=True)

        def ask(answer):
            chain = mock.Mock(with_structured_output=lambda *a, **k: mock.Mock(invoke=lambda m: answer))
            with mock.patch.object(agents, "key_present", return_value=True), mock.patch.object(agents, "language_model", return_value=chain):
                return self.client.post(url + "/suggest", {"text": "wide brackets need 5 mm"})
        r = ask(a)
        for t in ("I took 5 mm.", 'value="85.5"', "Wide needs thick", "random settings"):
            self.assertContains(r, t)
        self.assertEqual(rulebook.load(v.design.project).rules, [])
        self.assertContains(ask(a.model_copy(update={"then": [], "forbid": True, "when": []})), "condition is missing", status_code=400)
        self.assertContains(ask(a.model_copy(update={"possible": False, "understood": "There is no colour."})), "There is no colour.")
        with mock.patch.object(agents, "key_present", return_value=False):
            self.assertContains(self.client.post(url + "/suggest", {"text": "wide brackets"}), "Without an API key", status_code=400)


class Agents(Basis):
    def job(self, *rules):
        v = self.version(release_needed=True)
        rulebook.save(v.design.project, rulebook.Rulebook(rules=list(rules)))
        d = Playbook(steps=[write("/analysis.md", ANALYSIS), write("/spec.json", SPEC), ("specification_checking", {}), "Done.", "Stays like this.", "Stays like this."])   # two attempts at rework
        workflow.run_pass(v, llm=d)
        v.refresh_from_db()
        return v, str(d.seen)

    def test_rules_bind_den_agents(self):
        p = json.loads(SPEC)["parameter"][0]
        v, read_ = self.job(rule(1, [], [(p["name"], ">=", p["max"])]), rule(2, [("length_exists_es_not", ">", 1)], [("x", ">=", 1)]))
        self.assertIn("according to the rules it must be", read_)
        self.assertIn("use exactly these names", read_)
        self.assertEqual(v.status, "error")
        self.assertIn("does not comply with the rulebook", v.error)
        v, _ = self.job(rule(1, [], [(p["name"], "<=", p["max"])]))
        self.assertEqual(v.status, "release", v.error)

    def test_rules_im_extract(self):
        """The code agent only reads extracts, the rules must be in every one of them."""
        v = self.filled()
        rulebook.write(v.folder, [rule(1, [], [("thickness", ">=", 5)])])
        for text in (extract.whole(v), extract.for_whole(v, {}), extract.look_up(v, ["RB-01"])):
            self.assertIn('"id":"RB-01"', text)
        rulebook.save(v.design.project, rulebook.Rulebook(rules=[rule(1, [], [("thickness", ">=", 5.5)])]))
        n = workflow.create_version(v.design, "Note", v, targeted=True)
        self.assertEqual(rulebook.state(n)["rules"], rulebook.for_(v.design))   # notes, too, follow the rulebook of today
        rulebook.write(n.folder, [rule(1, [], [("thickness", ">=", 6)]), rule(2, [], [("thickness", "<=", 9)])])
        self.assertEqual([z.split(":")[0] for z in extract.rules_difference(v, n).splitlines()], ["- Rule RB-01 changed", "- Rule RB-02 new"])
        self.assertEqual(extract.rules_difference(v, v), "")

    def test_new_doc_project_adopts_rules(self):
        a, b = Project.create_new("A"), Project.create_new("B")
        rulebook.save(a, rulebook.Rulebook(rules=[rule(1, [], [("thickness", ">=", 5)])]))
        knowledge.copy_in_project(a, b)
        self.assertEqual(rulebook.load(b), rulebook.load(a))


class Swapping(Basis):
    """Rulebook and article swap in the same change."""
    def test_article_and_rule_together(self):
        folder = Path(__file__).parent / "example" / "6_linear_axis"
        v = self.version()
        shutil.copytree(folder / "parts", v.design.project.folder / "parts", dirs_exist_ok=True)
        parts.pass_along(v)
        for n in ("spec.json", "model.py"):
            shutil.copy2(folder / n, v.folder / n)
        p = next(x for x in v.data("spec.json")["parameter"] if x["value"] < x["max"])
        rulebook.save(v.design.project, rulebook.Rulebook(rules=[rule(1, [], [(p["name"], ">=", p["max"])])]))
        self.addCleanup(setattr, workflow, "launch", workflow.launch)
        workflow.launch = lambda *a, **k: None
        self.client.post(f"/version/{v.pk}/parameter", {"article-K08": "23HS22-2804S"})
        n = v.design.versions.last()
        spec = n.data("spec.json")
        self.assertEqual({x["name"]: x["value"] for x in spec["parameter"]}[p["name"]], p["max"])
        self.assertEqual({k["id"]: k.get("article") for k in spec["components"]}["K08"], "23HS22-2804S")
        self.assertIn("(rulebook)", n.instruction)
        self.assertIn("Components: K08", n.instruction)
        self.assertEqual(rulebook.state(n)["wish"], {p["name"]: p["value"]})


class Table(Basis):
    """Example: new dimensions turn a table into one with centre supports and a split top."""
    def build_version(self, name, **mass):
        text = (TABLE / "spec.json").read_text(encoding="utf-8")
        specification.load(text)
        k = configurator.lies((TABLE / "configurator.yaml").read_text(encoding="utf-8"))
        rules = [r.model_dump() for r in rulebook.lies((TABLE / "rulebook.yaml").read_text(encoding="utf-8")).rules]
        spec, _ = configurator.adopt(json.loads(text), mass, k)
        values, _ = core.solve(rules, {p["name"]: p["value"] for p in spec["parameter"]}, spec["parameter"], {f.parameter: f.selection for g in k.groups for f in g.fields if f.selection})
        for p in spec["parameter"]:
            p["value"] = values[p["name"]]
        o = self.tmp / name
        o.mkdir()
        shutil.copy2(TABLE / "model.py", o)
        (o / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        rulebook.write(o, rules)
        subprocess.run([sys.executable, "-I", str(execution.WORKER), str(o), "--preview"], check=True)
        m = json.loads((o / "measurement.json").read_text(encoding="utf-8"))
        self.assertTrue(m["ok"], m.get("error"))
        return values, m, {z["id"]: z["qty"] for z in m["bom"]}

    def test_rulebook_added_and_splits(self):
        _, m, qty = self.build_version("short")
        self.assertNotIn("K07", qty)
        self.assertEqual(execution.violated(m), [])
        values, m, qty = self.build_version("mean", length=1600)
        self.assertEqual((qty["K07"], qty["K01"], values["crosses"]), (1, 1, 2))
        self.assertEqual(execution.violated(m), [])
        values, m, qty = self.build_version("long", length=2400, width=800)
        self.assertEqual((qty["K07"], qty["K01"], values["thickness"]), (2, 2, 22))
        self.assertEqual(execution.violated(m), [])
        self.assertEqual({p["status"] for p in m["checks"] if p.get("rule")}, {"met", "pending"})   # open: FEM at the joint
        _, m, _ = self.build_version("heavy", length=2000, width=900, thickness=28)
        self.assertEqual([p["id"] for p in execution.violated(m)], ["RB-07"])

    def test_empty_ones_component_only_with_optional(self):
        o = self.tmp / "x"
        o.mkdir()
        shutil.copy2(TABLE / "model.py", o)
        spec = json.loads((TABLE / "spec.json").read_text(encoding="utf-8"))
        spec["components"][-1].pop("optional")
        (o / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        self.assertIn("optional: true", execution.quick_build(o)["error"])


class Overview(SimpleTestCase):
    """The tree from the trigger to what follows."""
    def outline(self, rules):
        go = lambda n: (n.rule["id"] + ("*" if n.again else ""), [go(x) for x in n.sets_off])  # noqa: E731
        return {b.quantity: [go(n) for n in b.rules] for b in rule_overview.tree(rules, {"length": "Table length, mm"})}

    def test_a_chain_hangs_below_its_trigger(self):
        rules = [rule(3, [("parts", ">=", 2)], [("supports", ">=", 2)]), rule(2, [("length", ">", 2000)], [("parts", ">=", 2)]), rule(1, [("length", ">", 1500)], [("supports", ">=", 1)]), rule(4, [], [("mass_kg", "<=", 25)]),
                 rule(5, [("parts", "<=", 1)], [("crosses", ">=", 2)])]
        self.assertEqual(self.outline(rules), {"length": [("RB-01", []), ("RB-02", [("RB-03", [])])], "parts": [("RB-05", [])], "": [("RB-04", [])]})
        b = rule_overview.tree(rules, {"length": "Table length, mm"})[0]
        self.assertEqual((b.title, b.rules[0].when, b.rules[0].then), ("Table length", ["above 1500 mm"], ["Supports at least 1"]))

    def test_circles_end_and_several_triggers_refer(self):
        ring = [rule(1, [("a", ">", 1)], [("b", ">=", 2)]), rule(2, [("b", ">", 1)], [("a", ">=", 2)])]
        self.assertEqual(self.outline(ring), {"a": [("RB-01", [("RB-02", [])])]})
        two = [rule(1, [("a", ">", 1)], [("c", ">=", 2)]), rule(2, [("b", ">", 1)], [("c", ">=", 3)]), rule(3, [("c", ">", 1)], [("d", ">=", 2)])]
        self.assertEqual(self.outline(two), {"a": [("RB-01", [("RB-03", [])])], "b": [("RB-02", [("RB-03*", [])])]})
        off = [two[0], two[2] | {"active": False}]
        self.assertEqual(self.outline(off), {"a": [("RB-01", [])], "c": [("RB-03", [])]})

    def test_what_sets_off_what(self):
        for a, b, yes in (((">=", 2), (">", 2), False), ((">=", 2), (">=", 2), True), (("<=", 5), (">", 2), False), (("<=", 5), ("<", 9), True), (("==", 3), ("==", 3), True), ((">=", "x / 2"), (">", 9), True)):
            self.assertEqual(rule_overview.triggers({"quantity": "q", "op": a[0], "value": a[1]}, {"quantity": "q", "op": b[0], "value": b[1]}), yes, (a, b))
