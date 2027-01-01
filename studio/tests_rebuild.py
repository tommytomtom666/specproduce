"""Take over a finished model: upload, measure, rebuild, compare with the original. Without real API calls."""
import json
import shutil
from unittest import mock

import ezdxf
from django.core.files.uploadedfile import SimpleUploadedFile

from .design import rebuild
from .engine import execution
from .pipeline import workflow
from .spec import configurator
from .models import Project
from .tests import ANALYSIS, EX, CODE, SPEC, Basis, Playbook, report, reviewer, write

_files = {}


class Rebuild(Basis):
    def setUp(self):
        super().setUp()
        if not _files:   # the “finished part” is the mounting bracket, exported once per test run
            o = self.tmp / "preset"
            o.mkdir()
            for n in ("spec.json", "model.py"):
                shutil.copy2(EX / n, o / n)
            m = execution.build_version(o, export=True)
            self.assertTrue(m["ok"] and not m["export_error"], m)
            _files.update(step=(o / "model.step").read_bytes(), dxf=(o / "drawing.dxf").read_bytes())
        self.p = Project.create_new("Rebuild")
        start_run = mock.patch.object(workflow, "launch", side_effect=lambda v, ab=1: workflow.run_pass(v, ab))
        self.launch = start_run.start()
        self.addCleanup(start_run.stop)

    def high(self, step=None, dxf=None, **fields):
        d = {"step": SimpleUploadedFile("Bracket Rev B.stp", step or _files["step"]), "dxf": [SimpleUploadedFile("Sheet_1.dxf", dxf or _files["dxf"])], "wish": "Width and height"}
        return self.client.post(f"/project/{self.p.pk}/take_over", d | fields)

    def new(self):
        self.assertEqual(self.high().status_code, 302)
        return self.p.designs.get().newest

    def with_code(self, code=CODE):
        v = self.new()
        r = self.client.post(f"/version/{v.pk}/original/code", {"model": SimpleUploadedFile("model.py", code.encode()), "spec": SimpleUploadedFile("spec.json", SPEC.encode())})
        self.assertEqual(r.status_code, 302, r.content.decode()[:500])
        v.refresh_from_db()
        return v

    def test_upload_missed_and_waiting(self):
        v = self.new()
        self.assertTrue(rebuild.waiting(v))
        self.launch.assert_not_called()   # no costs arise before the approval
        b = rebuild.findings(v)
        self.assertEqual((b["solid"], b["parts"][0]["qty"], b["envelope"]), (1, 1, [80.0, 40.0, 60.0]) if b["envelope"][1] == 40 else (1, 1, [80.0, 60.0, 40.0]))
        self.assertEqual(sum(z["inner"] and z["angle"] >= 350 for z in b["parts"][0]["cylinder"]), 4)
        self.assertEqual(b["without_hits"], [])
        self.assertIn(80, [m["value"] for m in b["dxf"][0]["mass"]])
        self.assertRedirects(self.client.get(f"/design/{v.design_id}/"), f"/version/{v.pk}/original")
        self.assertContains(self.client.get(f"/version/{v.pk}/original"), "Have the agent rebuild it")
        self.assertEqual(self.client.get(f"/version/{v.pk}/original/scene.json").status_code, 200)
        self.assertEqual(self.client.get(f"/version/{v.pk}/original/{b['dxf'][0]['file']}").status_code, 200)
        self.assertEqual(self.client.get(f"/version/{v.pk}/original/values.json").status_code, 404)

    def test_wrong_ones_files(self):
        self.assertContains(self.high(step=b"not a step"), "not a STEP file", status_code=400)
        self.assertContains(self.high(step=b"ISO-10303-21;\nbroken"), "not readable", status_code=400)
        self.assertContains(self.high(dxf=b"not a dxf"), "not a DXF file", status_code=400)
        self.assertFalse(self.p.designs.exists())

    def test_drawing_fits_not_to_the_model(self):
        doc = ezdxf.new(units=4)
        doc.modelspace().add_linear_dim(base=(0, 10), p1=(0, 0), p2=(80, 0)).render()
        doc.modelspace().add_linear_dim(base=(0, 20), p1=(0, 0), p2=(137.4, 0)).render()
        dest = self.tmp / "wrong.dxf"
        doc.saveas(dest)
        self.high(dxf=dest.read_bytes())
        v = self.p.designs.get().newest
        self.assertEqual([x["value"] for x in rebuild.findings(v)["without_hits"]], [137.4])
        self.assertContains(self.client.get(f"/version/{v.pk}/original"), "Drawing and model do not match")

    def test_agent_builds_to_end_es_fits(self):
        v = self.new()
        analysis = Playbook(steps=[write("/analysis.md", ANALYSIS), write("/spec.json", SPEC), "Done."])
        wrong = CODE.replace('x = p["thickness"], p["bore_d"], p["edge_distance"], p["hole_spacing"] / 2', 'x = p["thickness"], p["bore_d"], p["edge_distance"] + 1, p["hole_spacing"] / 2')
        self.assertNotEqual(wrong, CODE)
        code = Playbook(steps=[write("/model.py", wrong), ("quick_build", {"images": False}), write("/model.py", CODE), "Done."])
        workflow.run_pass(v, llm=analysis)
        self.assertIn("/original/findings.md", str(analysis.seen[0]))
        v.refresh_from_db()
        self.assertEqual(v.status, "error")   # the analysis script cannot write code, only stage 1 counts here
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": reviewer(report()), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        self.assertIn("O-1 [F] violated", str(code.seen[-1]))
        self.assertTrue(all(z["status"] == "met" for z in rebuild.item_rows(v)))

    def test_configurator_variants_and_way_back(self):
        v = self.with_code()
        self.assertEqual(v.status, "done", v.error)
        k = configurator.load(v.design, v.data("spec.json"))
        self.assertEqual(k.presets[0].name, "Original")
        self.client.post(f"/version/{v.pk}/parameter", {"width": "100"})
        n = v.design.newest
        self.assertEqual((n.number, n.status), (2, "deviation"), n.error)   # one requirement of the example demands 80 mm
        self.assertEqual(n.data("measurement.json")["metrics"]["length_x_mm"], 100)
        self.assertTrue(all(z["status"] == "met" for z in rebuild.item_rows(n)))   # the code still matches the original
        self.assertEqual(json.loads((rebuild.folder(n) / "values.json").read_text())["width"], 80)

    def test_deviation_becomes_reported_and_can_permitted_become(self):
        v = self.with_code(CODE.replace('fillet(corners, p["corner_radius"])', 'fillet(corners, p["corner_radius"] + 1)'))
        self.assertEqual(v.status, "deviation")
        z = next(z for z in rebuild.item_rows(v) if "metric" in z)
        self.assertEqual(z["status"], "violated")
        self.assertGreater(z["actual"], 0.1)
        self.assertContains(self.client.post(f"/version/{v.pk}/original/exception", {"part": "", "mm": "1", "cause": ""}), "give a short reason", status_code=400)
        self.client.post(f"/version/{v.pk}/original/exception", {"part": "", "mm": "1", "cause": "Radius does not matter"})
        n = v.design.newest
        self.assertEqual(n.status, "done", n.error)
        self.assertContains(self.client.get(f"/version/{n.pk}/original"), "Radius does not matter")
        self.client.post(f"/version/{n.pk}/original/exception", {"part": "*", "cause": "Becomes a new part"})
        self.assertEqual(rebuild.item_rows(v.design.newest), [])

    def test_new_ones_revision_with_additional_parameter(self):
        """An addition gets a new parameter, the original is still matched."""
        v = self.with_code()
        spec = json.loads(SPEC)
        spec["parameter"].append({"name": "centre_hole", "value": 0, "min": 0, "max": 1, "unit": "pcs", "description": "Hole in the middle", "integer": True})
        code = CODE.replace("        part -= w\n    return part", "        part -= w\n    if p[\"centre_hole\"]:\n        part -= Pos(0, p[\"depth\"] / 2, 0) * Cylinder(4, 50)\n    return part")
        self.assertNotEqual(code, CODE)
        send = lambda: self.client.post(f"/version/{v.pk}/original/code", {"model": SimpleUploadedFile("m.py", code.encode()), "spec": SimpleUploadedFile("s.json", json.dumps(spec).encode()), "was": "Centre hole"})  # noqa: E731
        self.assertContains(send(), "No scenario ever switches centre_hole", status_code=400)
        spec["requirements"].append({"id": "A-99", "text": "Hole in the middle", "kind": "F", "source": "User", "test": {"method": "scenario", "description": "Volume with the hole"},
                                     "scenarios": [{"name": "With hole", "when": {"centre_hole": 1}, "then": [{"metric": "volume_mm3", "op": ">=", "limit": 1}]}]})
        send()
        n = v.design.newest
        self.assertEqual((n.number, n.instruction, n.status), (2, "Centre hole", "done"), n.error)
        self.client.post(f"/version/{n.pk}/parameter", {"centre_hole": "1"})
        m = v.design.newest
        self.assertLess(m.data("measurement.json")["metrics"]["volume_mm3"], n.data("measurement.json")["metrics"]["volume_mm3"])
        self.assertTrue(all(z["status"] == "met" for z in rebuild.item_rows(m)))
        self.assertEqual(json.loads((rebuild.folder(m) / "values.json").read_text())["centre_hole"], 0)
