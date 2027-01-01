"""Changes to a finished design: specify, answer, approve, build, accept. Plus specification folder and tool folder. Without API calls."""
import copy
import io
import zipfile
from unittest import mock

import yaml
from django.core.files.uploadedfile import SimpleUploadedFile

from .ai import agents
from .design import changes, specs, versions
from .engine import toolbox
from .pipeline import workflow
from .spec import configurator, rulebook, specification
from .models import Design, Version
from .tests import VModel, Basis, Playbook, report, reviewer, write

TOOL = '''"""Flat lids that lie on a block."""
from build123d import Box, Pos


def lid(length, width, z):
    """Lid of 3 mm, length and width in mm, z = height of its underside."""
    return Pos(0, 0, z + 1.5) * Box(length, width, 3)
'''
CODE = VModel.COARSE.replace("import Box, Pos", "import Box, Cylinder, GeomType, Pos").replace('''{"K02": Pos(0, 0, 10) * Box(20, 20, 10)}''', '''{"K02": Pos(0, 0, 10) * (Box(20, 20, 10) - Cylinder(p["d"] / 2, 30))}''').replace(
    '''    return {"calc''', '''    k = [e.radius * 2 for e in parts["K02"][0].edges() if e.geom_type == GeomType.CIRCLE]\n    return {"hole_mm": max(k), "calc''')
WITH_LID = CODE.replace("import Box, Cylinder, GeomType, Pos\n", "import Box, Cylinder, GeomType, Pos\nfrom tools.lids import lid\n").replace(
    "return b1(p) | b2(p)", 'return b1(p) | b2(p) | {"K03": [lid(20 + 2 * p["edge"], 20, 15)] if p["lid"] else []}').replace(
    '"seat_z"', '"lid_mm": parts["K03"][0].bounding_box().size.X if "K03" in parts else 0, "seat_z"')
PROPOSAL = "## Why\n\nDust.\n\n## What Changes\n\n- A lid\n"
TASKS = "## 1. Build\n\n- [ ] 1.1 Lid\n- [ ] 1.2 Metric\n"


def delta(limit=24, **more):
    return {"added": {
        "parameter": [{"name": "lid", "value": 0, "min": 0, "max": 1, "unit": "", "description": "Lid against dust", "integer": True}, {"name": "edge", "value": 2, "min": 1, "max": 4, "description": "Edge of the lid"}],
        "components": [{"id": "K03", "name": "Lid", "material": "x", "density_kg_m3": 1000, "kind": "Made part", "process": ["milling"], "optional": True, "qty": "lid", "envelope_mm": ["20 + 2 * edge", 20, 3]}],
        "requirements": [{"id": "A5", "text": "The lid covers the block", "kind": "F", "source": "User", "level": "Part", "reference": "K02", "test": {"method": "scenario", "description": "Length of the lid"},
                          "scenarios": [{"name": "With lid", "when": {"lid": 1}, "then": [{"metric": "lid_mm", "op": ">=", "limit": limit}]},
                                        {"name": "Lid with the widest edge", "when": {"lid": 1, "edge": 4}, "then": [{"metric": "lid_mm", "op": "==", "limit": 28}]}]}]},
        "assumptions": ["The lid only keeps out dust."]} | more


def group(components=("K02", "K03")):
    return {"subassemblies": [{"id": "B2", "name": "Group 2", "task": "carries", "interfaces": "z = 5", "components": list(components)}]}


class Change(VModel):
    """One change from the wish in the configurator to the accepted specification."""

    def finished(self):
        """A finished design without agents."""
        v = self.ready()
        (v.folder / "model.py").write_text(CODE, encoding="utf-8")
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        self.assertIn(v.status, ("done", "deviation"), v.error)
        return v

    def now(self, llm):
        """Views start the run in the background, here it runs at once with a script."""
        return mock.patch.object(workflow, "launch", lambda v, ab=1: workflow.run_pass(Version.objects.get(pk=v.pk), ab, llm() if callable(llm) else llm))

    def documents(self, d=None, questions=()):
        return [write("/change/proposal.md", PROPOSAL), write("/change/design.md", "## Concept\n\nLies on top.\n"), write("/change/tasks.md", TASKS),
                write("/change/delta.yaml", yaml.safe_dump(d or delta(modified=group()))), write("/change/questions.yaml", yaml.safe_dump({"questions": list(questions)}))]

    def specified(self, base, d=None):
        """An open change whose documents were written by hand."""
        v = changes.create(base.design, "The block needs a lid against dust.", "Lid")
        changes.by_hand(v)
        for name, content in (("proposal.md", PROPOSAL), ("tasks.md", TASKS), ("delta.yaml", yaml.safe_dump(d or delta(modified=group())))):
            changes.store(v, name, content)
        v.refresh_from_db()
        return v

    def built(self, base, d=None, code=WITH_LID, tool=TOOL):
        v = self.specified(base, d)
        changes.apply(v)
        if tool:
            toolbox.save(v.folder, "lids", tool)
        (v.folder / "model.py").write_text(code, encoding="utf-8")
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        return v

    def test_from_the_wish_to_the_accepted_specification(self):
        base = self.finished()
        b, p = base.design, base.design.project
        self.assertEqual(specs.valid(b), base)
        page = self.client.get(f"/project/{p.pk}/")
        self.assertContains(page, "Add what the configurator cannot do yet")

        # Specify: the first attempt forgets the subassembly, the app says so
        llm = Playbook(steps=[*self.documents(delta(), [{"question": "How far may the lid stick out?", "assumption": "2 mm"}]), ("change_checking", {}), write("/spec.json", "{}"),
                              write("/change/delta.yaml", yaml.safe_dump(delta(modified=group()))), ("change_checking", {}), "The lid lies on the block."])
        with self.now(llm):
            r = self.client.post(f"/design/{b.pk}/change/new", {"wish": "The block needs a lid against dust.", "title": "Lid"})
        v = b.versions.get(number=2)
        self.assertRedirects(r, f"/version/{v.pk}/change")
        self.assertEqual((v.status, v.change), ("release", "lid"), v.error)
        everything = str(llm.seen[-1])
        self.assertIn("Components without subassembly: K03", everything)
        self.assertIn("The change is valid.", everything)
        self.assertIn("The block needs a lid against dust.", str(llm.seen[0]))
        self.assertIn("- b2(p), line 4 to 5, K02", str(llm.seen[0]))
        self.assertFalse(v.has("model.py"))
        folder = p.folder / "openspec" / "changes" / "lid"
        self.assertEqual({d.name for d in folder.glob("*")}, {"change.yaml", "proposal.md", "design.md", "tasks.md", "delta.yaml", "questions.yaml", "specs"})
        self.assertIn("#### Scenario: With lid", next(folder.rglob("spec.md")).read_text(encoding="utf-8"))
        page = self.client.get(f"/version/{v.pk}/change")
        for x in ("How far may the lid stick out?", "Assumption: 2 mm", "Lid against dust: off by default", "Approve and build", "The change fits the specification in force."):
            self.assertContains(page, x)
        self.assertRedirects(self.client.post(f"/version/{v.pk}/release_version"), f"/version/{v.pk}/change")   # no way around the check

        # Answer
        llm = Playbook(steps=[("spots_change", {"file": "/change/delta.yaml", "spots": [{"old": "limit: 24", "new": "limit: 23"}]}), write("/change/questions.yaml", "questions: []"), "Adjusted."])
        with self.now(llm):
            self.client.post(f"/version/{v.pk}/change/answer", {"answer_0": "3 mm at most", "remark": "And quickly"})
        self.assertIn("How far may the lid stick out? 3 mm at most", str(llm.seen[0]))
        self.assertIn("- And quickly", str(llm.seen[0][-1].content))
        self.assertEqual(changes.questions(v), [])
        self.assertEqual(changes.delta(v).added.requirements[0].scenarios[0].then[0].limit, 23)

        # Approve and build
        code = Playbook(steps=[("tool_save", {"name": "lids", "code": TOOL.replace('    """Lid of 3 mm, length and width in mm, z = height of its underside."""\n', "")}), ("tool_save", {"name": "lids", "code": TOOL}),
                               ("spots_change", {"file": "model.py", "spots": [{"old": CODE, "new": WITH_LID}]}), ("tasks_done", {"numbers": ["1.1", "1.2", "9.9"]}), "Lid built.", "B2 good.", "Overall good."])
        ja = [{"id": "A4", "met": True, "reason": "sits"}]
        with self.now({"code": code, "visibility": reviewer(report((), ja)), "technical": reviewer(report())}):
            self.client.post(f"/version/{v.pk}/change/release")
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        everything = str(code.seen[-1]) + str(code.seen[0]) + str(code.seen[4])
        for x in ("lid needs a docstring", "9.9 does not exist", "This version implements the change “Lid”", "- [ ] 1.1 Lid"):
            self.assertIn(x, everything)
        self.assertEqual([t["done"] for t in changes.tasks(changes.text(v, "tasks.md"))], [True, True])
        a5 = next(c for c in v.data("measurement.json")["checks"] if c["id"] == "A5")
        self.assertEqual([(s["name"], s["ok"], s["checks"][0]["actual"]) for s in a5["scenarios"]], [("With lid", True, 24), ("Lid with the widest edge", True, 28)])
        self.assertEqual(v.data("measurement.json")["metrics"]["lid_mm"], 0)   # off by default

        # Before accepting: visible in the configurator, but not yet in force
        self.assertEqual(specs.valid(b), base)
        self.assertEqual(toolbox.listing(p.folder), [])
        page = self.client.get(f"/project/{p.pk}/")
        self.assertContains(page, "which has not been accepted yet")
        self.assertContains(page, '<option value="1" >Yes</option>')
        self.assertNotContains(self.client.get(f"/design/{b.pk}/configurator"), "Lid against dust")
        k = configurator.load(b, v.data("spec.json"))
        self.assertEqual(([g.name for g in k.groups], [x.name for x in k.presets]), (["Dimensions", "Lid"], ["With lid"]))
        self.assertContains(self.client.get(f"/version/{v.pk}/change"), "Lid with the widest edge")

        r = self.client.post(f"/version/{v.pk}/change/accept", follow=True)
        self.assertContains(r, "The change is accepted")
        self.assertContains(self.client.get(f"/design/{b.pk}/configurator"), "Lid against dust")
        self.assertEqual(specs.valid(b), v)
        self.assertFalse(folder.exists())
        self.assertEqual(changes.head(v)["state"], "accepted")
        self.assertEqual([t.name for t in toolbox.listing(p.folder)], ["lids"])
        self.assertIn("The lid covers the block", (specs.folder(b) / "spec.md").read_text(encoding="utf-8"))
        page = self.client.get(f"/project/{p.pk}/specifications?design={b.pk}")
        for x in ("Version 2", "The lid covers the block", "accepted, "):
            self.assertContains(page, x)
        for path in (f"/version/{v.pk}/change", f"/design/{b.pk}/?v=2", f"/project/{p.pk}/tools?tool=lids"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        names = set(zipfile.ZipFile(io.BytesIO(self.client.get(f"/project/{p.pk}/specifications.zip").content)).namelist())
        self.assertTrue({f"{p.short_code}/tools/lids.py", f"{p.short_code}/openspec/specs/{specs.folder(b).name}/spec.json"} <= names)
        self.assertFalse(any(n.endswith("model.py") for n in names))
        package = zipfile.ZipFile(io.BytesIO(b"".join(self.client.get(f"/version/{v.pk}/package").streaming_content)))
        self.assertIn("tools/lids.py", package.namelist())

        # The option as an ordinary dimension: no language model, tools move along, the specification in force stays
        with self.now(None):
            self.client.post(f"/version/{v.pk}/parameter", {"lid": "1"})
        w = b.versions.get(number=3)
        self.assertIn(w.status, ("done", "deviation"), w.error)
        self.assertEqual(w.data("measurement.json")["metrics"]["lid_mm"], 24)
        self.assertEqual(specs.valid(b), v)

        # And back: code from the specification alone
        with self.now(None), mock.patch.object(workflow, "run_pass"):
            self.client.post(f"/design/{b.pk}/rebuild")
        n = b.versions.get(number=4)
        self.assertTrue(n.has("spec.json") and n.has("tools/lids.py"))
        self.assertFalse(n.has("model.py") or n.has("previous/model.py"))

    def test_what_prevents_a_change(self):
        base = self.finished()
        good = delta(modified=group())

        def error(modify):
            d = copy.deepcopy(good)
            modify(d)
            v = self.specified(base, d)
            out = " ".join(changes.check(v)[0])
            with self.assertRaises(ValueError):
                changes.apply(v)
            changes.discard(v)
            return out
        self.assertIn("No scenario ever switches lid", error(lambda d: d["added"].update(requirements=[])))
        self.assertIn("Component K02 is added but already exists", error(lambda d: d["added"]["components"][0].update(id="K02")))
        self.assertIn("Requirement A9 is modified or removed but does not exist", error(lambda d: d.update(removed={"requirements": ["A9"]})))
        self.assertIn("outside 0 to 1", error(lambda d: d["added"]["requirements"][0]["scenarios"][0]["when"].update(lid=2)))
        self.assertIn("not found word for word", error(lambda d: d.update(removed={"assumptions": ["never said"]})))
        v = self.specified(base)
        with self.assertRaisesMessage(ValueError, "delta.yaml"):
            changes.store(v, "delta.yaml", "added: {roof: []}")
        self.assertContains(self.client.post(f"/version/{v.pk}/change/store", {"name": "delta.yaml", "text": "added: ["}), "not readable", status_code=400)
        with self.assertRaises(ValueError):
            changes.store(v, "../spec.json", "{}")

    def test_violated_scenario_and_discard(self):
        base = self.finished()
        v = self.built(base, delta(limit=30, modified=group()))
        self.assertEqual(v.status, "deviation", v.error)
        self.assertIn("lid_mm = 24.0 instead of >= 30", next(c for c in v.data("measurement.json")["checks"] if c["id"] == "A5")["verdict"])
        self.assertContains(self.client.get(f"/version/{v.pk}/change"), "Accept anyway")
        self.client.post(f"/version/{v.pk}/change/discard")
        v.refresh_from_db()
        self.assertEqual((v.status, base.design.built, specs.valid(base.design)), ("rejected", base, base))
        self.assertEqual(toolbox.listing(base.design.project.folder), [])
        self.assertEqual(configurator.lies(configurator.file(base.design).read_text(encoding="utf-8")).presets, [])
        self.assertContains(self.client.get(f"/project/{base.design.project_id}/specifications"), "discarded, ")

    def test_two_changes_at_the_same_time(self):
        """The second one is merged with the first as soon as it is approved, conflicts are named."""
        base = self.finished()
        other = self.specified(base, {"modified": {"requirements": [self.spec()["requirements"][0] | {"text": "Length exactly"}]}})
        clash = self.specified(base, {"removed": {"requirements": ["A5"]}})
        first = self.built(base)
        changes.accept(first)
        changes.apply(other)
        other.refresh_from_db()
        self.assertEqual(other.predecessor, first)
        self.assertEqual([a["text"] for a in other.data("spec.json")["requirements"]][::4], ["Length exactly", "The lid covers the block"])
        self.assertTrue(other.has("tools/lids.py"))
        self.assertIn("was changed by another change", " ".join(changes.check(clash)[0]))

    def test_without_the_ai(self):
        base = self.finished()
        b = base.design
        with mock.patch.object(agents, "key_present", lambda *_: False):
            self.assertContains(self.client.post(f"/design/{b.pk}/change/new", {"wish": "The block needs a lid."}), "You can write the change yourself", status_code=400)
            self.client.post(f"/design/{b.pk}/change/new", {"wish": "The block needs a lid.", "title": "Lid", "by_hand": "1"})
            v = b.versions.get(number=2)
            self.assertContains(self.client.get(f"/version/{v.pk}/change"), "delta.yaml is still empty")
            for name, text in (("tasks.md", TASKS), ("delta.yaml", yaml.safe_dump(delta(modified=group())))):
                self.client.post(f"/version/{v.pk}/change/store", {"name": name, "text": text})
            toolbox.save(b.project.folder, "lids", TOOL)
            toolbox.pass_along(v)
            self.assertContains(self.client.post(f"/version/{v.pk}/change/release"), "Or add your own model.py", status_code=400)
            bad = SimpleUploadedFile("model.py", b"import os")
            self.assertContains(self.client.post(f"/version/{v.pk}/change/release", {"model": bad}), "rejected", status_code=400)
            with self.now(None):
                self.client.post(f"/version/{v.pk}/change/release", {"model": SimpleUploadedFile("model.py", WITH_LID.encode())})
        v.refresh_from_db()
        self.assertIn(v.status, ("done", "deviation"), v.error)

    def test_rules_of_a_change(self):
        base = self.finished()
        v = self.built(base, delta(modified=group(), rules=[{"id": "RB-01", "name": "Wide lid", "when": [{"quantity": "lid", "op": "==", "value": 1}], "then": [{"quantity": "edge", "op": ">=", "value": 3}]}]))
        self.assertEqual(rulebook.load(base.design.project).rules, [])
        changes.accept(v)
        self.assertEqual([r.id for r in rulebook.load(base.design.project).rules], ["RB-01"])
        self.assertEqual({p["name"]: p["value"] for p in rulebook.new_dimensions(v, {"lid": "1"}).spec["parameter"]}["edge"], 3)


# The checks of the small design itself run in tests.VModel already
for _name in [n for n in dir(VModel) if n.startswith("test_")]:
    if _name not in Change.__dict__:
        setattr(Change, _name, None)


class ToolFolder(Basis):
    def test_pages(self):
        v = self.filled()
        p = v.design.project
        url = f"/project/{p.pk}/tools"
        self.assertContains(self.client.get(url), "Still empty")
        self.assertContains(self.client.get(url + "?new"), "New tool")
        for name, code, message in (("Lids", TOOL, "lowercase"), ("lids", "def f():\n    return 1\n", "docstring"), ("lids", TOOL + "import os\n", "not allowed"), ("lids", TOOL + "from tools.lids import lid\n", "itself")):
            r = self.client.post(url + "/store", {"name": name, "text": code, "new": "1"})
            self.assertContains(r, message, status_code=400)
        self.assertRedirects(self.client.post(url + "/store", {"name": "lids", "text": TOOL, "new": "1"}), url + "?tool=lids")
        self.assertContains(self.client.post(url + "/store", {"name": "lids", "text": TOOL, "new": "1"}), "already exists", status_code=400)
        page = self.client.get(url + "?tool=lids")
        self.assertContains(page, "lid(length, width, z)")
        self.assertContains(page, "No current model uses it")
        n = workflow.create_version(v.design, "next")
        self.assertTrue(n.has("tools/lids.py"))
        self.client.post(url + "/delete", {"name": "lids"})
        self.assertEqual((toolbox.listing(p.folder), n.has("tools/lids.py")), ([], True))
        self.assertEqual(self.client.get(url + "?tool=../x").status_code, 404)

    def test_own_state_of_the_project_wins(self):
        """If someone edits a tool while a version is being built, their state is not overwritten."""
        v = self.filled()
        p = v.design.project
        toolbox.save(p.folder, "lids", TOOL)
        toolbox.pass_along(v)
        toolbox.save(v.folder, "lids", TOOL.replace("3 mm", "4 mm"))
        (v.folder / "model.py").write_text("from tools.lids import lid\n", encoding="utf-8")
        toolbox.save(p.folder, "lids", TOOL.replace("3 mm", "5 mm"))
        self.assertIn("in the meantime", toolbox.promote(v)[0])
        self.assertIn("5 mm", toolbox.find(p, "lids").code)
        toolbox.pass_along(v)
        toolbox.save(v.folder, "lids", TOOL.replace("3 mm", "4 mm"))
        self.assertIn("updated", toolbox.promote(v)[0])
        self.assertIn("4 mm", toolbox.find(p, "lids").code)


class SpecificationFolder(Basis):
    def test_format_of_openspec(self):
        v = self.filled()
        text = specs.spec_md(v.data("spec.json"))
        head, rest = text.split("## Requirements\n", 1)
        self.assertIn("## Purpose", head)
        blocks = rest.split("\n## ")[0].split("### Requirement: ")[1:]
        self.assertEqual(len(blocks), len(v.data("spec.json")["requirements"]))
        for b in blocks:
            self.assertRegex(b, r"SHALL")
            self.assertIn("#### Scenario: ", b)
            self.assertIn("- **WHEN** ", b)

    def test_delete_design_cleans_up(self):
        v = self.filled()
        workflow._status(v, "done")
        specs.ensure(v.design)
        p, d = v.design.project, specs.folder(v.design)
        self.assertTrue((d / "spec.json").exists())
        versions.discard(Design.objects.get(pk=v.design_id))
        self.assertFalse(d.exists())
        self.assertNotIn("](specs/", (specs.basis(p) / "README.md").read_text(encoding="utf-8"))

    def test_names_of_scenario_text(self):
        self.assertEqual(specification.scenario_text({"name": "With lid", "when": {"lid": 1}, "then": [{"metric": "a", "op": ">=", "limit": 2}]}), "With lid (lid = 1): a >= 2")
