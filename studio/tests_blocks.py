"""Building blocks: reading them, writing them by click, and the way from the draft to the switch in the configurator. Without API calls."""
import json
from unittest import mock

from django.test import SimpleTestCase

from . import tests, tests_changes
from .ai import agents, costs
from .design import building
from .engine import execution
from .pipeline import block_writer, workflow
from .spec import configurator, specification
from .cad import blocks
from .cad.blocks import BlockError

PLATE = '''from blocks import block, count, mm


@block("Side plate")
def side_plate(a, width=mm("Width of the plate", 24, 20, 30)):
    # sits at the front
    at = a.place("K01", side="-y")
    a.plate("Side plate", at, width=width, height=8, thickness=3, material="Steel", density=7850)
    a.drill(at, d=4, count=2, spacing=width - 12, through=6)
'''
FACE = {"part": "K01", "instance": 1, "p": [-20, -20, 0], "n": [0, -1, 0], "min": [-50, -20, -5], "max": [50, 20, 5]}


class Reading(SimpleTestCase):
    def error(self, old, new, name="side_plate"):
        self.assertIn(old, PLATE)
        with self.assertRaises(BlockError) as e:
            blocks.read(name, PLATE.replace(old, new))
        return str(e.exception), e.exception.line

    def test_what_a_file_declares(self):
        b = blocks.read("side_plate", PLATE)
        self.assertEqual((b.label, b.default, b.parameters), ("Side plate", False, ["side_plate", "side_plate_width"]))
        self.assertEqual((b.fields["width"].value, b.fields["width"].min, b.fields["width"].max), (24, 20, 30))
        self.assertEqual([(p["name"], p["line"]) for p in b.parts], [("Side plate", 8)])
        self.assertEqual([(r.kind, r.line) for r in b.rows], [("place", 7), ("plate", 8), ("drill", 9)])

    def test_errors_name_the_line(self):
        self.assertEqual(self.error("24, 20, 30", "24, 25, 30")[1], 5)
        self.assertEqual(self.error("mm(\"Width of the plate\", 24, 20, 30)", "24")[1], 5)
        self.assertEqual(self.error("def side_plate(", "def other(")[1], 5)
        self.assertEqual(self.error(", density=7850", ""), ("a.plate needs density", 8))
        self.assertEqual(self.error("    a.plate(", "    if width > 1:\n        a.plate(")[1], 9)
        self.assertEqual(self.error("at = a.place(", "at = = a.place(")[1], 7)

    def test_reading_never_runs_the_code(self):
        blocks.read("side_plate", PLATE + "\nraise SystemExit\n")

    def test_the_card_changes_only_its_place_in_the_code(self):
        new = building.set_argument("side_plate", PLATE, 8, "thickness", "5,5")
        self.assertEqual(new, PLATE.replace("thickness=3", "thickness=5.5"))
        self.assertEqual(building.set_argument("side_plate", PLATE, 8, "width", "26"), PLATE.replace("24, 20, 30", "26, 20, 30"))   # a field changes where it is declared
        with self.assertRaisesRegex(BlockError, "calculated"):
            building.set_argument("side_plate", PLATE, 9, "spacing", "10")
        with self.assertRaisesRegex(BlockError, "between"):
            building.set_argument("side_plate", PLATE, 8, "width", "99")

    def test_a_number_becomes_a_field(self):
        new = building.make_adjustable("side_plate", PLATE, 9, "d", "Hole", "3", "5")
        b = blocks.read("side_plate", new)
        self.assertEqual((b.fields["diameter"].label, b.fields["diameter"].value, b.fields["diameter"].max), ("Hole", 4, 5))
        self.assertIn("d=diameter", new)
        self.assertIn("# sits at the front", new)
        with self.assertRaisesRegex(BlockError, "between"):
            building.make_adjustable("side_plate", PLATE, 9, "d", "Hole", "5", "6")

    def test_rows_are_removed_in_order(self):
        with self.assertRaisesRegex(BlockError, "line 8"):
            building.remove_row("side_plate", PLATE, 7)
        self.assertNotIn("a.drill", building.remove_row("side_plate", PLATE, 9))

    def test_a_click_becomes_distances_to_the_nearer_edges(self):
        s = building.spot(FACE)
        self.assertEqual((s["side"], s["depth_from"], s["distances"]), ("-y", 0, {"from_left": 30, "from_bottom": 5}))
        self.assertIsNone(building.spot(FACE | {"n": [0, -0.7, 0.7]}))

    def test_a_click_finds_the_line(self):
        marks = {"cuts": [{"part": "K01", "instance": 1, "axis": 1, "centre": [0, 0, 0], "d": 8, "block": "x", "line": 9}], "parts": {"K03": {"block": "x", "line": 8}}}
        self.assertEqual(building.origin(marks, FACE | {"p": [4, -10, 0], "n": [-1, 0, 0]})["line"], 9)
        self.assertIsNone(building.origin(marks, FACE | {"p": [4, -20, 0]}))
        self.assertEqual(building.origin(marks, FACE | {"part": "K03"})["line"], 8)

    def test_the_specification_follows_from_the_code(self):
        base = tests.VModel.spec(None)
        for a in base["requirements"]:   # derive works on a specification that has been checked
            a.setdefault("source", "x")
        once = building.derive(base, {"side_plate": PLATE})
        self.assertEqual(building.derive(once, {"side_plate": PLATE}), once)
        self.assertEqual([k["id"] for k in once["components"]], ["K01", "K02", "K03"])
        self.assertEqual(blocks.names(once), ["side_plate"])
        self.assertEqual(blocks.owner(once, "side_plate_width"), "side_plate")
        self.assertEqual(specification.load(json.dumps(once)).v_model()[0], [])
        again = building.derive(once, {})
        self.assertEqual((again["components"], again["parameter"], again["requirements"]), (base["components"], base["parameter"], base["requirements"]))
        with self.assertRaisesRegex(BlockError, "blocks/other.py, line 8.*already is a part"):
            building.derive(base, {"side_plate": PLATE, "other": PLATE.replace("def side_plate", "def other")})


class Way(tests.Basis):
    """From the click to the configurator."""
    spec, ready, finished = tests.VModel.spec, tests.VModel.ready, tests_changes.Change.finished

    def act(self, b, what, **more):
        r = self.client.post(f"/design/{b.pk}/blocks/act", {"what": what, **more})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def built(self, b):
        with mock.patch.object(workflow, "launch", lambda v, ab=1: workflow.run_pass(v, ab)):
            r = self.client.post(f"/design/{b.pk}/blocks/build")
        self.assertEqual(r.status_code, 200, r.content)
        n = b.versions.order_by("-number").first()
        self.assertIn(n.status, ("done", "deviation"), n.error)
        return n

    def test_click_code_build_accept_publish(self):
        v = self.finished()
        b = v.design
        with mock.patch("studio.engine.preview.launch", return_value="abc") as trial:
            a = self.act(b, "click", spot=json.dumps(FACE))
            self.assertIn("addform", a["card"])
            a = self.act(b, "add", spot=json.dumps(FACE), kind="plate", label="Side plate", part_name="", width="24", height="8", thickness="3", material="Steel", density="7850", count="0")
            self.assertEqual((a["block"], a["key"]), ("side_plate", "abc"))
            self.assertIn('a.plate("Side plate", at, width=24', a["code"])
            values = {p["name"]: p["value"] for p in trial.call_args.args[1]["parameter"]}
            self.assertEqual(values["side_plate"], 1)
            a = self.act(b, "try", block="side_plate", text="def side_plate(:")
            self.assertEqual(a["line"], 1)
            self.assertNotIn("key", a)
            self.assertEqual(self.act(b, "try", block="side_plate", text=PLATE, on="side_plate", size="max").get("error"), None)
            values = {p["name"]: p["value"] for p in trial.call_args.args[1]["parameter"]}
            self.assertEqual((values["side_plate"], values["side_plate_width"]), (1, 30))
        self.assertNotIn("side_plate", v.text("spec.json"))   # a draft changes nothing

        n = self.built(b)
        self.assertTrue(n.to_accept)
        own = next(c for c in n.data("measurement.json")["checks"] if c["id"] == "BB-side_plate")
        self.assertEqual([(s["name"], s["ok"]) for s in own["scenarios"]], [("Side plate: as set", True), ("Side plate: smallest dimensions", True), ("Side plate: largest dimensions", True)])
        self.assertNotIn("K03", [k["id"] for k in n.data("measurement.json")["bom"]])   # off by default
        self.client.post(f"/version/{n.pk}/proposal/accept")
        n.refresh_from_db()
        self.assertFalse(n.to_accept)
        self.assertFalse(building.changed(b, n))
        k = configurator.load(b, n.data("spec.json"))
        self.assertIn("Side plate", str(k))
        self.assertEqual([r["hide"] for r in blocks.hiding(n.data("spec.json"))], [["side_plate_width"]])
        self.client.post(f"/version/{n.pk}/publish", {"note": "With plate"})
        self.assertContains(self.client.get(f"/configurator/{b.publications.first().key}/"), "Width of the plate")

    def test_an_option_of_the_base_model_needs_model_py(self):
        v = self.finished()
        b = v.design
        self.act(b, "option", part="K02", label="Block")
        a = self.act(b, "open", next="model.py")
        self.assertIn("K02", a["card"])
        building.save(b, v, "model.py", v.text("model.py").replace("return b1(p) | b2(p)", 'return b1(p) | (b2(p) if p.get("block", 1) else {"K02": []})').replace("k = [", "k = [0.0] + [").replace("parts[\"K02\"][0].edges()", '(parts["K02"][0].edges() if "K02" in parts else [])'))
        n = self.built(b)
        own = next(c for c in n.data("measurement.json")["checks"] if c["id"] == "BB-block")
        self.assertTrue(all(s["ok"] for s in own["scenarios"]), own)
        building.save(b, v, "model.py", v.text("model.py"))   # without the change the app refuses
        with mock.patch.object(workflow, "launch", lambda v, ab=1: workflow.run_pass(v, ab)):
            self.client.post(f"/design/{b.pk}/blocks/build")
        n = b.versions.order_by("-number").first()
        self.assertIn("model.py still builds K02", n.error + n.text("measurement.json"))

    def test_blocks_go_on_top_of_a_new_base_model(self):
        v = self.ready()
        spec = building.derive(json.loads(v.text("spec.json")) | {"requirements": [a | {"source": "x"} for a in self.spec()["requirements"]]}, {"side_plate": PLATE})
        (v.folder / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        building.write(v.folder, {"side_plate": PLATE})
        n = workflow.create_version(v.design, "new")
        (n.folder / "spec.json").write_text(json.dumps(self.spec() | {"requirements": building.without(spec)["requirements"]}), encoding="utf-8")
        self.assertEqual(building.renew(n, v), "")
        self.assertEqual(blocks.names(n.data("spec.json")), ["side_plate"])
        self.assertEqual(n.text("blocks/side_plate.py"), PLATE)
        clash = building.without(n.data("spec.json"))
        clash["components"][1]["name"] = "Side plate"
        (n.folder / "spec.json").write_text(json.dumps(clash), encoding="utf-8")
        self.assertIn("already is a part called Side plate", building.renew(n, v))
        self.assertFalse((n.folder / "blocks").exists())


class Writer(tests.Basis):
    """The language model writes blocks, with scripted answers. Every model is really built."""
    spec, finished = tests.VModel.spec, tests_changes.Change.finished
    ready, act = tests.VModel.ready, Way.act

    def run_ai(self, b, steps, **more):
        """One run through the page, with the thread awaited."""
        llm = tests.Playbook(steps=steps)
        with mock.patch.object(agents, "language_model", return_value=llm), mock.patch.object(block_writer, "_launch", block_writer._in_thread), mock.patch.object(block_writer, "close_old_connections"):
            a = self.act(b, "ai", **more)
        return a, llm, block_writer.state(b)

    def test_circuit_and_software_are_not_reported(self):
        """The folder of the trial builds holds neither of them, so their rows say nothing about the block."""
        b, real = self.finished().design, execution.quick_build

        def built(folder):
            m = real(folder)
            m["checks"] += [{"id": i, "text": i, "kind": "F", "method": x, "status": "missing"} for i, x in (("SW", "software"), ("ERC", "circuit"), ("A-99", "measurement"))]
            return m
        with mock.patch.object(execution, "quick_build", built):
            _, llm, s = self.run_ai(b, [tests.write("/blocks/side_plate.py", PLATE), ("block_build", {}), ("model_inspect", {}), "A plate."], wish="A plate at the front")
        self.assertIn("image", str(llm.seen[2][-1].content))   # the trial build can be looked at
        self.assertEqual([x for x in s["hints"] if x[:2] in ("SW", "ER", "A-")], ["A-99 A-99"])

    def test_writes_builds_corrects_and_undoes(self):
        v = self.finished()
        b = v.design
        low = PLATE.replace("a.plate(", "a.add(").replace("at, width=width, height=8, thickness=3,", "Box(width, 6, 8), at,").replace("import block", "import block").replace("\n\n\n@", "\nfrom build123d import Box\n\n\n@", 1)   # half of it inside the wall
        a, llm, s = self.run_ai(b, [tests.write("/blocks/side_plate.py", low), ("block_build", {}), tests.write("/model.txt", "x"),
                                    ("edit_file", {"file_path": "/blocks/side_plate.py", "old_string": low, "new_string": PLATE}), ("block_build", {}), "A plate at the front, 3 mm thick."],
                                wish="A plate at the front, width adjustable", spot=json.dumps(FACE))
        said = [str(m[-1].content) for m in llm.seen]
        self.assertIn("side -y", said[0])
        self.assertIn("NOT FINISHED", said[2])
        self.assertIn("penetrate", said[2])
        self.assertIn("denied", said[3])
        self.assertIn("RESULT: passed", said[5])
        self.assertIn("largest dimensions: built", said[5])
        self.assertIn("image", said[5])
        self.assertEqual((s["status"], list(s["files"]), s["text"]), ("ready", ["side_plate"], "A plate at the front, 3 mm thick."), s)
        self.assertIn("data-ready", a["ai"])
        self.assertEqual(building.working(b, v), {})   # the page takes it over
        self.assertFalse((b.folder / "block_ai").exists())
        self.assertEqual([(r.title, r.agent, r.calls) for r in costs.overview(v)["rows"]], [("Building blocks", "Building blocks", 5)])
        with mock.patch("studio.engine.preview.launch", return_value="abc"):
            a = self.act(b, "adopt", block="model.py", text=v.text("model.py"))
            self.assertEqual((a["block"], a["key"], a["code"]), ("side_plate", "abc", PLATE))
            self.assertIn("A plate at the front", a["ai"])
            # Changing it: only this file, and the changed lines are shown
            thick = PLATE.replace("thickness=3", "thickness=4")
            _, llm, s = self.run_ai(b, [tests.write("/blocks/other.py", PLATE), ("edit_file", {"file_path": "/blocks/side_plate.py", "old_string": "thickness=3", "new_string": "thickness=4"}), "Thicker."],
                                    wish="1 mm thicker", target="side_plate")
            self.assertIn("denied", str(llm.seen[1][-1].content))
            self.assertEqual(s["files"], {"side_plate": thick}, s)
            a = self.act(b, "adopt", block="side_plate", text=PLATE + "# mine\n")
            self.assertIn("Changed lines in blocks/side_plate.py", a["ai"])
            self.assertEqual(self.act(b, "undo", block="side_plate", text=a["code"])["code"], PLATE + "# mine\n")

    def test_repairs_or_says_that_it_failed(self):
        v = self.finished()
        b = v.design
        broken = PLATE.replace("a.drill(", "a.drll(")
        building.save(b, v, "side_plate", broken)
        _, llm, s = self.run_ai(b, ["Done.", ("edit_file", {"file_path": "/blocks/side_plate.py", "old_string": "a.drll(", "new_string": "a.drill("}), "Repaired."],
                                target="side_plate", error="blocks/side_plate.py, line 9: no attribute drll")
        self.assertIn("line 9", str(llm.seen[0][-1].content))
        self.assertEqual((s["status"], s["text"]), ("answer", "Done."))
        _, _, s = self.run_ai(b, [("edit_file", {"file_path": "/blocks/side_plate.py", "old_string": "a.drll(", "new_string": "a.dril("}), *["Done."] * 4], target="side_plate", error="line 9")
        self.assertEqual(s["status"], "failed", s)
        self.assertIn("dril", s["text"])
        self.assertIn("did not get", self.client.get(f"/design/{b.pk}/blocks/ai").content.decode())
        self.assertEqual(building.working(b, v)["side_plate"], broken)
        _, _, s = self.run_ai(b, [RuntimeError("connection lost")], wish="something else")
        self.assertEqual((s["status"], s["text"]), ("failed", "RuntimeError: connection lost"))

    def test_an_option_changes_the_base_model_too(self):
        v = self.finished()
        b = v.design
        with mock.patch("studio.engine.preview.launch", return_value="abc"):
            self.act(b, "option", part="K02", label="Block")
            old, new = "return b1(p) | b2(p)", 'return b1(p) | (b2(p) if p.get("block", 1) else {"K02": []})'
            edit = lambda a, c: ("edit_file", {"file_path": "/model.py", "old_string": a, "new_string": c})  # noqa: E731
            _, _, s = self.run_ai(b, [edit("k = [", "k = [0.0] + ["), edit('parts["K02"][0].edges()', '(parts["K02"][0].edges() if "K02" in parts else [])'), ("block_build", {}), edit(old, new), "The block can be left out."],
                                  target="block", wish="Leave out K02 if the switch is off")
            self.assertEqual((s["status"], list(s["files"]), s["block"]), ("ready", ["model.py"], "block"), s)
            a = self.act(b, "adopt", block="block", text=building.working(b, v)["block"])
        self.assertIn("Changed lines in model.py", a["ai"])
        self.assertIn(new, building.base_code(b, v))

    def test_stop_missing_key_and_a_restart(self):
        v = self.finished()
        b = v.design
        a, _, s = self.run_ai(b, [("grep", {"pattern": "x"}), "never"], wish="no")
        self.assertIn("describe in a sentence", a["ai"])
        self.assertNotIn("error", a)
        with mock.patch.object(block_writer.workflow, "_check_credit", side_effect=lambda *t: block_writer.stop(b)):
            _, _, s = self.run_ai(b, [("grep", {"pattern": "x"}), "never"], wish="a plate please")
        self.assertEqual((s["status"], s["files"]), ("stopped", {}))
        block_writer._store(b, s | {"status": "running"})
        self.assertIn("server was stopped", block_writer.state(b)["text"])
        with mock.patch.object(agents, "key_present", return_value=False):
            self.assertIn("needs an API key", self.act(b, "ai", wish="a plate please")["ai"])
            self.assertContains(self.client.get(f"/design/{b.pk}/blocks"), "needs an API key")
        self.act(b, "ai_close")
        self.assertIsNone(block_writer.state(b))
