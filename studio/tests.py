"""Tests without real API calls. The language model is replaced by a fixed script, everything else really runs."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from . import jobs
from .ai import agents, conversation, language_models, prompts, tools
from .design import extract, knowledge, versions
from .electronics import controls
from .engine import execution, parts, postprocessing, preview
from .pipeline import workflow
from .production import production
from .spec import configurator, specification
from .web import api, views
from .cad import image
from .cad.code_check import check
from .models import AIModel, WorkStep, Order, Design, Project, Version

EX = Path(__file__).parent / "example" / "1_mounting_bracket"
ANALYSIS, SPEC, CODE = ((EX / n).read_text(encoding="utf-8") for n in ("analysis.md", "spec.json", "model.py"))


CREDIT = agents.credit   # the tests must not ask OpenRouter


class Playbook(BaseChatModel):
    steps: list
    seen: list = []

    @property
    def _llm_type(self):
        return "playbook"

    def bind_tools(self, tools, **kw):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        self.seen.append(messages)
        n = self.steps.pop(0)
        if isinstance(n, Exception):
            raise n
        if isinstance(n, str):
            m = AIMessage(n)
        else:
            m = AIMessage("", tool_calls=[{"name": w, "args": a, "id": f"c{len(self.steps)}_{i}"} for i, (w, a) in enumerate(n if isinstance(n, list) else [n])],
                          usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15})
        return ChatResult(generations=[ChatGeneration(message=m)])


def report(defects=(), verdicts=()):
    return ("review_report_submit", {"defects": list(defects), "visual_verdicts": list(verdicts), "summary": "checked"})


def reviewer(*reports):
    """Script of a reviewer: one report and one closing sentence per round."""
    return Playbook(steps=[x for b in reports for x in (b, "Submitted.")])


def write(path, content):
    return ("write_file", {"file_path": path, "content": content})


class Basis(TransactionTestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for c in (override_settings(DATA_DIR=self.tmp, SPECPRODUCE_JOBS="studio.jobs.backends.Inline", SPECPRODUCE_STORAGE="studio.storage.backends.Disk"), mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test", "OPENROUTER_API_KEY": "or-test"}),
                  mock.patch.object(agents, "credit", lambda *tasks: None), mock.patch.object(language_models, "_catalogue", side_effect=OSError("no network in tests"))):
            c.__enter__()
            self.addCleanup(c.__exit__, None, None, None)

    def version(self, **kw):
        b = Design.objects.create(project=Project.create_new("Test bench"), title="x", description="Mounting bracket with four holes")
        return workflow.create_version(b, b.description, **kw)

    def filled(self):
        v = self.version()
        for n in workflow.TAKEOVER:
            shutil.copy2(EX / n, v.folder / n)
        return v


class AgentRun(Basis):
    def test_all_items_three_stages(self):
        wrong = json.loads(SPEC)
        wrong["criteria"][0]["weight"] = 10
        analysis = Playbook(steps=[
            write("/analysis.md", ANALYSIS), write("/spec.json", json.dumps(wrong)), ("specification_checking", {}),
            ("task", {"subagent_type": "concept-reviewer", "description": "Check /spec.json"}), "Weights wrong.",
            write("/model.py", "not allowed here"),
            ("edit_file", {"file_path": "/spec.json", "old_string": '"weight": 10', "new_string": '"weight": 40'}),
            ("specification_checking", {}), "Analysis done."])
        v = self.version(release_needed=True)
        workflow.run_pass(v, llm=analysis)
        v.refresh_from_db()
        self.assertEqual(v.status, "release", v.error)
        self.assertFalse(v.has("model.py"))
        everything = str(analysis.seen[-1])
        self.assertIn("The weights must add up to 100", everything)
        self.assertIn("spec.json is valid", everything)

        code = Playbook(steps=[
            write("/model.py", CODE.replace("return part\n", "return teyl\n", 1)), ("model_build", {}),
            write("/spec.json", "{}"),
            ("edit_file", {"file_path": "/model.py", "old_string": "return teyl", "new_string": "return part"}), ("model_build", {}), "Done."])
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": reviewer(report()), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        everything = str(code.seen[-1])
        self.assertIn("NameError", everything)
        self.assertIn("RESULT: passed", everything)
        self.assertEqual(json.loads(v.text("spec.json"))["criteria"][0]["weight"], 40)
        self.assertIn(b"ISO-10303-21", (v.folder / "model.step").read_bytes()[:40])
        import ezdxf
        doc = ezdxf.readfile(v.folder / "drawing.dxf")
        self.assertGreater(len(doc.modelspace().query("DIMENSION")), 6)
        self.assertGreater(v.tokens_in, 0)
        self.assertEqual(v.design.__class__.objects.get().title, "Mounting bracket 80 x 60 x 40")
        self.assertTrue(v.events.filter(text__startswith="Reviewer:").exists())

    def test_broken_ones_specification_bricht_ab(self):
        v = self.version()
        workflow.run_pass(v, llm=Playbook(steps=[write("/analysis.md", "x"), write("/spec.json", "{}"), "done", "does not work", "does not work"]))
        v.refresh_from_db()
        self.assertEqual(v.status, "error")
        self.assertIn("designation", v.error)
        self.assertEqual(conversation.open_items(v), set())   # the next attempt starts fresh

    def test_broken_ones_specification_works_go_back_an_den_agents(self):
        v = self.version(release_needed=True)
        llm = Playbook(steps=[write("/analysis.md", ANALYSIS), write("/spec.json", "{}"), "done",
                                 ("spots_change", {"file": "spec.json", "spots": [{"old": "{}", "new": SPEC}]}), "good now"])
        workflow.run_pass(v, llm=llm)
        v.refresh_from_db()
        self.assertEqual(v.status, "release", v.error)
        self.assertIn("The app has checked the files", str(llm.seen[3][-1].content))

    def test_analysis_works_to_abort_onwards(self):
        v = self.version(release_needed=True)
        workflow.run_pass(v, llm=Playbook(steps=[write("/analysis.md", ANALYSIS), ConnectionError("Network down")]))
        v.refresh_from_db()
        self.assertEqual((v.status, conversation.open_items(v)), ("error", {"analysis"}))
        llm = Playbook(steps=[write("/spec.json", SPEC), "done"])
        workflow.run_pass(v, llm=llm)
        v.refresh_from_db()
        self.assertEqual(v.status, "release", v.error)
        self.assertEqual(v.text("analysis.md"), ANALYSIS)
        self.assertEqual([n.type for n in llm.seen[0]], ["system", "human", "ai", "tool"])

    def test_short_analysis(self):
        short = {k: w for k, w in json.loads(SPEC).items() if k not in ("criteria", "variants", "chosen_variant")}
        with self.assertRaisesRegex(ValueError, "at least three criteria"):
            specification.load(json.dumps(short))
        s = specification.load(json.dumps(short | {"scope": "short"}))
        self.assertEqual((s.utility_values(), s.v_model()[0]), ([], []))
        v = self.version(release_needed=True)
        llm = Playbook(steps=[write("/analysis.md", "# Short\n\n{{evaluation}}"), write("/spec.json", json.dumps(short | {"scope": "short"})), ("specification_checking", {}), "done"])
        workflow.run_pass(v, llm=llm)
        v.refresh_from_db()
        self.assertEqual(v.status, "release", v.error)
        self.assertIn("A short analysis is enough", str(llm.seen[0][0].content))
        self.assertIn("Short analysis without comparison of variants", self.client.get(f"/design/{v.design_id}/").content.decode())
        # The user decides, and it is not enough for an assembly with many parts
        v.scope = "full"
        self.assertIn("full analysis", agents.scope_error(v, s)[0])
        v.scope = "auto"
        s.components = [None] * 4
        self.assertIn("at most three", agents.scope_error(v, s)[0])
        v.scope = "short"
        self.assertEqual(agents.scope_error(v, s), [])

    def test_stop_and_delete(self):
        v = self.version()
        Version.objects.filter(pk=v.pk).update(stop=True)
        workflow.run_pass(v, llm=Playbook(steps=["x"]))
        v.refresh_from_db()
        self.assertEqual(v.status, "stopped")
        w = self.version()
        versions.discard(Design.objects.get(pk=w.design_id))
        workflow.run_pass(w, llm=Playbook(steps=["x"]))  # must not raise

    def test_query_an_claude(self):
        """Builds the real request and sends it to a local server that rejects the key."""
        receive = []

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                receive.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
                k = b'{"type":"error","error":{"type":"authentication_error","message":"invalid x-api-key"}}'
                self.send_response(401)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(k)))
                self.end_headers()
                self.wfile.write(k)

            def log_message(self, *a):
                pass
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        AIModel.objects.create(task="specification", model="claude-opus-5-6", effort="medium")
        v = self.version(web_research=True)
        with mock.patch.dict(os.environ, {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{srv.server_port}", "NO_PROXY": "127.0.0.1"}):
            workflow.run_pass(v)
        v.refresh_from_db()
        self.assertIn("API key is not accepted", v.error)
        a = receive[0]
        self.assertEqual((a["model"], a["stream"], a["output_config"]["effort"]), ("claude-opus-5-6", True, "medium"))
        self.assertNotIn("tool_choice", a)
        self.assertNotIn("temperature", a)
        self.assertIn(a.get("thinking", {"type": "adaptive"})["type"], ("adaptive",))
        names = {t["name"] for t in a["tools"]}
        self.assertLessEqual({"specification_checking", "write_file", "task", "web_search"}, names)

    def test_credit_empty(self):
        """OpenRouter answers with 402. The message says what to do."""
        import anthropic
        import httpx
        e = anthropic.APIStatusError("more credits", response=httpx.Response(402, request=httpx.Request("POST", "http://x")), body=None)
        e.__class__ = type("PaymentRequiredError", (anthropic.APIStatusError,), {})
        self.assertIn("continues at the same point", workflow._message(e))

    def test_credit_actual_die_smallest_grenze(self):
        """Limit of the key, daily budget and paid-in credit count, the tightest one decides."""
        replies = {"key": {"limit_remaining": 23.6, "budgets": [{"remaining_usd": 30.0}, {"remaining_usd": None}]}, "credits": {"total_credits": 80, "total_usage": 76.5}}

        def open_up(query, timeout):
            return io.BytesIO(json.dumps({"data": replies[query.full_url.rsplit("/", 1)[1]]}).encode())
        with mock.patch("urllib.request.urlopen", open_up):
            self.assertAlmostEqual(CREDIT("specification"), 3.5)
            replies["credits"]["total_credits"] = 200
            self.assertAlmostEqual(CREDIT(), 23.6)
            self.assertIsNone(CREDIT("code"))   # Claude uses the key from Anthropic

    def test_model_per_task(self):
        """Kimi specifies and researches over OpenRouter, Claude writes the code, over Anthropic if there is a key for it."""
        m = agents.language_model("specification")
        self.assertEqual((m.model, m.effort, m.anthropic_api_url), ("moonshotai/kimi-k3.1-pro", "high", "https://openrouter.ai/api"))
        self.assertEqual(m._client.auth_headers, {"Authorization": "Bearer or-test"})   # the key from Anthropic does not go to OpenRouter
        self.assertNotIn("x-api-key", {k.lower() for k in m._client.default_headers})
        self.assertEqual(agents.web_search_()["type"], "openrouter:web_search")
        m = agents.language_model("code")
        self.assertEqual((m.model, m.effort, m.anthropic_api_url), ("claude-opus-5-6", "medium", "https://api.anthropic.com"))
        del os.environ["ANTHROPIC_API_KEY"]
        self.assertTrue(agents.key_present())
        m = agents.language_model("code")
        self.assertEqual((m.model, m.anthropic_api_url), ("anthropic/claude-opus-5.6", "https://openrouter.ai/api"))
        AIModel.objects.create(task="specification", model="claude-sonnet-5-6", effort="low")
        self.assertEqual(agents.language_model("specification").model, "anthropic/claude-sonnet-5.6")
        self.assertEqual(agents.web_search_()["type"], "web_search_20260209")

    def test_missing_key_names_the_model(self):
        del os.environ["OPENROUTER_API_KEY"]
        self.assertFalse(agents.key_present())
        self.assertTrue(agents.key_present("code"))
        v = self.version()
        workflow.run_pass(v)
        v.refresh_from_db()
        self.assertIn("moonshotai/kimi-k3.1-pro is missing", v.error)
        self.assertIn("OPENROUTER_API_KEY", v.error)
        self.assertContains(self.client.get(f"/project/{v.design.project_id}/designs"), "moonshotai/kimi-k3.1-pro is missing")
        for task in ("specification", "concept_review"):
            AIModel.objects.create(task=task, model="claude-opus-5-6", effort="medium")
        self.assertTrue(agents.key_present())

    def test_kimi_over_openrouter(self):
        """The real request goes to a local stand-in for OpenRouter: web search, tool calls and billed amount of a model that is not Claude."""
        receive, turns = [], [
            [{"type": "thinking", "thinking": "Search first"},   # Kimi does not sign its thinking
             {"type": "server_tool_use", "id": "srv1", "name": "web_search", "input": {"query": "DIN 912"}},
             {"type": "web_search_tool_result", "tool_use_id": "srv1", "content": [{"type": "web_search_result", "url": "https://x.y", "title": "t", "encrypted_content": "e", "page_age": None}]},
             {"type": "tool_use", "id": "t1", "name": "write_file", "input": {"file_path": "/analysis.md", "content": ANALYSIS}},
             {"type": "tool_use", "id": "t2", "name": "write_file", "input": {"file_path": "/spec.json", "content": SPEC}}],
            [{"type": "text", "text": "Analysis done."}]]

        def events(blocks):
            u = {"input_tokens": 1000, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
            yield {"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": "moonshotai/kimi-k3.1-pro-20261023", "content": [], "stop_reason": None, "stop_sequence": None, "usage": u}}
            for i, b in enumerate(blocks):
                empty = {"thinking": {"thinking": ""}, "text": {"text": ""}, "tool_use": {"input": {}}, "server_tool_use": {"input": {}}}.get(b["type"], {})
                yield {"type": "content_block_start", "index": i, "content_block": b | empty}
                delta = {"thinking": lambda: {"type": "thinking_delta", "thinking": b["thinking"]}, "text": lambda: {"type": "text_delta", "text": b["text"]}}.get(
                    b["type"], lambda: {"type": "input_json_delta", "partial_json": json.dumps(b["input"])} if "input" in b else None)()
                if delta:
                    yield {"type": "content_block_delta", "index": i, "delta": delta}
                yield {"type": "content_block_stop", "index": i}
            yield {"type": "message_delta", "delta": {"stop_reason": "tool_use" if len(blocks) > 1 else "end_turn", "stop_sequence": None}, "usage": u | {"output_tokens": 500, "cost": 0.0123}}
            yield {"type": "message_stop"}

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                receive.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["content-length"])))))
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                for e in events(turns.pop(0)):
                    self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())

            def log_message(self, *a):
                pass
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        v = self.version(web_research=True, release_needed=True)
        with mock.patch.dict(os.environ, {"OPENROUTER_BASE_URL": f"http://127.0.0.1:{srv.server_port}", "NO_PROXY": "127.0.0.1"}):
            workflow.run_pass(v)
        v.refresh_from_db()
        self.assertEqual(v.status, "release", v.error)
        path, headers, a = receive[0]
        self.assertEqual((path, a["model"], a["output_config"]["effort"]), ("/v1/messages", "moonshotai/kimi-k3.1-pro", "high"))
        self.assertIn({"type": "openrouter:web_search", "parameters": {"max_uses": 8}}, a["tools"])
        self.assertEqual(headers["x-session-id"], receive[1][1]["x-session-id"])
        self.assertIn("web_search_tool_result", str(receive[1][2]["messages"]))
        thinking = [x for m in receive[1][2]["messages"] if isinstance(m["content"], list) for x in m["content"] if x["type"] == "thinking"]
        self.assertEqual([(x["thinking"], x["signature"]) for x in thinking], [("Search first", "")])   # OpenRouter rejects thinking without the field
        r = v.usage.get()
        self.assertEqual((r.model, r.calls, r.unpriced, r.output), ("moonshotai/kimi-k3.1-pro", 2, 0, 1000))
        self.assertAlmostEqual(r.dollars, 0.0246)
        self.assertContains(self.client.get(f"/design/{v.design_id}/"), "moonshotai/kimi-k3.1-pro")


class Admin(Basis):
    def login(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_superuser("tom", password="x"))

    def save(self, **change):
        rows = list(AIModel.objects.order_by("pk"))
        data = {"form-TOTAL_FORMS": len(rows), "form-INITIAL_FORMS": len(rows), "_save": "Save"}
        for i, r in enumerate(rows):
            data |= {f"form-{i}-id": r.pk, f"form-{i}-model": r.model, f"form-{i}-effort": r.effort} | ({f"form-{i}-{k}": w for k, w in change.items() if k != "task"} if r.task == change["task"] else {})
        return self.client.post("/admin/studio/aimodel/", data)

    def test_needs_a_login(self):
        r = self.client.get("/admin/studio/aimodel/")
        self.assertRedirects(r, "/admin/login/?next=/admin/studio/aimodel/")
        self.assertContains(self.client.get(r.url), "createsuperuser")
        self.login()
        self.client.logout()
        self.assertNotContains(self.client.get(r.url), "createsuperuser")

    def test_change_a_model(self):
        self.login()
        self.assertContains(self.client.get("/admin/studio/aimodel/"), "moonshotai/kimi-k3.1-pro", count=4)
        self.assertEqual(self.save(task="code", model=" anthropic/claude-sonnet-5.6 ", effort="high").status_code, 302)
        self.assertEqual(agents.language_model("code").model, "claude-sonnet-5-6")
        self.assertEqual(language_models.of("code"), ("anthropic/claude-sonnet-5.6", "high"))
        self.assertEqual(language_models.of("model_review")[0], "anthropic/claude-opus-5.6")
        self.assertEqual(self.client.get("/admin/studio/aimodel/add/").status_code, 403)

    def test_checks_the_entry_against_openrouter(self):
        self.login()
        self.client.get("/admin/studio/aimodel/")
        m = {"supported_parameters": ["tools"], "architecture": {"input_modalities": ["text"]}, "reasoning": {"supported_efforts": ["max", "high", "low"]}}
        with mock.patch.object(language_models, "_catalogue", mock.Mock(return_value={"a/text": m, "a/no-tools": m | {"supported_parameters": []}})):
            self.assertContains(self.save(task="specification", model="a/typo"), "does not know a/typo")
            self.assertContains(self.save(task="specification", model="a/no-tools"), "cannot call tools")
            self.assertContains(self.save(task="code", model="a/text"), "cannot look at images")
            self.assertContains(self.save(task="specification", model="a/text", effort="medium"), "This model knows: low, high, max")
            self.assertEqual(language_models.of("specification")[0], "moonshotai/kimi-k3.1-pro")
            self.assertEqual(language_models.DEFAULTS["specification"][0], language_models.of("specification")[0])

    def test_env_file_gives_the_starting_values(self):
        with self.settings(SPECPRODUCE_MODEL="claude-opus-5-6"):
            language_models.ensure()
        self.assertEqual({m.model for m in AIModel.objects.all()}, {"claude-opus-5-6"})
        self.assertEqual(AIModel.objects.count(), 8)


class Pages(Basis):
    def test_mass_change_without_language_model(self):
        v = self.filled()
        with mock.patch.object(workflow, "launch", lambda x, ab=1: workflow.run_pass(x, ab)):
            r = self.client.post(f"/version/{v.pk}/parameter", {"width": "100"})
        new = Version.objects.get(number=2)
        self.assertRedirects(r, f"/design/{v.design_id}/?v=2")
        self.assertEqual(new.status, "deviation")  # fixed requirement is 80 mm
        self.assertEqual(new.data("measurement.json")["metrics"]["length_x_mm"], 100)
        self.assertEqual(v.data("spec.json")["parameter"][0]["value"], 80)
        for name in set(views.FILES) - {"bom.csv", "laser.dxf", "hand.json", "circuit.json", *controls.EXPORTS, "software_test.json"}:  # only for assemblies, flat blanks and electronics
            self.assertEqual(self.client.get(f"/version/{new.pk}/file/{name}?download").status_code, 200, name)
        self.assertEqual(self.client.get(f"/version/{new.pk}/package").status_code, 200)
        self.assertContains(self.client.get(r.url), "violated")

    def test_grenzen_and_file_names(self):
        v = self.filled()
        for w in ("999", "nan", "abc"):
            self.assertEqual(self.client.post(f"/version/{v.pk}/parameter", {"width": w}).status_code, 400, w)
        self.assertEqual(self.client.get(f"/version/{v.pk}/file/..%2F..%2Fsecret_key").status_code, 404)
        self.assertEqual(self.client.get(f"/version/{v.pk}/file/previous").status_code, 404)

    def test_without_key(self):
        with mock.patch.dict(os.environ):
            del os.environ["ANTHROPIC_API_KEY"], os.environ["OPENROUTER_API_KEY"]
            p = Project.create_new("P")
            self.assertContains(self.client.get(f"/project/{p.pk}/designs"), "OPENROUTER_API_KEY=…")
            r = self.client.post(f"/project/{p.pk}/new", {"description": "A bracket with two holes"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Design.objects.count(), 0)

    def test_markdown_becomes_cleaned(self):
        h = views._html('<script>x</script><img src=x onerror=y>\n\n```mermaid\nflowchart LR\n```\n\n[a](javascript:x)')
        self.assertIn("language-mermaid", h)
        for evil in ("<script", "<img", "javascript:"):
            self.assertNotIn(evil, h)

    def test_change_text_gets_prior_revision(self):
        v = self.filled()
        with mock.patch.object(workflow, "launch"):
            self.client.post(f"/design/{v.design_id}/change", {"basis": 1, "change_text": "Add rib"})
        n = Version.objects.get(number=2)
        self.assertTrue(n.has("previous/model.py"))
        self.assertFalse(n.has("model.py"))
        self.assertIn("Add rib", prompts.order_analysis(n))


class VModel(Basis):
    """From coarse to fine, gates after every step, acceptance with rework."""
    COARSE = """from build123d import Box, Pos
def b1(p):
    return {"K01": Box(p["l"], 40, 10)}
def b2(p):
    return {"K02": Pos(0, 0, 10) * Box(20, 20, 10)}
def build(p):
    return b1(p) | b2(p)
def metrics(p, parts):
    return {"calc_last_n": sum(t.volume for t in parts["K01"]) * 0.01, "seat_z": parts["K01"][0].bounding_box().max.Z}
"""
    FINE = [{"name": "b2", "code": "def b2(p):\n    return {\"K02\": Pos(0, 0, 10) * (Box(20, 20, 10) - Cylinder(p[\"d\"] / 2, 30))}"},
            {"name": "metrics", "code": "def metrics(p, parts):\n    k = [e.radius * 2 for t in parts[\"K02\"] for e in t.edges() if e.geom_type == GeomType.CIRCLE]\n"
             "    return {\"calc_last_n\": sum(t.volume for t in parts[\"K01\"]) * 0.01, \"hole_mm\": max(k, default=0), \"seat_z\": parts[\"K01\"][0].bounding_box().max.Z}"}]
    IMPORT = {"file": "model.py", "spots": [{"old": "import Box, Pos", "new": "import Box, Cylinder, GeomType, Pos"}]}

    def spec(self):
        s = json.loads(SPEC)
        s["parameter"] = [{"name": n, "value": w, "min": w - 1, "max": w + 1, "description": n} for n, w in (("l", 100), ("d", 8))]
        s["components"] = [{"id": k, "name": k, "material": "x", "density_kg_m3": 1000, "kind": "Made part", "process": ["milling"], "qty": 1, "envelope_mm": e} for k, e in (("K01", ["l", 40, 10]), ("K02", [20, 20, 10]))]
        s["main_dimensions"] = [{"name": "seat_z", "value": 5, "description": "Origin to the seat of the block", "used_by": ["B1", "B2"]}]
        s["subassemblies"] = [{"id": f"B{i}", "name": f"Group {i}", "task": "carries", "interfaces": "z = 5", "components": [f"K0{i}"]} for i in (1, 2)]
        t = lambda m: {"method": m, "description": "fits"}  # noqa: E731
        s["requirements"] = [
            {"id": "A1", "text": "Length", "kind": "F", "source": "x", "level": "System", "test": t("measurement"), "check_spec": {"metric": "length_x_mm", "op": "==", "limit": 100}},
            {"id": "A2", "text": "Load", "kind": "F", "source": "x", "level": "Subassembly", "reference": "B1", "test": t("calculation"), "check_spec": {"metric": "calc_last_n", "op": ">=", "limit": 300}},
            {"id": "A3", "text": "Hole 8 mm", "kind": "F", "source": "x", "level": "Part", "reference": "K02", "test": t("measurement"), "check_spec": {"metric": "hole_mm", "op": "==", "limit": 8}},
            {"id": "A4", "text": "Block sits on top", "kind": "F", "source": "x", "level": "System", "test": t("image"), "check_spec": None}]
        return s

    def ready(self):
        v = self.version()
        (v.folder / "analysis.md").write_text("# Test\n\n{{requirements}}\n\n{{subassemblies}}\n", encoding="utf-8")
        (v.folder / "spec.json").write_text(json.dumps(self.spec()), encoding="utf-8")
        return v

    def test_levels_and_tests_are_mandatory(self):
        good = self.spec()
        self.assertEqual(specification.load(json.dumps(good)).v_model()[0], [])
        def error(modify):
            s = self.spec()
            modify(s)
            return " ".join(specification.load(json.dumps(s)).v_model()[0])
        self.assertIn("test missing", error(lambda s: s["requirements"][0].update(test=None)))
        self.assertIn("does not match the level", error(lambda s: s["requirements"][2].update(reference="K09")))
        self.assertIn("without subassembly: K02", error(lambda s: (s["subassemblies"].pop(), s["main_dimensions"].clear())))
        self.assertIn("why_not_virtual", error(lambda s: s["requirements"][3]["test"].update(method="trial")))
        self.assertIn("belongs to the method measurement", error(lambda s: s["requirements"][0]["test"].update(method="fem")))
        self.assertIn("needs a check_spec", error(lambda s: s["requirements"][1].update(check_spec=None)))
        self.assertIn("FEM does not output fem_x_t_max_c", error(lambda s: (s["requirements"][0]["test"].update(method="fem"), s["requirements"][0]["check_spec"].update(metric="fem_x_t_max_c"))))
        for n in sorted(p.name for p in EX.parent.iterdir() if p.name in versions.PRESETS):
            self.assertEqual(specification.load((EX.parent / n / "spec.json").read_text(encoding="utf-8")).v_model()[0], [], n)
            self.assertEqual(specification.load((EX.parent / n / "spec.json").read_text(encoding="utf-8")).interfaces(), [], n)

    def test_strong_zoom_rastert_only_was_im_image_lies(self):
        # When zooming to a small part, the other triangles are thousands of picture widths large. That once blocked a run.
        d = np.array([[[-1e6, -1e6, 5], [1e6, -1e6, 5], [0, 1e6, 5]], [[10, 10, 9], [30, 10, 9], [10, 30, 9]], [[5000, 5000, 9], [6000, 5000, 9], [5000, 6000, 9]]], float)
        pieces, numbers = image._trim(d, 100, 80)
        self.assertLess(len(pieces), 200)
        self.assertEqual(set(numbers), {0, 1})
        depth, who = image._front(d, np.arange(3), 100, 80, None)
        self.assertTrue((who >= 0).all())
        self.assertEqual((who[15 * 100 + 15], who[60 * 100 + 60]), (1, 0))
        self.assertAlmostEqual(depth[60 * 100 + 60], 5)

    def test_several_calls_einer_reply_run_now_one_by_one(self):
        # Opus often submits several changes in one answer. Executed at the same time they overwrite each other.
        v = self.ready()
        new = [f"K{i}" for i in range(10, 30)]
        part = {"material": "x", "density_kg_m3": 1000, "kind": "Made part"}
        llm = Playbook(steps=[write("/model.py", self.COARSE),
                                 [("component_add_missing", {"component": part | {"id": k, "name": k}, "subassembly": "B2", "cause": "was_missing"}) for k in new]
                                 + [("blocks_replace", {"blocks": [{"name": f"x{k}", "code": f"x{k} = 1"}]}) for k in new], "Done."])
        workflow._drive(workflow.agents.code_agent(v, llm), "los", v, 2)
        self.assertEqual([k["id"] for k in v.data("spec.json")["components"]], ["K01", "K02", *new])
        self.assertEqual([k for k in new if f"x{k} = 1" not in v.text("model.py")], [])

    def test_of_coarse_ones_to_the_fine_ones_end_to_the_acceptance(self):
        v = self.ready()
        flaw = {"severity": "significant", "site": "K02", "findings": "Block too high", "correction": "Set lower"}
        code = Playbook(steps=[
            write("/model.py", self.COARSE.replace("Pos(0, 0, 10)", "Pos(0, 0, 8)")), ("quick_build", {"subassembly": "System"}), "Coarse done.",   # collides
            ("spots_change", {"file": "model.py", "spots": [{"old": "Pos(0, 0, 8)", "new": "Pos(0, 0, 10)"}]}), "Fixed.",
            "B1 was already done.",
            ("spots_change", self.IMPORT), ("blocks_replace", {"blocks": self.FINE}), ("quick_build", {"subassembly": "B2"}), "B2 done.",
            ("model_build", {}), "Everything calculated.",
            ("component_add_missing", {"component": {"id": "K03", "name": "Cover", "material": "x", "density_kg_m3": 1000, "kind": "Made part"}, "subassembly": "B2", "cause": "was_missing"}),
            ("blocks_replace", {"blocks": [{"name": "build", "code": "def build(p):\n    return b1(p) | b2(p) | {\"K03\": Pos(0, 0, 16) * Box(20, 20, 2)}"}]}), "Cover added."])
        verdict = lambda ja: {"id": "A4", "met": ja, "reason": "visible"}  # noqa: E731
        visibility = reviewer(report([flaw], [verdict(False)]), report([], [verdict(True)]))
        technical = Playbook(steps=[("trial", {"code": "from model import build\nprint(len(build(p)), p['d'])"}), report(), "Good.", report([flaw | {"severity": "Note"}]), "Good."])
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": visibility, "technical": technical})
        v.refresh_from_db()
        self.assertEqual((v.status, v.error), ("done", ""))
        item_rows = [e.text for e in v.events.all()]
        self.assertTrue(any("Coarse model of the whole system” not passed yet" in z for z in item_rows))
        self.assertTrue(any("Gate “Subassembly B2 Group 2” passed" in z for z in item_rows))
        self.assertIn("Collision K01.1 with K02.1", str(code.seen[3]))
        # Every subassembly starts with a fresh conversation and an extract
        beginnings = [g for g in code.seen if len(g) == 2]
        self.assertEqual([str(g[1].content)[:19] for g in beginnings], ["Step coarse model. ", "Step subassembly B1", "Step subassembly B2", "Step final assembly", "Independent reviewe"])
        # The agent has seen pictures, the visual reviewer already in the task
        self.assertIn("'type': 'image'", str(code.seen[2][-1].content)[:4000])
        self.assertEqual([c["type"] for c in visibility.seen[0][-1].content], ["text", "image"])
        self.assertIn("2 8.0", str(technical.seen[1]))
        self.assertIn("Block too high", str(visibility.seen[2][-1].content[0]))    # second round knows the old defect
        self.assertIn("Cover added.", str(visibility.seen[2][-1].content[0]))
        m = v.data("measurement.json")
        self.assertEqual({p["id"]: p["status"] for p in m["checks"]}, dict.fromkeys(("A1", "A2", "A3", "A4", "D-seat_z", "D-parts"), "met"))
        self.assertEqual([len(r["pending"]) for r in v.data("acceptance.json")["rounds"]], [2, 0])
        self.assertIn("| A3 | Hole 8 mm | F | Part K02 | Measurement on the model |", v.text("analysis.md"))
        side = self.client.get(f"/design/{v.design_id}/").content.decode()
        for x in ("Individual parts", "Visual check", "defects per round: 2, 0", "Block too high"):
            self.assertIn(x, side)

    def test_abort_and_onwards(self):
        """If the credit is not sufficient, the last finished step is kept and the stage continues there."""
        v = self.ready()
        with mock.patch.object(agents, "credit", side_effect=[9.0, 0.4]):
            workflow.run_pass(v, ab=2, llm=Playbook(steps=[write("/model.py", self.COARSE), "Coarse done."]))
        v.refresh_from_db()
        self.assertEqual(v.status, "error")
        self.assertIn("0.40 $", v.error)
        self.assertEqual(v.data("progress.json"), {"done": ["coarse"], "memos": {"coarse": "Coarse done."}})
        code = Playbook(steps=["B1 good.", ("spots_change", self.IMPORT), ("blocks_replace", {"blocks": self.FINE}), "B2 good.", "Overall good."])
        good = report([], [{"id": "A4", "met": True, "reason": "ja"}])
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": reviewer(good), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        self.assertIn("- coarse: Coarse done.", str(code.seen[0][-1].content))

    def test_abort_centres_im_step(self):
        """The conversation is on disk after every step. A new run continues it without repeating anything."""
        v = self.ready()
        workflow.run_pass(v, ab=2, llm=Playbook(steps=[write("/model.py", self.COARSE), "Coarse done.", "B1 done.", ("spots_change", self.IMPORT), ConnectionError("Power out")]))
        v.refresh_from_db()
        self.assertEqual((v.status, conversation.open_items(v)), ("error", {"B2"}))
        with open(conversation.file(v, "B2"), "a") as f:
            f.write('["half a li')   # crashed while writing
        code = Playbook(steps=[("blocks_replace", {"blocks": self.FINE}), "B2 good.", "Overall good."])
        ja = [{"id": "A4", "met": True, "reason": "ja"}]
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": reviewer(report([], ja)), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        self.assertEqual([n.type for n in code.seen[0]], ["system", "human", "ai", "tool"])
        self.assertIn("1 places in model.py changed", str(code.seen[0][-1].content))
        self.assertTrue(v.events.filter(text__contains="continues at the same point").exists())
        self.assertFalse(conversation.folder(v).exists())

    def test_abort_at_the_improve(self):
        """A rejected review round is not repeated, work continues with the rework."""
        v = self.ready()
        self.done_code(v)
        flaw, ja = {"severity": "significant", "site": "K02", "findings": "Block too small", "correction": "Larger"}, [{"id": "A4", "met": True, "reason": "ja"}]
        workflow.run_pass(v, ab=2, llm={"code": Playbook(steps=[ConnectionError("travel")]), "visibility": reviewer(report([flaw], ja)), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual((v.status, conversation.open_items(v)), ("error", {"improve1"}))
        code = Playbook(steps=["Is large enough, measured."])
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": reviewer(report([], ja)), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        self.assertIn("Block too small", str(code.seen[0][-1].content))
        self.assertEqual([len(r["pending"]) for r in v.data("acceptance.json")["rounds"]], [1, 0])

    def test_extract_je_subassembly(self):
        v = self.ready()
        self.done_code(v)
        spec = v.data("spec.json")
        t = extract.for_group(v, spec["subassemblies"][1], {"memos": {"coarse": "stands"}})
        own = t.split("## Requirements of this subassembly")[1].split("##")[0]
        self.assertIn("Hole 8 mm", own)
        self.assertNotIn("Load", own)
        code = t.split("```python")[1]
        self.assertIn("def b2(p)", code)
        self.assertIn("def build(p)", code)
        self.assertIn("- b1(p), line", t)
        self.assertIn("- coarse: stands", t)
        found = extract.look_up(v, ["b1", "A2", "K02", "missing"])
        for x in ("def b1(p)", '"text":"Load"', '"id":"K02"', "### missing\ndoes not exist"):
            self.assertIn(x, found)

    def done_code(self, v):
        (v.folder / "model.py").write_text(tools.put_blocks(self.COARSE.replace("import Box, Pos", "import Box, Cylinder, GeomType, Pos"),
                                                                    [tools.Block(**b) for b in self.FINE]))
        (v.folder / "progress.json").write_text('{"done": ["coarse", "B1", "B2", "overall"]}')

    def done(self):
        v = self.ready()
        self.done_code(v)
        ja = [{"id": "A4", "met": True, "reason": "ja"}]
        workflow.run_pass(v, ab=2, llm={"code": Playbook(steps=[]), "visibility": reviewer(report([], ja)), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        return v

    def test_new_doc_project_builds_onto_old_onto(self):
        """Only the changed subassembly goes to the agent again, the rest is carried over and checked by the app."""
        old = self.done()
        (old.design.project.folder / "knowledge" / "water.md").write_text("# Water\npH 10")
        self.client.post("/project/new", {"name": "Second system", "basis": old.design.project_id})
        p = Project.objects.get(name="Second system")
        self.assertEqual(p.basis, old.design.project)
        self.assertTrue((p.folder / "knowledge" / "water.md").exists())
        self.assertIn(f'value="{old.pk}" selected', self.client.get(f"/project/{p.pk}/designs").content.decode())
        with mock.patch.object(workflow, "launch"):
            self.client.post(f"/project/{p.pk}/new", {"description": "As before, but hole 9 mm", "base_design": old.pk, "scope": "full"})
        v = Version.objects.get(design__project=p)
        self.assertEqual((v.base_design, v.scope), (old, "full"))
        self.assertIn("A3 met, hole_mm = 8", v.text("previous/result.md"))
        spots = [{"old": '"text": "Hole 8 mm"', "new": '"text": "Hole 9 mm"'}, {"old": '"limit": 8', "new": '"limit": 9'},
                   {"old": '"value": 8, "min": 7, "max": 9', "new": '"value": 9, "min": 8, "max": 10'}]
        analysis = Playbook(steps=[("spots_change", {"file": "spec.json", "spots": spots}), ("specification_checking", {}), "Only the hole is different."])
        v.release_needed = True
        workflow.run_pass(v, llm=analysis)
        v.refresh_from_db()
        self.assertEqual(v.status, "release", v.error)
        self.assertIn("builds on a finished design", str(analysis.seen[0][-1].content))
        self.assertIn("{{requirements}}", v.text("analysis.md"))   # the finished table has become the placeholder again
        code, ja = Playbook(steps=["Rework: nothing to do, the hole comes from d.", "B2 fits."]), [{"id": "A4", "met": True, "reason": "ja"}]
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": reviewer(report([], ja)), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        self.assertIn("limit", str(code.seen[0][-1].content))
        self.assertIn("Step subassembly B2", str(code.seen[1][-1].content))
        item_rows = [e.text for e in v.events.all()]
        self.assertTrue(any("Subassembly B1 Group 1 is carried over unchanged" in z for z in item_rows))
        self.assertTrue(any("Final assembly with all verifications is carried over unchanged" in z for z in item_rows))
        self.assertEqual({p["id"]: p["actual"] for p in v.data("measurement.json")["checks"] if p["id"] == "A3"}, {"A3": 9})

    def test_memos_am_model(self):
        """Click, text, send: the agent sees part, place and picture and changes one part. No new analysis runs."""
        old = self.done()
        memo = [{"part": "K02", "instance": 1, "point": [5, 5, 20], "normal": [0, 0, 1], "text": "Block 5 mm higher at the top"}]
        send = lambda n: self.client.post(f"/design/{old.design_id}/change", {"basis": 1, "memos": json.dumps(n)})  # noqa: E731
        self.assertEqual(send([memo[0] | {"part": "K77"}]).status_code, 400)
        self.assertEqual(send([memo[0] | {"point": [1, 2]}]).status_code, 400)
        self.assertEqual(send([]).status_code, 400)
        with mock.patch.object(workflow, "launch") as launch:
            send(memo)
        launch.assert_called_once_with(mock.ANY, ab=2)
        v = Version.objects.get(number=2)
        self.assertTrue(v.targeted)
        code = Playbook(steps=[
            ("parameter_set_value", {"parameter": {"name": "brick_h", "value": 15, "min": 12, "max": 18, "description": "Height block"}, "memo": 1, "cause": "Wish"}),
            ("blocks_replace", {"blocks": [{"name": "b2", "code": "def b2(p):\n    return {\"K02\": Pos(0, 0, 5 + p[\"brick_h\"] / 2) * (Box(20, 20, p[\"brick_h\"]) - Cylinder(p[\"d\"] / 2, 40))}"}]}),
            "Note 1: block is 15 mm high."])
        ja = [{"id": "A4", "met": True, "reason": "ja"}]
        visibility = reviewer(report([], ja))
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": visibility})   # the technical reviewer does not run here
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        order = code.seen[0][-1].content
        self.assertEqual([c["type"] for c in order], ["text", "text", "image"])
        for x in ("K02.1", "x = 5, y = 5, z = 20 mm, top side", "Block 5 mm higher at the top", "def b2(p)"):
            self.assertIn(x, order[0]["text"])
        self.assertIn("Block 5 mm higher at the top", str(visibility.seen[0][-1].content[0]))
        self.assertEqual(v.data("memos.json")["comparison"], {"changed": ["K02"], "new": [], "removed": [], "equal": 1})
        self.assertIn("Note 1: New parameter brick_h = 15 mm. Wish", v.data("spec.json")["notes"])
        side = self.client.get(f"/design/{v.design_id}/").content.decode()
        for x in ("Block 5 mm higher at the top", "Changed: K02", "1 other part stayed unchanged", "memo_1.png"):
            self.assertIn(x, side)
        self.assertEqual(self.client.get(f"/version/{v.pk}/file/memo_1.png").status_code, 200)

    def test_memos_zu_large(self):
        old = self.done()
        memo = [{"part": "K01", "instance": 1, "point": [0, 0, 5], "normal": [0, 0, 1], "text": "Everything round instead of square"}]
        with mock.patch.object(workflow, "launch"):
            self.client.post(f"/design/{old.design_id}/change", {"basis": 1, "memos": json.dumps(memo)})
        v = Version.objects.get(number=2)
        workflow.run_pass(v, ab=2, llm=Playbook(steps=[("needs_new_analysis", {"cause": "Round is a different concept."}), "End."]))
        v.refresh_from_db()
        self.assertEqual(v.status, "error")
        self.assertIn("Round is a different concept", v.error)
        self.assertIn("Start with a new analysis", self.client.get(f"/design/{v.design_id}/").content.decode())
        with mock.patch.object(workflow, "launch") as launch:
            self.client.post(f"/version/{v.pk}/retry", {"ab": "1"})
        launch.assert_called_once_with(mock.ANY, ab=1)
        v.refresh_from_db()
        self.assertFalse(v.targeted)
        self.assertIn("Everything round instead of square", prompts.order_analysis(v))

    def test_grenzen_only_at_memos(self):
        v = self.ready()
        name = "adapt_limit"
        self.assertNotIn(name, [t.name for t in tools.code_tools(v)])
        v.targeted = True
        w = {t.name: t for t in tools.code_tools(v)}
        w[name].invoke({"requirement": "A3", "limit": 10, "memo": 1, "cause": "Wish"})
        a = next(a for a in v.data("spec.json")["requirements"] if a["id"] == "A3")
        self.assertEqual(a["check_spec"]["limit"], 10)
        self.assertIn("note 1 from the user", a["text"])
        self.assertIn("nothing changed", w["component_remove"].invoke({"component": "K02", "memo": 1, "cause": "x"}))   # B2 would stay empty
        self.assertEqual(len(v.data("spec.json")["components"]), 2)

    def test_critical_one_flaw_stays_visible(self):
        v = self.ready()
        self.done_code(v)
        flaw = {"severity": "critical", "site": "K01", "findings": "Tips over", "correction": "Wider"}
        ja = [{"id": "A4", "met": True, "reason": "ja"}]
        with override_settings(SPECPRODUCE_REVIEW_ROUNDS=1):
            workflow.run_pass(v, ab=2, llm={"code": Playbook(steps=[]), "visibility": reviewer(report([flaw], ja)), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "deviation", v.error)
        self.assertIn("Tips over", self.client.get(f"/design/{v.design_id}/").content.decode())

    def test_tools(self):
        v = self.ready()
        w = {t.name: t for t in tools.code_tools(v)}
        (v.folder / "model.py").write_text(self.COARSE)
        reply = w["spots_change"].invoke({"file": "model.py", "spots": [{"old": "Box(20", "new": "Box(30"}, {"old": "does not exist", "new": ""}]})
        self.assertIn("nothing changed", reply)
        self.assertIn("you may only change", w["spots_change"].invoke({"file": "spec.json", "spots": []}).lower())
        self.assertEqual(v.text("model.py"), self.COARSE)
        self.assertIn("syntax error", w["blocks_replace"].invoke({"blocks": [{"name": "b1", "code": "def b1(p:"}]}))
        self.assertIn("not allowed", w["trial"].invoke({"code": "import os"}))
        self.assertIn("ZeroDivisionError", w["trial"].invoke({"code": "1 / 0"}))
        self.assertIn("no built model yet", w["model_inspect"].invoke({"camera_views": []}))
        self.assertEqual(w["quick_build"].invoke({"subassembly": "B1"})[1]["type"], "image")
        self.assertIn("B9 does not exist", w["quick_build"].invoke({"subassembly": "B9"}))
        camera_views = [{"parts": ["B2"], "section_axis": "x"}, {"direction": "top", "hide": ["K02"]}]
        self.assertEqual(w["model_inspect"].invoke({"camera_views": camera_views})[1]["type"], "image")
        self.assertIn("ERROR", w["model_inspect"].invoke({"camera_views": [{"direction": "crosswise"}]}))
        self.assertIn("For motion", w["model_inspect"].invoke({"camera_views": [{"motion": "../x"}]}))
        self.assertIn("fem_ or mbs_", w["verification_calculating"].invoke({"cases": ["--export"]}))

    def test_image_works_an_die_api(self):
        """The picture from a tool arrives as an image block in the tool result of the real request."""
        from langchain_core.messages import HumanMessage, ToolMessage
        v = self.ready()
        (v.folder / "model.py").write_text(self.COARSE)
        content = {t.name: t for t in tools.code_tools(v)}["quick_build"].invoke({"subassembly": ""})
        data = agents.language_model("code")._get_request_payload([HumanMessage("x"), AIMessage("", tool_calls=[{"name": "quick_build", "args": {}, "id": "c1"}]), ToolMessage(content, tool_call_id="c1")])
        block = data["messages"][-1]["content"][0]
        self.assertEqual((block["type"], block["content"][1]["type"], block["content"][1]["source"]["media_type"]), ("tool_result", "image", "image/png"))


class Subassembly(Basis):
    CODE = """from build123d import Box, Pos
def build(p):
    return {"K01": Box(p["a"], 10, 10), "K02": [Pos(p["x"], 0, 0) * Box(10, 10, 10), Pos(-p["x"], 0, 0) * Box(10, 10, 10)]}
def metrics(p, parts):
    return {"count": len(parts["K02"])}
"""

    def build_version(self, x, density=1000):
        s = json.loads(SPEC)
        s["parameter"] = [{"name": n, "value": w, "min": w, "max": w, "description": n} for n, w in (("a", 20), ("x", x))]
        s["components"] = [{"id": k, "name": k, "material": "x", "density_kg_m3": d, "kind": "Made part"} for k, d in (("K01", 1000), ("K02", density))]
        s["requirements"][0]["check_spec"] = {"metric": "collision_mm3", "op": "<=", "limit": 1}
        specification.load(json.dumps(s))
        v = self.version()
        (v.folder / "spec.json").write_text(json.dumps(s))
        (v.folder / "model.py").write_text(self.CODE)
        return v, execution.build_version(v.folder, export=True)

    def test_mass_bom_files(self):
        v, m = self.build_version(15, 3000)
        self.assertEqual(m["export_error"], [])
        self.assertAlmostEqual(m["metrics"]["mass_kg"], 2e-3 + 6e-3)
        self.assertEqual(([z["qty"] for z in m["bom"]], m["metrics"]["collision_mm3"]), ([1, 2], 0))
        self.assertIn(b"K02 K02 2", (v.folder / "model.step").read_bytes())
        for n in ("scene.bin", "drawing_K01.dxf", "bom.csv"):
            self.assertEqual(self.client.get(f"/version/{v.pk}/file/{n}").status_code, 200, n)

    def test_collision_becomes_found(self):
        _, m = self.build_version(12)
        self.assertAlmostEqual(m["metrics"]["collision_mm3"], 2 * 300)
        self.assertEqual(m["checks"][0]["status"], "violated")


class Projects(Basis):
    def test_folder_and_delete(self):
        a, b = Project.create_new("Unit for south"), Project.create_new("Unit for south")
        self.assertEqual((a.short_code, b.short_code), ("unit-for-south", "unit-for-south-2"))
        r = self.client.post("/project/new", {"name": "New"})
        self.assertEqual(self.client.get(r.url).status_code, 200)
        self.assertRedirects(self.client.get(f"/project/{a.pk}/"), f"/project/{a.pk}/designs")
        self.client.post(f"/project/{a.pk}/delete")
        self.assertFalse(a.folder.exists())
        self.assertTrue(b.folder.exists())

    def test_knowledge_lands_at_the_agents(self):
        v = self.version()
        p = v.design.project
        self.client.post(f"/project/{p.pk}/knowledge/store", {"title": "Guidelines customer", "text": "# Requirements\r\nTight up to 2000 Pa"})
        self.assertContains(self.client.get(f"/project/{p.pk}/knowledge?file=guidelines-customer.md"), "Tight up to 2000 Pa")
        w = workflow.create_version(v.design, "again")
        self.assertIn("2000 Pa", w.text("knowledge/guidelines-customer.md"))
        self.assertIn("workstations", w.text("machine_park.yaml"))
        for evil in ("../x.md", "a/b.md", ".env", "x.py"):
            with self.assertRaises(ValueError):
                knowledge.path(p, evil)
        # Same title overwrites nothing
        self.assertEqual(self.client.post(f"/project/{p.pk}/knowledge/store", {"title": "Guidelines customer", "text": "x"}).status_code, 400)


class Configuration(Basis):
    def test_yaml_cuts_zu(self):
        v = self.filled()
        spec = v.data("spec.json")
        k = configurator.from_specification(spec)
        names = [p["name"] for p in spec["parameter"]]
        self.assertEqual([f.parameter for f in k.groups[0].fields], [p["name"] for p in spec["parameter"] if p["min"] < p["max"]])
        text = configurator.as_text(k).replace("  - parameter: width\n    label: ", "  - parameter: width\n    max: 90\n    label: ")
        self.assertIn("max: 90", text)
        configurator.file(v.design).write_text(text + "", encoding="utf-8")
        k = configurator.load(v.design, spec)
        with self.assertRaisesMessage(ValueError, "allowed is"):
            configurator.adopt(spec, {"width": "95"}, k)
        new, was = configurator.adopt(spec, {"width": "85,5"}, k)
        self.assertEqual(was, [("width", 80, 85.5)])
        # Hidden parameters cannot be changed through the customer view
        k.groups[0].fields[0].visible = False
        first_one = k.groups[0].fields[0].parameter
        self.assertEqual(configurator.adopt(spec, {first_one: "1"}, k, only_visible=True)[1], [])
        # Removed parameters are dropped, new ones are added
        spec["parameter"] = [p | ({"name": "whole_new"} if p["name"] == names[1] else {}) for p in spec["parameter"]]
        fields = [f.parameter for g in configurator.load(v.design, spec).groups for f in g.fields]
        self.assertIn("whole_new", fields)
        self.assertNotIn(names[1], fields)

    def test_preview(self):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        p = v.design.project
        self.assertContains(self.client.get(f"/project/{p.pk}/"), 'data-input_field="width"')
        self.assertContains(self.client.get(f"/design/{v.design_id}/configurator"), "Apply")
        self.assertTrue(configurator.file(v.design).exists())
        self.assertIn("## Requirements", v.text("specification.md"))
        r = self.client.post(f"/version/{v.pk}/preview", {"width": "100"})
        key = preview.launch(v, configurator.adopt(v.data("spec.json"), {"width": "100"})[0])
        self.assertTrue(jobs.wait(f"preview:{v.design_id}", 120))
        r = self.client.get(f"/version/{v.pk}/preview/{key}")
        self.assertContains(r, "violated")   # fixed requirement is 80 mm
        self.assertIn(key, r["HX-Trigger"])
        self.assertEqual(self.client.get(f"/version/{v.pk}/preview/{key}/scene.bin").status_code, 200)
        self.assertEqual(self.client.get(f"/version/{v.pk}/preview/{key}/spec.json").status_code, 404)
        file = preview.folder(v, key) / "measurement.json"   # circuit and software are not part of the preview and must not look violated
        m = json.loads(file.read_text())
        m["checks"] += [{"id": "A-98", "text": "Runtime on paper", "kind": "F", "method": "circuit", "status": "missing", "actual": None}, {"id": "A-99", "text": "Shape as wished", "kind": "W", "method": "measurement", "status": "missing", "actual": None}]
        file.write_text(json.dumps(m))
        r = self.client.get(f"/version/{v.pk}/preview/{key}")
        self.assertNotContains(r, "Runtime on paper")
        self.assertContains(r, "Shape as wished</li>")
        self.assertContains(self.client.post(f"/version/{v.pk}/preview", {"width": "9999"}), "allowed is")


class Production(Basis):
    SHEET_METAL = {"category": "sheet_metal", "thickness": 2, "blank": [1400, 300], "cut_length": 3400, "contours": 3, "bends": [{"side": "left", "length": 1390, "height": 30}]}

    def test_press_to_length_and_force(self):
        mp = production.lies_park(production.PRESET.read_text(encoding="utf-8"))
        small, large = mp.station("BEND-1"), mp.station("BEND-2")
        self.assertIn("1390 mm long", production.fits(small, "bending", self.SHEET_METAL, "S235JR", 3, mp))
        self.assertIsNone(production.fits(large, "bending", self.SHEET_METAL, "S235JR", 3, mp))
        # F = 1,33 · 510 · 1390 · 2² / 16
        self.assertAlmostEqual(production.press_force_kn(510, 1390, 2), 235.7, delta=0.2)
        self.assertIn("not intended", production.fits(mp.station("LASER-1"), "laser_cutting", self.SHEET_METAL, "PVC-U", 3, mp))
        self.assertEqual((mp.group("1.4301"), mp.group("DX51D+Z275"), mp.group("EN AW-6060 T66")), ("stainless", "steel", "aluminium"))
        self.assertAlmostEqual(production.duration_min(mp.station("LASER-1"), self.SHEET_METAL, 10), 8 + 10 * (0.3 + 0.85 + 0.09))

    def test_broken_one_park_becomes_rejected(self):
        for text in ("a: [", "workstations: []\nmaterial_groups: {}", production.PRESET.read_text(encoding="utf-8").replace("id: BEND-2", "id: BEND-1")):
            self.assertContains(self.client.post("/machine_park", {"text": text}), "Not saved")
        self.assertFalse(production.park_file().exists())
        self.assertContains(self.client.post("/machine_park", {"text": production.park_text()}), "Saved")

    def order(self):
        """Assembly of a sheet, an unclear part and a purchased part, without a CAD run."""
        v = self.version()
        parts = [("K01", "Sheet", "Made part", "S235JR"), ("K02", "Hood", "Made part", "PA6"), ("K03", "Motor", "Purchased part", "x")]
        s = json.loads(SPEC)
        s["components"] = [{"id": i, "name": n, "kind": a, "material": w, "density_kg_m3": 1000} for i, n, a, w in parts]
        for name, content in (("spec.json", s), ("production.json", {"K01": self.SHEET_METAL, "K02": {"category": "free", "envelope": [90, 80, 70], "chip_share": 0.5}}),
                             ("measurement.json", {"ok": True, "metrics": {"mass_kg": 9}, "checks": [], "bom": [
                                 {"pos": n, "id": i, "name": b, "kind": a, "material": w, "qty": 2, "mass_kg": 3} for n, (i, b, a, w) in enumerate(parts, 1)]})):
            (v.folder / name).write_text(json.dumps(content))
        for name in ("flat_pattern_K01_laser.dxf", "flat_pattern_K01.pdf", "drawing.pdf"):
            (v.folder / name).write_bytes(b"content " + name.encode())
        Version.objects.filter(pk=v.pk).update(status="done")
        return v

    def test_plan_release_and_terminal(self):
        v = self.order()
        plan = production.plane(v, 5)
        self.assertEqual([t["id"] for t in plan["pending"]], ["K02"])
        self.assertEqual([(s["process"], s["station"].id) for s in plan["parts"][0]["steps"]], [("laser_cutting", "LASER-1"), ("bending", "BEND-2")])
        self.assertContains(self.client.post(f"/version/{v.pk}/order", {"qty": 5}), "K02")
        self.assertEqual(Order.objects.count(), 0)
        self.client.post(f"/version/{v.pk}/process_plan/choice", {"part": "K02", "process": ["milling", "", ""]})
        r = self.client.post(f"/version/{v.pk}/order", {"qty": 5, "due_date": "2027-02-01"})
        nr = Order.objects.get().number
        self.assertEqual(r["HX-Redirect"], f"/order/{nr}/")
        self.assertContains(self.client.get(f"/order/{nr}/"), "waiting for previous step")
        self.assertEqual(self.client.post(f"/design/{v.design_id}/delete").status_code, 409)
        self.assertTrue(v.folder.exists())

        self.assertEqual(self.client.get("/api/v1/steps").status_code, 401)
        head = {"Authorization": f"Bearer {api.token()}"}
        get = lambda p: self.client.get("/api/v1" + p, headers=head).json()  # noqa: E731
        report_ = lambda i, **d: self.client.post(f"/api/v1/steps/{i}/feedback", d, content_type="application/json", headers=head)  # noqa: E731
        laser = get("/steps?workstation=LASER-1&status=pending")["steps"]
        bend_step = get("/steps?workstation=BEND-2")["steps"][0]
        self.assertEqual((len(laser), laser[0]["qty"], laser[0]["ready"], bend_step["ready"]), (1, 10, True, False))
        full = get(f"/steps/{laser[0]['id']}")
        self.assertEqual([d["file"] for d in full["documents"]], ["flat_pattern_K01_laser.dxf", "flat_pattern_K01.pdf"])
        self.assertEqual(b"".join(self.client.get(full["documents"][0]["url"], headers=head)), b"content flat_pattern_K01_laser.dxf")
        self.assertEqual(self.client.get(f"/api/v1/orders/{nr}/documents/model.py", headers=head).status_code, 404)

        i = laser[0]["id"]
        self.assertEqual(report_(i, kind="started").json()["status"], "running")
        for _ in range(2):   # the same report twice counts once
            self.assertEqual(report_(i, kind="partial_qty", good=4, scrap=1, key="abc").json()["good"], 4)
        self.assertEqual(report_(i, kind="done", good=6).json()["good"], 10)
        self.assertEqual((report_(i, kind="done").status_code, report_(i, kind="broken").status_code, report_(i, kind="done", good=-1).status_code), (409, 400, 400))
        self.assertTrue(get("/steps?workstation=BEND-2")["steps"][0]["ready"])
        self.assertEqual(get(f"/orders/{nr}")["status"], "running")
        assembly = WorkStep.objects.get(process="assembly")
        self.assertEqual(len(assembly.predecessor), 3)   # Sheet, hood, purchased parts

    def test_client(self):
        from http.server import ThreadingHTTPServer
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "interface"))
        from specproduce_client import SpecProduce, SpecProduceError
        header_lines = []

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                header_lines.append((self.path, self.headers["Authorization"]))
                good = self.headers["Authorization"] == "Bearer t"
                k = json.dumps({"steps": [{"id": 1}]} if good else {"error": "Token missing"}).encode()
                self.send_response(200 if good else 401)
                self.send_header("content-length", str(len(k)))
                self.end_headers()
                self.wfile.write(k)

            def log_message(self, *a):
                pass
        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        with mock.patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}):
            self.assertEqual(SpecProduce(f"http://127.0.0.1:{srv.server_port}", "t").steps("LASER-1"), [{"id": 1}])
            with self.assertRaises(SpecProduceError):
                SpecProduce(f"http://127.0.0.1:{srv.server_port}", "x").steps()
        self.assertIn("workstation=LASER-1", header_lines[0][0])

    def test_mesh_sees_only_die_interface(self):
        from .management.commands.start import only_interface
        app, start = only_interface(lambda e, s: [b"inside"]), mock.Mock()
        self.assertEqual(app({"PATH_INFO": "/api/v1/steps"}, start), [b"inside"])
        for path in ("/", "/machine_park", "/version/1/parameter", ""):
            self.assertEqual(app({"PATH_INFO": path}, start), [b"Not Found"])

    def test_derivation_out_geometry(self):
        sys.path.insert(0, str(Path(__file__).parent / "cad"))
        import ezdxf
        import production_data as f
        from build123d import Align, Box, Cylinder, Pos
        plate = Box(200, 100, 3) - Pos(50, 0, 0) * Cylinder(5, 10)
        shaft = Cylinder(20, 100) + Pos(0, 0, 60) * Cylinder(10, 20)
        parts = {"K01": [plate], "K02": [shaft], "K03": [Box(50, 50, 50) - Pos(0, 0, 10) * Box(30, 20, 60)], "K04": [Box(600, 20, 20, align=Align.MIN) - Pos(100, 10, 10) * Cylinder(4, 50)]}
        d = f.derive({"components": [{"id": k, "kind": "Made part"} for k in parts]}, parts, {}, {"K04": {"axis": "x"}})
        self.assertEqual((d["K01"]["category"], d["K01"]["blank"], d["K01"]["contours"]), ("plate", [200, 100], 2))
        self.assertAlmostEqual(d["K01"]["cut_length"], 600 + 31.4, delta=0.1)
        self.assertEqual((d["K02"]["category"], d["K02"]["diameter"], d["K02"]["length"]), ("turned_part", 40, 120))
        self.assertEqual((d["K03"]["category"], d["K04"]["category"], d["K04"]["length"], d["K04"]["rework"]), ("free", "profile", 600, True))
        f.laser_dxf(plate, self.tmp / "l.dxf")
        msp = ezdxf.readfile(self.tmp / "l.dxf").modelspace()
        self.assertEqual((len(msp.query("LINE")), [round(c.dxf.radius, 3) for c in msp.query("CIRCLE")]), (4, [5.0]))


class Code(Basis):
    def test_forbidden_code(self):
        main_body = "\ndef build(p): pass\ndef metrics(p, part): return {}\n"
        for evil in ("import os", "from build123d import os", "from build123d import export_step", "open('x')",
                      "().__class__", "import build123d\nbuild123d.persistence.os", "eval('1')", "x = __import__"):
            self.assertTrue(check(evil + main_body), evil)
        self.assertEqual(check(CODE), [])

    def test_process_sees_not_any_key(self):
        with mock.patch("studio.engine.execution.run", return_value=(0, "")) as job:
            execution.build_version(self.filled().folder)
        self.assertFalse([k for k in job.call_args.args[2] if "ANTHROPIC" in k or "KEY" in k])

    def test_utility_value(self):
        self.assertEqual(specification.load(SPEC).utility_values()[0], ("Bent part", 81.2))
        self.assertTrue(agents.key_present())


class Verifications(SimpleTestCase):
    """FEM, MuJoCo and sheet metal against hand calculations."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        sys.path.insert(0, str(Path(__file__).parent / "cad"))
        cls.folder = Path(tempfile.mkdtemp())

    def test_cantilever(self):
        import fem
        from build123d import Align, Box
        b = Box(200, 20, 10, align=(Align.MIN, Align.CENTER, Align.CENTER))
        w, _ = fem.calculate([{"name": "b", "solid": [{"form": b, "e": 210000, "nu": 0.3, "yield_strength": 235}], "mesh": 5,
                            "fixed": [{"box": [0, -10, -5, 0, 10, 5]}], "last": [{"box": [200, -10, -5, 200, 10, 5], "force": [0, 0, -100]}]}], self.folder)
        self.assertAlmostEqual(w["fem_b_deformation_mm"], 0.762, delta=0.015)      # F l³ / (3 E I)
        self.assertAlmostEqual(w["fem_b_stress_tip_mpa"], 60, delta=4)       # 6 F l / (b h²)

    def test_unchanged_one_fall_comes_out_dem_cache(self):
        import fem
        from build123d import Align, Box
        def case(h, f):
            return {"name": "s", "solid": [{"form": Box(100, 20, h, align=(Align.MIN,) * 3), "e": 210000, "nu": 0.3, "yield_strength": 235}], "mesh": 8,
                    "fixed": [{"box": [0, 0, 0, 0, 20, h]}], "last": [{"box": [100, 0, 0, 100, 20, h], "force": [0, 0, -f]}]}
        cache = self.folder / "cache"
        erst, _ = fem.calculate([case(10, 100)], self.folder, cache)
        with mock.patch.object(fem, "strength", side_effect=AssertionError("recalculated")):
            self.assertEqual(fem.calculate([case(10, 100)], self.folder, cache)[0], erst)
            for different in (case(11, 100), case(10, 120)):
                self.assertRaises(AssertionError, fem.calculate, [different], self.folder, cache)

    def test_title_block_text_stays_in_its_field(self):
        import drawing
        self.assertEqual(drawing.fitted("ISO 2768-mK", 2.5, 57), ("ISO 2768-mK", 2.5))
        value, h = drawing.fitted("ISO 2768-mK except printed mating features and textile, which use the stated fit allowances", 2.5, 57)
        self.assertTrue(value.endswith("…") and h == 1.6 and len(value) * .75 * h <= 57, value)

    def test_heat_two_layered(self):
        import fem
        from build123d import Align, Box, Pos
        a = Box(50, 40, 40, align=(Align.MIN, Align.CENTER, Align.CENTER))
        c = Pos(50, 0, 0) * Box(2, 40, 40, align=(Align.MIN, Align.CENTER, Align.CENTER))
        w, _ = fem.calculate([{"name": "w", "kind": "heat", "solid": [{"form": a, "lambda": 0.04}, {"form": c, "lambda": 200}], "mesh": 8, "margin": [
            {"box": [0, -20, -20, 0, 20, 20], "t": 20, "alpha": 8}, {"box": [52, -20, -20, 52, 20, 20], "t": -10, "alpha": 25}]}], self.folder)
        flow = 30 / (1 / 8 + 1.25 + 1 / 25)
        self.assertAlmostEqual(w["fem_w_heat_flow_w"], flow * 0.0016, delta=0.001)
        for value in ("t_inner_min_c", "t_inner_max_c"):   # one-dimensional, so both are the same
            self.assertAlmostEqual(w[f"fem_w_{value}"], 20 - flow / 8, delta=0.05)

    def test_unbalance_and_door(self):
        import math

        import motion
        from build123d import Align, Box
        parts = {"K01": [Box(500, 40, 700, align=(Align.MIN,) * 3)]}   # 2.8 kg at 200 kg/m³
        w0, wf = 2 * math.pi * 7, 2 * math.pi * 25
        cases = [{"name": "v", "elapsed": 3, "gravity_force": (0, 0, 0), "collision": False, "solid": [{"name": "a", "parts": ["K01.1"], "pivots": [
            {"kind": "thrust", "axis": [0, 0, 1], "stiffness": 2.8 * w0 ** 2, "damping": 15}]}],
            "forces": [{"solid": "a", "point": [250, 20, 350], "rotating": {"axis": "x", "amount": 10, "hz": 25}}]},
            {"name": "t", "elapsed": 1, "solid": [{"name": "a", "parts": ["K01.1"], "pivots": [{"kind": "turn", "axis": [0, 0, 1], "point": [0, 0, 0]}]}],
             "forces": [{"solid": "a", "point": [500, 0, 350], "force": [0, -2, 0], "co_rotating": True}]}]
        w, _ = motion.calculate(cases, parts, {"K01": 200}, self.folder)
        self.assertAlmostEqual(w["mbs_v_a_amplitude_mm"], 1e3 * 10 / 2.8 / math.hypot(w0 ** 2 - wf ** 2, 15 / 2.8 * wf), delta=0.003)
        inertia_value = 2.8 * (0.5 ** 2 + 0.04 ** 2) / 3
        self.assertAlmostEqual(w["mbs_t_a_max_deg"], math.degrees(0.5 * 2 * 0.5 / inertia_value), delta=0.5)

    def test_bent_part(self):
        from sheet_metal import BentPart
        k = BentPart(300, 200, 2, {"left": 30, "right": 30}, holes=[(50, 60, 8)])
        # Blank: 2 flanges, per bend 2 (r + t) - arc length of shortening
        self.assertAlmostEqual(k.flat_pattern()["quantity"][0], 300 + 60 - 2 * (8 - 3.14159 / 2 * 2.8), places=2)
        self.assertTrue(k.part().is_valid and all(r[3] for r in k.rules()))
        self.assertTrue(any(not r[3] for r in BentPart(300, 200, 2, {"left": 30}, holes=[(7, 60, 4)]).rules()))


DEMO = Path(__file__).parent / "example" / "3_ventilation_unit" / "parts"


class CalcRun(SimpleTestCase):
    """The full run remembers sections and checks and names part, function and line when something fails."""
    CODE = """from build123d import Box, Cylinder, Pos
def plate(p):
    return Box(p["l"], 40, 10) - Cylinder(p["d"] / 2, 30)
def brick(p):
    if p["l"] > 100.5:
        raise ValueError("too long for the block")
    return Pos(0, 0, 10) * (Box(20, 20, 10) - Cylinder(p["d"] / 2, 30))
def build(p):
    return {"K01": plate(p), "K02": [brick(p)]}
def metrics(p, parts):
    return {}
"""

    def build_version(self, code, folder):
        spec = json.loads(SPEC) | {"parameter": [{"name": n, "value": w, "min": w - 1, "max": w + 1, "description": n} for n, w in (("l", 100), ("d", 8))],
                                   "components": [{"id": k, "name": k, "material": "x", "density_kg_m3": 1000, "kind": "Made part"} for k in ("K01", "K02")]}
        (folder / "spec.json").write_text(json.dumps(spec))
        (folder / "model.py").write_text(code)
        return execution.build_version(folder)

    def test_error_mentions_function_and_item_row(self):
        with tempfile.TemporaryDirectory() as t:
            m = self.build_version(self.CODE, Path(t))
        error = " ".join(m["stress_test"]["error"])
        self.assertLess(m["stress_test"]["passed"], m["stress_test"]["cases"])
        self.assertIn("brick", error)
        self.assertIn("line 6", error)

    def test_temp_cache_changes_no_result(self):
        good = self.CODE.replace("> 100.5", "> 900")
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.build_version(good, Path(a))
            twice = self.build_version(good.replace("Box(20, 20, 10)", "Box(24, 20, 10)"), Path(a))   # with the cache of the first version
            fresh = self.build_version(good.replace("Box(20, 20, 10)", "Box(24, 20, 10)"), Path(b))
        for k in ("metrics", "collisions", "stress_test", "checks"):
            self.assertEqual(twice[k], fresh[k], k)


class Projection(SimpleTestCase):
    def test_mesh_how_exact(self):
        """The fast projection of large assemblies shows the same picture as the exact one: position, size and what covers what at the front."""
        sys.path.insert(0, str(Path(__file__).parent / "cad"))
        import drawing
        from build123d import Box, Compound, Cylinder, Pos
        form = Compound(children=[Pos(0, 0, 0) * Box(100, 40, 20), Pos(20, 5, 30) * Cylinder(10, 40), Pos(-30, 60, 0) * Box(20, 20, 20)])
        for look, top in ((v["dir"], v["up"]) for v in drawing.VIEWS.values()):
            with self.subTest(look=look):
                exact = form.project_to_viewport(tuple(1000 * c for c in look), top, (0, 0, 0))[0]
                mesh = drawing.project_to_mesh(form, look, top)
                for a, b in zip(drawing.edges_bbox(exact), drawing.edges_bbox(mesh)):
                    self.assertAlmostEqual(a, b, delta=0.4)
                self.assertAlmostEqual(sum(e.length for e in mesh) / sum(e.length for e in exact), 1, delta=0.03)
        with mock.patch.object(drawing, "LARGE", 3), mock.patch.object(Compound, "project_to_viewport", side_effect=AssertionError("exact projection")):
            self.assertTrue(drawing.project_to_iso(form))
            self.assertTrue(drawing.project_to(form, "in_front", False)[0])


class Parts(Basis):
    def test_upload_checking_delete(self):
        p = Project.create_new("Bearing")
        site = f"/project/{p.pk}/parts"
        self.assertContains(self.client.get(site), "Upload part")
        step = (DEMO / "DUMMY-1003" / "model.step").read_bytes()
        fields = {"article_number": "A-7", "designation": "Buffer", "kind": "Made part", "material": "S235JR", "mass_kg": "0,5", "processing": ["turning", "", ""]}
        r = self.client.post(site + "/store", fields | {"step": SimpleUploadedFile("x.stp", step)})
        self.assertRedirects(r, site + "?part=A-7")
        t = parts.find(p, "A-7")
        self.assertEqual((t.a.mass_kg, t.a.processing, t.geometry["envelope"]), (0.5, ["turning"], [40, 40, 30]))
        self.assertContains(self.client.get(site + "?part=A-7"), "Turning")
        self.assertEqual(self.client.get(site + "/A-7/scene.json").status_code, 200)
        for wrong in ({"article_number": "../x"}, {"article_number": "A-7"}, {"article_number": "A-8", "step": SimpleUploadedFile("x.step", b"ISO-10303-21; broken")}):
            self.assertEqual(self.client.post(site + "/store", fields | wrong).status_code, 400)
        self.assertEqual(list(parts.all_items(p)), ["A-7"])
        self.client.post(site + "/delete", {"number": "A-7"})
        self.assertEqual(parts.all_items(p), {})

    def test_markdown_as_source(self):
        p = Project.create_new("Bearing")
        md = (DEMO / "DUMMY-2001" / "part.md").read_bytes()
        self.client.post(f"/project/{p.pk}/parts/store", {"kind": "Purchased part", "md": SimpleUploadedFile("part.md", md)})
        t = parts.find(p, "DUMMY-2001")
        self.assertEqual((t.a.kind, t.a.processing), ("Made part", ["laser_cutting"]))
        self.assertIn("dummy", t.text)
        (t.folder / "part.md").write_text("---\nkind: Nonsense\n---\n")   # broken by hand
        self.assertContains(self.client.get(f"/project/{p.pk}/parts?part=DUMMY-2001"), "Something is wrong")

    def test_suggestion_of_agents(self):
        p = Project.create_new("Bearing")
        (p.folder / "knowledge" / "a.md").write_text("# Rule\nStainless steel only.")
        reply = {"designation": "Bush", "kind": "Made part", "material": "1.4301", "density_kg_m3": 7900, "mass_kg": None, "manufacturer": "", "norm": "",
                   "purpose": "Supports the shaft.", "processing": ["turning"], "assembly_note": "", "data": [{"name": "bore_d_mm", "value": 20}], "uncertain": ["Material is estimated"]}

        class Model(Playbook):
            def with_structured_output(self, schema, method=None, **kw):
                assert method == "json_schema"
                return self | (lambda m: schema.model_validate_json(m.text))

        llm = Model(steps=[json.dumps(reply)])
        with mock.patch.object(agents, "language_model", return_value=llm):
            r = self.client.post(f"/project/{p.pk}/parts/suggestion", {"article_number": "B-1", "material": "1.4404", "keywords": "Bush for shaft 20"})
        self.assertContains(r, "Material is estimated")
        self.assertContains(r, 'value="1.4404"')   # What was entered stays
        self.assertContains(r, 'value="turning" selected')
        self.assertContains(r, "bore_d_mm: 20")
        self.assertIn("Stainless steel only", llm.seen[0][1].content)
        self.assertEqual(parts.all_items(p), {})

    def test_im_final_assembly(self):
        """The code gets the part from the library, mass and article number come from part.md."""
        v = self.version()
        p = v.design.project
        shutil.copytree(DEMO / "DUMMY-1003", p.folder / "parts" / "DUMMY-1003")
        parts.pass_along(v)
        s = json.loads(SPEC) | {"components": [{"id": "K01", "name": "Plate", "kind": "Made part", "material": "S235JR", "density_kg_m3": 7850},
                                                {"id": "K02", "name": "Buffer", "kind": "Purchased part", "material": "NR/steel", "density_kg_m3": 1, "article": "DUMMY-1003"}]}
        (v.folder / "spec.json").write_text(json.dumps(s))
        (v.folder / "model.py").write_text("from build123d import *\nfrom parts import load\ndef build(p):\n    return {'K01': [Box(100, 100, 5)], 'K02': [Pos(0, 0, 17.5) * load('DUMMY-1003')]}\n"
                                            "def metrics(p, parts):\n    return {}\n")
        m = execution.build_version(v.folder)
        self.assertTrue(m["ok"], m.get("error"))
        self.assertEqual((m["bom"][1]["article"], m["bom"][1]["mass_kg"], m["metrics"]["collision_mm3"]), ("DUMMY-1003", 0.045, 0))
        self.assertEqual(parts.check({"components": [{"id": "K09", "article": "MISSING"}]}, parts.all_items(p))[0], ["K09: article MISSING does not exist in the parts library"])


    def test_technical_data(self):
        """Data come from form and part.md, contradictions with the STEP model are noticed."""
        p = Project.create_new("Bearing")
        site = f"/project/{p.pk}/parts"
        step = (DEMO / "DUMMY-1003" / "model.step").read_bytes()
        fields = {"article_number": "A-7", "designation": "Buffer", "kind": "Purchased part", "data": "height_z_mm: 30\npin_d_mm: 40,0\nhardness: 55 Shore A"}
        self.client.post(site + "/store", fields | {"step": SimpleUploadedFile("x.step", step)})
        t = parts.find(p, "A-7")
        self.assertEqual((t.a.data, t.deviations), ({"height_z_mm": 30, "pin_d_mm": 40, "hardness": "55 Shore A"}, []))
        self.assertContains(self.client.get(site + "?part=A-7"), "pin_d_mm: 40")
        self.client.post(site + "/store", fields | {"so_far": "A-7", "data": "height_z_mm: 25\npin_d_mm: 12"})
        self.assertEqual(len(parts.find(p, "A-7").deviations), 2)
        self.assertContains(self.client.get(site + "?part=A-7"), "do not match")
        self.assertEqual(self.client.post(site + "/store", fields | {"so_far": "A-7", "data": "without a value"}).status_code, 400)


class LinearAxis(Basis):
    """Example from uploaded purchased parts: made parts follow their technical data, articles can be swapped."""
    FOLDER = Path(__file__).parent / "example" / "6_linear_axis"
    SWAP = {"article-K08": "23HS22-2804S", "article-K09": "COUPLING-6.35X8"}

    def setup(self):
        v = self.version()
        shutil.copytree(self.FOLDER / "parts", v.design.project.folder / "parts", dirs_exist_ok=True)
        parts.pass_along(v)
        for n in ("spec.json", "model.py"):
            shutil.copy2(self.FOLDER / n, v.folder / n)
        return v

    def test_library_actual_consistent(self):
        v = self.setup()
        spec, bib = v.data("spec.json"), parts.all_items(v.design.project)
        self.assertEqual(specification.load(v.text("spec.json")).v_model()[0], [])
        self.assertEqual([(t.number, t.error, t.deviations) for t in bib.values() if t.error or t.deviations], [])
        self.assertEqual(parts.check(spec, bib), ([], []))
        self.assertEqual(execution.check(v.text("model.py")), [])
        self.assertEqual([f["id"] for f in parts.swappable(spec, bib)], ["K08", "K09"])
        with self.assertRaises(ValueError):
            parts.swap_article(spec, {"article-K08": "KFL08"}, bib)
        k = configurator.lies((self.FOLDER / "configurator.yaml").read_text(encoding="utf-8"))
        self.assertEqual({f"article-{n}": a for n, a in k.presets[-1].article.items()}, self.SWAP)
        self.assertEqual(configurator.lies(configurator.as_text(k)), k)
        self.client.post(f"/version/{v.pk}/preset", self.SWAP | {"preset": "Strong"})
        self.assertEqual(configurator.load(v.design, spec).presets[-1].article, k.presets[-1].article)

    def test_swap_changes_die_design_work(self):
        v = self.setup()
        spec, bib = v.data("spec.json"), parts.all_items(v.design.project)
        jobs = {}
        for name, choice in {"as delivered": {}, "motor only": {"article-K08": self.SWAP["article-K08"]}, "motor and coupling": self.SWAP}.items():
            dest = self.tmp / name
            shutil.copytree(v.folder, dest)
            (dest / "spec.json").write_text(json.dumps(parts.swap_article(spec, choice, bib)[0]), encoding="utf-8")
            jobs[dest] = subprocess.Popen([sys.executable, "-I", str(execution.WORKER), str(dest), "--preview"], env=execution.environment(dest))
        res = {}
        for dest, job in jobs.items():
            job.wait()
            m = json.loads((dest / "measurement.json").read_text(encoding="utf-8"))
            self.assertTrue(m["ok"], m.get("error"))
            res[dest.name] = ([p["id"] for p in execution.violated(m)], m["metrics"])
        self.assertEqual({n: e[0] for n, e in res.items()}, {"as delivered": [], "motor only": ["A-03", "A-06"], "motor and coupling": []})
        self.assertGreater(res["motor and coupling"][1]["height_z_mm"], res["as delivered"][1]["height_z_mm"] + 5)
        self.assertLess(res["motor and coupling"][1]["hole_offset_max_mm"], 0.01)

    def test_new_ones_version_with_other_article(self):
        v = self.setup()
        shutil.rmtree(v.folder / "parts" / "23HS22-2804S")   # only uploaded after this version
        with mock.patch.object(workflow, "launch"):
            self.client.post(f"/version/{v.pk}/parameter", self.SWAP)
        new = v.design.versions.get(number=2)
        self.assertEqual(new.instruction, "Components: K08 17HS19-2004S1 → 23HS22-2804S, K09 COUPLING-5X8 → COUPLING-6.35X8")
        self.assertEqual({k["id"]: k.get("article") for k in new.data("spec.json")["components"]}["K08"], "23HS22-2804S")
        self.assertTrue((new.folder / "parts" / "23HS22-2804S" / "model.step").exists())


class ManualWork(Basis):
    CODE = """from sheet_metal import BentPart
from build123d import *
def kt(p):
    return BentPart(p["l"], 100, 2, {"left": 30, "right": 30})
def sheet_parts(p):
    return {"K01": kt(p)}
def build(p):
    t = kt(p).part()
    return {"K01": [t, Pos(0, 0, 100) * t.mirror(Plane.XY)], "K02": [Pos(p["l"] / 2, 50, -10) * Box(40, 40, 20)]}
def metrics(p, parts):
    return {}
"""

    def subassembly(self):
        s = json.loads(SPEC)
        s["parameter"] = [{"name": "l", "description": "Length", "value": 200, "min": 180, "max": 260, "unit": "mm"}]
        s["requirements"] = [{"id": "A1", "text": "x", "kind": "F", "check_spec": None}]
        s["components"] = [{"id": k, "name": k, "kind": "Made part", "material": "S235JR", "density_kg_m3": 7850} for k in ("K01", "K02")]
        v = self.version()
        for n, t in (("spec.json", json.dumps(s)), ("model.py", self.CODE), ("analysis.md", "x")):
            (v.folder / n).write_text(t)
        return v, s

    HOLE = {"id": "H1", "kind": "hole", "part": "K01", "instance": 1, "area": "-z", "u": {"start": "max", "mm": 40}, "v": {"start": "centre", "mm": 0}, "through": "wall", "d": 9}

    def test_hole_in_3d_blank_and_to_new_one_masses(self):
        v, s = self.subassembly()
        postprocessing.write(v.folder, [self.HOLE])
        m = execution.build_version(v.folder, export=True)
        self.assertTrue(m["ok"], m.get("error"))
        self.assertEqual((m["export_error"], m["sheet_metal_violations"], m["checks"][-1]["status"]), ([], [], "met"))
        self.assertEqual(m["stress_test"]["passed"], m["stress_test"]["cases"])
        import ezdxf
        circles = lambda: [round(c.dxf.radius, 2) for c in ezdxf.readfile(v.folder / "flat_pattern_K01_laser.dxf").modelspace().query("CIRCLE")]  # noqa: E731
        self.assertEqual(circles(), [4.5])
        s["parameter"][0]["value"] = 250
        (v.folder / "spec.json").write_text(json.dumps(s))
        self.assertEqual(execution.build_version(v.folder)["checks"][-1]["status"], "met")
        postprocessing.write(v.folder, [self.HOLE | {"u": {"start": "max", "mm": 1}}])
        self.assertEqual([p["id"] for p in execution.violated(execution.build_version(v.folder))], ["H1"])

    def test_part_out_inventor(self):
        v, s = self.subassembly()
        self.assertTrue(execution.build_version(v.folder, export=True)["ok"])
        Version.objects.filter(pk=v.pk).update(status="done")
        site = f"/version/{v.pk}/touch_up"
        self.assertContains(self.client.get(site), "Continue in Inventor")
        raw = (v.folder / "part_K01.step").read_bytes()
        with mock.patch.object(workflow, "launch") as start:
            wrong = self.client.post(site + "/build", {"part": "K02", "hand": "[]", "step": SimpleUploadedFile("a.step", (DEMO / "DUMMY-1001" / "model.step").read_bytes())})
            self.assertContains(wrong, "away from its place", status_code=400)
            self.assertEqual(self.client.post(site + "/build", {"hand": "[]"}).status_code, 400)
            self.client.post(site + "/build", {"part": "K01", "hand": "[]", "step": SimpleUploadedFile("a.step", raw)})
        n = v.design.versions.get(number=2)
        self.assertEqual((start.call_args[0][0].pk, postprocessing.listing(n)[0]["file"]), (n.pk, "H1_K01.step"))
        m = execution.build_version(n.folder)
        Version.objects.filter(pk=n.pk).update(status="done")
        n.refresh_from_db()
        self.assertEqual([(p["id"], p["status"]) for p in m["checks"][1:]], [("H1", "met"), ("H-K01", "manual")])
        self.assertTrue(n.data("production.json")["K01"]["external_edited"])
        production.put_choice(n.design, "K02", process=["milling"])
        with self.assertRaisesMessage(ValueError, "without a new laser file: K01"):
            production.release_version(n, 1)
        postprocessing.replace_document(n, "flat_pattern_K01_laser.dxf", b"0\nSECTION", "")
        self.assertEqual(production.release_version(n, 3, confirmed=True).steps.get(process="assembly").qty, 3)
        s["parameter"][0]["value"] = 250   # new dimension: the Inventor version no longer fits and is not silently installed
        (n.folder / "spec.json").write_text(json.dumps(s))
        m = execution.build_version(n.folder)
        self.assertEqual((m["checks"][-1]["status"], m["metrics"]["length_x_mm"]), ("violated", 250))
        self.assertIn("different shape", m["checks"][-1]["text"])

    def test_drawing_replace_with(self):
        v = self.version()
        (v.folder / "measurement.json").write_text(json.dumps({"ok": True, "metrics": {"mass_kg": 1}, "checks": []}))
        (v.folder / "drawing.pdf").write_bytes(b"%PDF-old")
        Version.objects.filter(pk=v.pk).update(status="done")
        v.refresh_from_db()
        new = lambda n, b: self.client.post(f"/version/{v.pk}/document", {"name": n, "file": SimpleUploadedFile("a", b), "remark": "Dimension added"}).status_code  # noqa: E731
        self.assertEqual((new("drawing.pdf", b"not a pdf"), new("model.py", b"%PDF-x"), new("drawing.pdf", b"%PDF-new")), (400, 400, 302))
        self.assertEqual((v.folder / "drawing.pdf").read_bytes(), b"%PDF-new")
        self.assertIn("changed manually", production._documents(v, "milling", "")[0]["title"])
        self.client.post(f"/version/{v.pk}/document", {"name": "drawing.pdf", "go_back": 1})
        self.assertEqual(((v.folder / "drawing.pdf").read_bytes(), postprocessing.replaced_documents(v)), (b"%PDF-old", {}))
        Order.objects.create(number="FA-1", version=v, qty=1)
        self.assertEqual(new("drawing.pdf", b"%PDF-new"), 400)

    def test_listing_becomes_checked(self):
        v, _ = self.subassembly()
        foreign = {"id": "H2", "kind": "file", "part": "K01", "file": "x.step", "state": {}}
        for wrong in ([self.HOLE | {"d": -1}], [self.HOLE, self.HOLE], [foreign], [self.HOLE | {"through": "depth"}]):
            with self.assertRaises(ValueError):
                postprocessing.lies(v, json.dumps(wrong))


class Table(Basis):
    """Example made only of panel material: build the presets of the configurator and draw the cutting plan."""
    FOLDER = Path(__file__).parent / "example" / "4_rope_cross_table"

    def test_presets_and_cutting_plan(self):
        text = (self.FOLDER / "spec.json").read_text(encoding="utf-8")
        specification.load(text)
        k = configurator.lies((self.FOLDER / "configurator.yaml").read_text(encoding="utf-8"))
        cad = Path(execution.WORKER).parent
        for preset in k.presets:
            spec, _ = configurator.adopt(json.loads(text), preset.values, k)
            folder = self.tmp / preset.name
            folder.mkdir()
            shutil.copy2(self.FOLDER / "model.py", folder)
            (folder / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
            subprocess.run([sys.executable, "-I", str(cad / "worker.py"), str(folder), "--preview"], check=True)
            m = json.loads((folder / "measurement.json").read_text(encoding="utf-8"))
            self.assertTrue(m["ok"], m.get("error"))
            self.assertEqual([p["id"] for p in execution.violated(m)], [], preset.name)
        self.assertEqual(m["metrics"]["bores"], 0)
        plan = {"plate": [2500, 1250], "gap": 3, "parts": [{"part": "K01", "plate": i, "x": 0, "y": 0, "l": 1200, "b": 640} for i in (1, 2, 3)]}
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); from blank import panel_plan; "
                "panel_plan(json.loads(sys.argv[2]), {'K01': {'name': 'Panel'}}, 'Table', 'X', dict.fromkeys("
                "('material', 'stock', 'tolerance', 'mass', 'version', 'created', 'checked', 'status', 'project'), '-'), sys.argv[3])")
        subprocess.run([sys.executable, "-c", code, str(cad), json.dumps(plan), str(self.tmp / "plan")], check=True)
        self.assertTrue((self.tmp / "plan.pdf").read_bytes().startswith(b"%PDF"))
        self.assertTrue(views.PART_FILE.fullmatch("cutting_plan.pdf"))
