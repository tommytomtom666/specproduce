"""One specification in force: whatever builds on it only counts once it is accepted, and everything reads from it. Without API calls."""
import json
from unittest import mock

import yaml
from django.core.files.uploadedfile import SimpleUploadedFile

from .ai import prompts, tools
from .design import changes, knowledge, rebuild, specs
from .engine import execution, toolbox
from .pipeline import workflow
from .production import production
from .spec import configurator, rulebook
from . import tests_changes
from .models import Version
from .tests import Playbook, report, reviewer
from .tests_changes import CODE, PROPOSAL, TASKS, WITH_LID

NOTE = [{"part": "K02", "instance": 1, "point": [0, 0, 15], "normal": [0, 0, 1], "text": "Make the block nicer"}]
JA = [{"id": "A4", "met": True, "reason": "sits"}]


class Flow(tests_changes.Change):
    def in_force(self, b):
        return json.loads((specs.folder(b) / "spec.json").read_text(encoding="utf-8"))

    def note(self, basis, code=None):
        llm = {"code": Playbook(steps=[*(code or []), "Note 1: done."]), "visibility": reviewer(report((), JA))}
        with self.now(llm):
            r = self.client.post(f"/design/{basis.design_id}/change", {"basis": basis.number, "memos": json.dumps(NOTE)})
        return r, basis.design.versions.last()

    def length(self, base):
        """A second change that has nothing to do with the lid."""
        v = changes.create(base.design, "The requirement for the length needs a better text.", "Length")
        changes.by_hand(v)
        for name, content in (("proposal.md", PROPOSAL), ("tasks.md", TASKS), ("delta.yaml", yaml.safe_dump({"modified": {"requirements": [self.spec()["requirements"][0] | {"text": "Length exactly"}]}}))):
            changes.store(v, name, content)
        changes.apply(v)
        (v.folder / "model.py").write_text(CODE, encoding="utf-8")
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        return v

    def test_notes_start_from_the_version_in_force(self):
        base = self.finished()
        b = base.design
        with self.now(None):
            self.client.post(f"/version/{base.pk}/parameter", {"d": "8.5"})
        variant = b.versions.last()
        change = self.built(base)
        before = self.in_force(b)
        for v in (variant, change):
            page = self.client.get(f"/design/{b.pk}/?v={v.number}").content.decode()
            self.assertNotIn('id="noteform"', page)
            self.assertNotIn('name="change_text"', page)
            self.assertIn("whose specification is in force", page)
            r, _ = self.note(v)
            self.assertContains(r, "This only works on version 1", status_code=400)
            self.assertContains(self.client.post(f"/design/{b.pk}/change", {"basis": v.number, "change_text": "Wider please"}), "This only works on version 1", status_code=400)
        self.assertEqual((b.versions.count(), self.in_force(b)), (3, before))
        changes.accept(change)
        self.assertEqual(changes.accepted(b), change)   # the variant of the old state does not hide it
        self.assertContains(self.note(base)[0], "This only works on version 3", status_code=400)
        self.assertIn("A5", [a["id"] for a in self.in_force(b)["requirements"]])

    def test_notes_count_once_accepted(self):
        base = self.finished()
        b = base.design
        option = {"parameter": {"name": "lid", "value": 0, "min": 0, "max": 1, "integer": True, "unit": "", "description": "Lid"}, "memo": 1, "cause": "Wish"}
        test = {"requirement": {"id": "A7", "text": "Length with lid", "kind": "F", "source": "User", "test": {"method": "scenario", "description": "Length"},
                                "scenarios": [{"name": "Lid on", "when": {"lid": 1}, "then": [{"metric": "length_x_mm", "op": "==", "limit": 100}]}]}, "memo": 1, "cause": "Wish"}
        _, v = self.note(base, [("parameter_set_value", option), "Forgot the test.", ("option_test_add", test)])
        self.assertEqual(v.status, "done", v.error)
        self.assertEqual((specs.valid(b), changes.open_origin(v)), (base, v))
        self.assertNotIn("lid", [p["name"] for p in self.in_force(b)["parameter"]])
        self.assertIn("has not been accepted", str(production.obstacles(v)["blocked"]))
        page = self.client.get(f"/design/{b.pk}/?v=2")
        for x in ("Built, waiting to be accepted", "Lid: off by default", "Length with lid"):
            self.assertContains(page, x)
        self.assertContains(self.client.get(f"/project/{b.project_id}/"), "Accept or discard")
        self.assertContains(self.client.get(f"/project/{b.project_id}/specifications"), f"/design/{b.pk}/?v=2")
        self.assertEqual([x.number for _, x in knowledge.specifications(b.project)], [1])   # other designs read what is in force

        # Something else is accepted first: the note is repeated on the new state
        changes.accept(self.built(base))
        self.assertContains(self.client.get(f"/design/{b.pk}/?v=2"), "Build again on version 3")
        self.assertContains(self.client.post(f"/version/{v.pk}/proposal/accept"), "in the meantime", status_code=400)
        with self.now({"code": Playbook(steps=["Note 1: done."]), "visibility": reviewer(report((), JA))}):
            self.client.post(f"/version/{v.pk}/proposal/again")
        v.refresh_from_db()
        n = b.versions.last()
        self.assertEqual((v.status, n.number, n.status, n.predecessor.number), ("rejected", 4, "done", 3), n.error)
        self.client.post(f"/version/{n.pk}/proposal/accept")
        self.assertEqual(specs.valid(b), n)
        self.assertIn("A5", [a["id"] for a in self.in_force(b)["requirements"]])
        self.assertEqual(changes.open_origin(Version.objects.get(pk=n.pk)), None)
        self.assertIn("The block needs a lid against dust.", changes.for_reviewer(n))

    def test_note_with_untested_option_stops(self):
        base = self.finished()
        option = {"parameter": {"name": "lid", "value": 0, "min": 0, "max": 1, "integer": True, "unit": "", "description": "Lid"}, "memo": 1, "cause": "Wish"}
        _, v = self.note(base, [("parameter_set_value", option), "One.", "Two."])
        self.assertEqual(v.status, "error")
        self.assertIn("No scenario ever switches lid", v.error)
        self.client.post(f"/version/{v.pk}/proposal/discard")
        v.refresh_from_db()
        self.assertEqual((v.status, v.to_accept, specs.valid(base.design)), ("rejected", False, base))

    def test_built_change_can_be_built_again(self):
        base = self.finished()
        b = base.design
        first, second = self.length(base), self.built(base)
        changes.accept(first)
        page = self.client.get(f"/version/{second.pk}/change")
        self.assertContains(page, "Review and build again")
        self.assertNotContains(page, "/change/accept")
        self.client.post(f"/version/{second.pk}/change/reopen")
        second.refresh_from_db()
        self.assertEqual((second.status, second.has("model.py"), second.has("measurement.json")), ("release", False, False))
        self.assertEqual([x.name for x in configurator.load(b, first.data("spec.json")).presets], [])
        self.assertContains(self.client.get(f"/version/{second.pk}/change"), "The change fits the specification in force.")
        with self.now(None):
            self.client.post(f"/version/{second.pk}/change/release", {"model": SimpleUploadedFile("model.py", WITH_LID.encode())})
        second.refresh_from_db()
        self.assertIn(second.status, ("done", "deviation"), second.error)
        self.assertIn("/built_before.py", changes.for_code(second))
        self.client.post(f"/version/{second.pk}/change/accept")
        self.assertEqual(specs.valid(b), second)
        texts = [a["text"] for a in self.in_force(b)["requirements"]]
        self.assertTrue({"Length exactly", "The lid covers the block"} <= set(texts), texts)

    def test_agent_that_revises_learns_of_the_other_change(self):
        base = self.finished()
        other, mine = self.length(base), self.specified(base, {"modified": {"requirements": [self.spec()["requirements"][0] | {"kind": "M"}]}})
        changes.accept(other)
        self.assertIn("was changed by another change", " ".join(changes.check(mine)[0]))
        moved = changes.rebase(mine)
        self.assertIn("Requirement A1 was changed by another change", moved)
        self.assertIn("Length exactly", changes.order(mine, moved))
        self.assertEqual((mine.predecessor, changes.rebase(mine)), (other, ""))

    def test_reviewers_see_the_option_and_the_change(self):
        base = self.finished()
        v = self.specified(base)
        changes.answer(v, [{"question": "How far?", "answer": "3 mm at most"}], "")
        changes.apply(v)
        bolt = {"component": {"id": "K04", "name": "Bolt", "material": "x", "density_kg_m3": 1000, "kind": "Made part", "process": ["milling"], "optional": True, "qty": 0}, "subassembly": "B2", "cause": "holds the lid"}
        toolbox.save(v.folder, "lids", tests_changes.TOOL)
        code = Playbook(steps=[("component_add_missing", bolt), ("spots_change", {"file": "model.py", "spots": [{"old": CODE, "new": WITH_LID.replace("| b2(p) |", '| b2(p) | {"K04": []} |')}]}), "Lid built.", "B2 good.",
                               ("model_inspect", {"camera_views": [{"configuration": "With lid"}, {"configuration": "nope"}]}), "Overall good."])
        visibility, technical = reviewer(report((), JA)), reviewer(report())
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": visibility, "technical": technical})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        order = visibility.seen[0][-1].content
        self.assertEqual([c["type"] for c in order], ["text", "image", "text", "text", "image", "text", "image"])
        for text in (order[0]["text"], str(technical.seen[0][-1].content)):
            for x in ("The change under review", "Dust.", "How far? 3 mm at most", "The lid covers the block"):
                self.assertIn(x, text)
            self.assertNotIn("apply:", text)
        self.assertIn("With lid (lid = 1)", str(technical.seen[0][-1].content))
        self.assertIn("Configuration “With lid”", order[3]["text"])
        self.assertFalse(v.has("configurations"))
        # What the code agent added is part of the change that the user accepts
        self.assertIn("K04", [k.id for k in changes.delta(v).added.components])
        self.assertEqual(changes.merge(base.data("spec.json"), changes.delta(v)), v.data("spec.json"))
        self.assertContains(self.client.get(f"/version/{v.pk}/change"), "K04 Bolt added while designing: holds the lid")

    def test_configuration_shows_the_optional_part(self):
        v = self.built(self.finished())
        execution.build_version(v.folder)
        known = tools.configurations(v)
        self.assertEqual([n for n, _, _ in known], ["With lid", "Lid with the widest edge"])
        self.assertIn("K03", {t["k"] for t in tools.image.load(known[0][2])})
        self.assertNotIn("K03", {t["k"] for t in tools.image.load(v.folder)})
        with self.assertRaisesMessage(ValueError, "There are: With lid"):
            tools.stock_sheet(v, [tools.Look(configuration="nope")])

    def test_analysis_has_to_test_options(self):
        v, s = self.ready(), self.spec()
        self.assertEqual(workflow._analysis_error(v), "")
        s["parameter"].append({"name": "lid", "value": 0, "min": 0, "max": 1, "integer": True, "unit": "", "description": "Lid"})
        (v.folder / "spec.json").write_text(json.dumps(s), encoding="utf-8")
        self.assertIn("No scenario ever switches lid", workflow._analysis_error(v))
        (v.folder / "previous").mkdir()
        (v.folder / "previous" / "spec.json").write_text(json.dumps(s), encoding="utf-8")   # an older design may lack it
        self.assertEqual(workflow._analysis_error(v), "")

    def test_rulebook_of_today_and_rewritten_code(self):
        base = self.finished()
        b = base.design
        rule = lambda limit: rulebook.save(b.project, rulebook.Rulebook.model_validate({"rules": [{"id": "RB-01", "name": "Hole", "then": [{"quantity": "d", "op": ">=", "value": limit}]}]}))  # noqa: E731
        rule(7.5)
        self.client.get(f"/project/{b.project_id}/specifications.zip")
        self.assertIn("RB-01", (specs.folder(b) / "rules.json").read_text(encoding="utf-8"))
        n = specs.rebuild(b)
        self.assertEqual(([r["id"] for r in rulebook.state(n)["rules"]], n.predecessor, n.to_accept, n.has("model.py")), (["RB-01"], base, True, False))
        self.assertIn("Code written again", prompts.order_reviewer("technical", n, [], ""))
        rule(8.5)
        with mock.patch.object(workflow, "launch") as launch:
            self.assertContains(self.client.post(f"/design/{b.pk}/rebuild"), "does not comply with the rulebook of today", status_code=400)
        launch.assert_not_called()

    def test_uploaded_code_has_to_be_accepted(self):
        base = self.finished()
        b, s = base.design, base.data("spec.json")
        s["requirements"][0]["text"], s["designation"] = "Length exactly", "New name"
        v = rebuild.put_code(base, {"spec.json": json.dumps(s), "model.py": CODE})
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        self.assertEqual((specs.valid(b), changes.open_origin(v)), (base, v))
        with self.assertRaisesMessage(ValueError, "This only works on version 1"):
            rebuild.put_code(v, {"spec.json": json.dumps(s), "model.py": CODE})
        self.assertContains(self.client.get(f"/design/{b.pk}/?v=2"), "Length exactly")
        self.client.post(f"/version/{v.pk}/proposal/accept")
        b.refresh_from_db()
        self.assertEqual((specs.valid(b), b.title), (v, "New name"))
        self.assertIn("Length exactly", (specs.folder(b) / "spec.md").read_text(encoding="utf-8"))


for _name in [n for n in dir(tests_changes.Change) if n.startswith("test_")]:   # they run in their own modules already
    if _name not in Flow.__dict__:
        setattr(Flow, _name, None)
