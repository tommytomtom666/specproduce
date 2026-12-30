"""Rulebook: calculation core, pages, configurator, check on the model and handover to the agents. Without API calls."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

from . import workflow, execution, extract, configurator, rulebook, specification, parts, preview, knowledge
from .cad import rules as core
from .models import Design, Project
from .tests import ANALYSIS, SPEC, Basis, Playbook, write

TABLE = Path(__file__).parent / "example" / "7_rule_table"


def rule(nr, when, then, **more):
    v = lambda listing: [dict(zip(("quantity", "op", "value"), x)) for x in listing]  # noqa: E731
    return {"id": f"RB-{nr:02d}", "name": f"Rule {nr}", "when": v(when), "then": v(then)} | more


def param(name, start, end, **more):
    return {"name": name, "min": start, "max": end, "description": name} | more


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
        self.assertContains(r, "width above 100.5")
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
        preview._active_run[v.design_id][1].wait(120)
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
