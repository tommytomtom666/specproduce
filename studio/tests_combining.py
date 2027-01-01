"""Combining projects: contracts, values across connections, the rulebook of the other project, places, and the assembly of real STEP files."""
import ast
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
import yaml
from django.test import SimpleTestCase
from django.utils import translation

from .cad import worker
from .design import specs
from .engine import execution
from .models import Design, Project, Version
from .pipeline import workflow
from .spec import rulebook
from .tests import Basis
from .tests_language import catalogue
from .wording import say
from .combining import assembly, attached, contracts, fitting
from .combining.models import Combination

HERE = Path(__file__).resolve().parent / "combining"
EXAMPLES = HERE.parent / "example"
FRAME, UNIT, ROOF = EXAMPLES / "12_base_frame", EXAMPLES / "3_ventilation_unit", EXAMPLES / "13_unit_roof"


def machine_spec(**parameter):
    """A machine that is only a block: as much as the connections need."""
    spec = json.loads((EXAMPLES / "1_mounting_bracket" / "spec.json").read_text(encoding="utf-8"))
    limits = {"long": (2000, 1000, 5000), "wide": (800, 700, 1200), "density": (100, 10, 1000), "post": (600, 100, 2000), "own_feet": (1, 0, 1), "flow": (1000, 500, 3000)}
    return spec | {"designation": "Machine", "main_dimensions": [], "parameter": [
        {"name": n, "value": parameter.get(n, w), "min": a, "max": b, "unit": "mm", "description": f"Size {n}"} for n, (w, a, b) in limits.items()]}


MACHINE = """connections:
- {name: base, label: Underside, type: machine_on_base_frame, side: machine, at: [0, 0, 0], states: {length: long, width: wide, support_1: post, support_2: post + 600, load: mass_kg}, sets: {own_feet: 0}}
- {name: out, label: Outlet, type: air_duct, side: outlet, at: [long, 0, 0], states: {opening_w: 500, opening_h: 500, air_volume: flow}}
- {name: in, label: Inlet, type: air_duct, side: inlet, at: [0, 0, 0], states: {opening_w: 500, opening_h: 500, air_volume: flow}, follows: {flow: air_volume}}
"""


def measured(m, spec):
    p = {x["name"]: x["value"] for x in spec["parameter"]}
    return {"mass_kg": p["long"] * p["wide"] * 500 * p["density"] / 1e9 if "density" in p else 35.0}


class Combining(Basis):
    def setUp(self):
        super().setUp()
        for target, name in ((assembly.jobs, "submit"),):
            c = mock.patch.object(target, name)
            c.start()
            self.addCleanup(c.stop)
        self.machine = self.design("Machine", machine_spec(), MACHINE)
        self.frame = self.design("Frame", json.loads((FRAME / "spec.json").read_text(encoding="utf-8")), (FRAME / "connections.yaml").read_text(encoding="utf-8"), FRAME)

    def design(self, title, spec, connections, folder=None):
        p = Project.create_new(title)
        d = Design.objects.create(project=p, title=title, description=title)
        if folder:
            shutil.copy2(folder / "rulebook.yaml", rulebook.file(p))
        v = workflow.create_version(d, title)
        (v.folder / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        (v.folder / "model.py").write_text("def build(p):\n    return None\n", encoding="utf-8")
        (v.folder / "measurement.json").write_text(json.dumps({"ok": True, "metrics": measured(None, spec) | {"length_x_mm": 1, "width_y_mm": 1, "height_z_mm": 1}, "checks": [], "bom": []}), encoding="utf-8")
        rulebook.pass_along(v)
        Version.objects.filter(pk=v.pk).update(status="done")
        contracts.file(d).write_text(connections, encoding="utf-8")
        return d

    def joined(self, **values):
        c = assembly.start("Machine on frame", self.machine)
        first = c.members.get()
        first.values = values
        first.save()
        return c, first, assembly.attach(c, first, "base", self.frame, "top")

    def values(self, c, measure=measured):
        state = fitting.fit(list(c.members.all()), measure)
        return [{p["name"]: p["value"] for p in state[m.pk].spec["parameter"]} for m in c.members.all()], state

    def test_examples_state_what_their_contract_asks(self):
        for folder in (FRAME, UNIT, ROOF):
            listing = contracts.read((folder / "connections.yaml").read_text(encoding="utf-8"))
            spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
            for change in sorted((folder / "changes").glob("*/delta.yaml")):   # parameters that only come with a change
                added = (yaml.safe_load(change.read_text(encoding="utf-8")).get("added") or {})
                spec["parameter"] += added.get("parameter", [])
                spec["main_dimensions"] += added.get("main_dimensions", [])
            self.assertEqual(contracts.check(listing, spec, {"mass_kg": 1}), [], folder.name)
        self.assertEqual({c.type for c in contracts.read((UNIT / "connections.yaml").read_text(encoding="utf-8"))}, {"machine_on_base_frame", "roof_on_machine", "air_duct"})

    def test_frame_follows_the_machine_and_its_own_rulebook_applies(self):
        c, first, _ = self.joined()
        (machine, frame), state = self.values(c)
        self.assertEqual(machine["own_feet"], 0)
        self.assertEqual([frame[n] for n in ("length", "width", "support_1", "support_2", "load", "feet_per_side", "rail_thickness")], [2000, 800, 600, 1200, 100, 2, 3])   # never less than the smallest load of the frame
        self.assertEqual({x["status"] for x in fitting.checks(list(c.members.all()), state)}, {"met"})
        first.values = {"long": 2600, "density": 400}   # 416 kg
        first.save()
        (_, frame), state = self.values(c)
        self.assertEqual([frame[n] for n in ("length", "load", "feet_per_side", "rail_thickness")], [2600, 420, 3, 4])
        self.assertEqual({r["id"] for r in list(state.values())[1].result.in_force}, {"RB-01", "RB-02", "RB-03"})

    def test_changed_rulebook_counts_after_taking_it_over(self):
        c, _, m = self.joined()
        book = rulebook.load(self.frame.project)
        path = rulebook.file(self.frame.project)
        path.write_text(path.read_text(encoding="utf-8").replace("value: 2400", "value: 1900"), encoding="utf-8")
        self.assertTrue(book.rules)
        self.assertEqual(self.values(c)[0][1]["feet_per_side"], 2)
        self.assertTrue(assembly.news(m))
        assembly.update(m)
        self.assertEqual(self.values(c)[0][1]["feet_per_side"], 3)

    def test_too_long_or_forbidden_says_which_project_and_why(self):
        c, first, m = self.joined(long=3500)
        with self.assertRaisesRegex(fitting.DoesNotFit, "Frame does not fit: Machine needs Length of the machine 3500 mm, possible are 1500 to 3000") as e:
            self.values(c)
        self.assertEqual(e.exception.member.pk, m.pk)
        first.values = {"post": 1300}   # second support at 1900, less than 200 mm from the end
        first.save()
        with self.assertRaisesRegex(fitting.DoesNotFit, "^Frame: This combination is not offered: The second support"):
            self.values(c)

    def test_weight_is_built_first(self):
        c, _, _ = self.joined()
        order, known = [], {}

        def build(f):
            order.append(f.member.title)
            known[fitting.key(f.spec)] = measured(None, f.spec)
        members, state = assembly._settle(c, lambda m, spec: known.get(fitting.key(spec)), build)
        self.assertEqual(order, ["Machine", "Frame"])
        pending = self.values(c, lambda m, spec: None)[1]
        self.assertEqual(list(pending.values())[1].pending, ["load"])

    def test_projects_that_wait_for_each_other_are_named(self):
        (self.tmp / "connection_types").mkdir()
        contracts.store_type("mutual", """name: Mutual
sides: {a: One, b: Two}
quantities:
- {name: x, label: Weight of one, unit: kg, given_by: a}
- {name: y, label: Weight of two, unit: kg, given_by: b}
""")
        text = "connections:\n- {{name: c, label: Place, type: mutual, side: {}, states: {{x: {}, y: {}}}, follows: {{density: {}}}}}\n"
        one, two = self.design("One", machine_spec(), text.format("a", "mass_kg", "density", "y")), self.design("Two", machine_spec(), text.format("b", "density", "mass_kg", "x"))
        c = assembly.start("Circle", one)
        assembly.attach(c, c.members.get(), "c", two, "c")
        with self.assertRaisesRegex(fitting.DoesNotFit, "wait for each other's measured values: One, Two"):
            assembly._settle(c, lambda m, spec: None, None)

    def test_places_in_a_chain_and_with_a_turn(self):
        c, first, _ = self.joined()
        third = assembly.attach(c, first, "out", self.machine, "in")
        members = list(c.members.all())
        state = fitting.fit(members, measured)
        places = fitting.places(members, state)
        self.assertEqual(places[members[1].pk][:3, 3].tolist(), [0, 0, -125])
        self.assertEqual(places[third.pk][:3, 3].tolist(), [2000, 0, 0])
        third.frozen["connections"][2]["turn"] = [0, 0, 180]   # its inlet looks the other way, so the whole machine turns round
        third.save()
        t = fitting.places(list(c.members.all()), fitting.fit(list(c.members.all()), measured))[third.pk]
        np.testing.assert_allclose(t @ [100, 50, 7, 1], [1900, -50, 7, 1], atol=1e-9)

    def test_attach_swap_and_remove(self):
        c, first, m = self.joined()
        with self.assertRaisesRegex(ValueError, "no longer free"):
            assembly.attach(c, first, "base", self.frame, "top")
        with self.assertRaisesRegex(ValueError, "matching side"):
            assembly.attach(c, first, "out", self.machine, "out")
        with self.assertRaisesRegex(ValueError, "Something is still attached|holds the others"):
            assembly.remove(first)
        with self.assertRaisesRegex(ValueError, "matching side"):
            assembly.swap(m, self.machine)
        other = self.design("Low frame", json.loads((FRAME / "spec.json").read_text(encoding="utf-8")), (FRAME / "connections.yaml").read_text(encoding="utf-8").replace("name: top", "name: plate"), FRAME)
        assembly.swap(m, other)
        m.refresh_from_db()
        self.assertEqual((m.title, m.own), ("Low frame", "plate"))
        self.values(c)
        bigger = self.design("Bigger machine", machine_spec(long=2500), MACHINE.replace("name: base", "name: under"))
        assembly.swap(c.members.get(number=1), bigger)   # the frame stays attached, at the connection with the other name
        self.assertEqual(c.members.get(number=2).onto, "under")
        self.assertEqual(self.values(c)[0][1]["length"], 2500)
        assembly.remove(c.members.get(number=2))
        self.assertEqual(c.members.count(), 1)

    def test_what_a_connection_decides_cannot_be_entered(self):
        c, _, m = self.joined()
        assembly.enter(c, {"m1-long": "2200", "m2-length": "1800", "m2-height": "150", "m1-own_feet": "1"})
        (machine, frame), _ = self.values(c)
        self.assertEqual([machine["long"], machine["own_feet"], frame["length"], frame["height"]], [2200, 0, 2200, 150])
        with self.assertRaisesRegex(ValueError, "^Frame: "):
            assembly.enter(c, {"m2-height": "9999"})

    def test_pages(self):
        r = self.client.post("/combinations", {"name": "Two together", "design": self.machine.pk})
        c = Combination.objects.get()
        self.assertRedirects(r, f"/combination/{c.pk}/")
        self.client.post(f"/combination/{c.pk}/attach", {"onto": "1:base", "with": f"{self.frame.pk}:top"})
        self.assertEqual(c.members.count(), 2)
        self.assertEqual(self.client.post(f"/combination/{c.pk}/attach", {"onto": "nonsense", "with": ""}).status_code, 400)
        r = self.client.get(f"/combination/{c.pk}/")
        self.assertContains(r, "Set by the connections")
        self.assertNotContains(r, 'name="m2-length"')
        self.assertContains(r, 'name="m2-height"')
        with mock.patch.object(assembly, "quick_metrics", measured):
            r = self.client.post(f"/combination/{c.pk}/values", {"m1-long": "2600", "m1-density": "400"}, headers={"HX-Request": "true"})
            self.assertContains(r, "RB-01")
            self.assertContains(r, 'id="rule-m2-rail_thickness"')
            r = self.client.post(f"/combination/{c.pk}/values", {"m1-long": "3500"}, headers={"HX-Request": "true", "accept-language": "de"})
            self.assertContains(r, "Gestell passt nicht: Maschine braucht Länge der Maschine 3500 mm")
            self.assertEqual(self.client.post(f"/combination/{c.pk}/build").status_code, 400)
        for url in ("/combinations", "/combinations/types", f"/combination/{c.pk}/", f"/project/{self.frame.project_id}/connections", f"/project/{self.machine.project_id}/connections?edit=base"):
            self.assertContains(self.client.get(url, headers={"accept-language": "de"}), "Anschl")
        for name in ("../../db.sqlite3", "job.json"):
            self.assertEqual(self.client.get(f"/combination/{c.pk}/file/{name}").status_code, 404)
        self.assertEqual(self.client.post(f"/project/{self.frame.project_id}/delete").status_code, 409)
        self.client.post(f"/combination/{c.pk}/delete")
        self.assertEqual(self.client.post(f"/project/{self.frame.project_id}/delete").status_code, 302)

    def test_attached_inside_the_project(self):
        """Chosen in the configurator of the machine: the frame brings its fields along, and everything stays on the page of the project."""
        specs.ensure(self.frame)
        page, d = f"/project/{self.machine.project_id}/?design={self.machine.pk}", self.machine
        self.assertContains(self.client.get(page), f'value="{self.frame.pk}:top"')
        self.assertRedirects(self.client.post(f"/design/{d.pk}/attached", {"onto": "base", "with": f"{self.frame.pk}:top"}), page)
        c = attached.of(d)
        r = self.client.get(page)
        for text in ('name="m2-height"', "Set by the connections", "Attached projects", f"/project/{d.project_id}/rulebook"):
            self.assertContains(r, text)
        self.assertContains(self.client.get(f"{page}&alone=1"), "Build as version")
        self.assertRedirects(self.client.get(f"/combination/{c.pk}/"), page)
        contracts.file(self.frame).write_text(contracts.file(self.frame).read_text(encoding="utf-8").replace("label: Bearing surface for a machine", "label: New name"), encoding="utf-8")
        self.assertContains(self.client.get(page), "New name")   # nobody has to take over what has changed in a project
        self.assertEqual(self.client.post(f"/project/{self.frame.project_id}/delete").status_code, 409)
        self.client.post(f"/design/{d.pk}/attached", {"onto": "base", "with": ""})
        self.assertIsNone(attached.of(d))
        self.assertFalse(c.folder.exists())
        self.assertContains(self.client.get(page), "Build as version")

    def test_project_goes_with_what_is_attached_to_it(self):
        attached.choose(self.machine, "base", self.frame, "top")
        self.assertEqual(self.client.post(f"/project/{self.machine.project_id}/delete").status_code, 302)
        self.assertEqual((Combination.objects.count(), list(Design.objects.all())), (0, [self.frame]))

    def test_two_connections_that_want_different_values(self):
        c, first, _ = self.joined()
        first.frozen["connections"][2]["sets"] = {"own_feet": 1}   # the inlet wants the feet that the frame rules out
        first.save()
        before = self.design("Machine before", machine_spec(), MACHINE)
        assembly.attach(c, first, "in", before, "out")
        with self.assertRaisesRegex(fitting.DoesNotFit, "^Machine cannot follow both Frame and Machine before: Size own_feet would have to be 0 and 1"):
            self.values(c)

    def test_connection_from_the_form(self):
        url = f"/design/{self.frame.pk}/connections/store"
        entries = {"name": "side", "label": "Side", "type": "air_duct", "side": "outlet", "at-x": "length / 2", "states-opening_w": "500", "states-opening_h": "500", "states-air_volume": "nonsense"}
        self.assertContains(self.client.post(url, entries), "nonsense is not known here", status_code=400)
        self.assertEqual(len(contracts.load(self.frame)), 1)
        self.client.post(url, entries | {"states-air_volume": "2500", "sets-name-0": "feet", "sets-value-0": "0"})
        new = contracts.load(self.frame)[1]
        self.assertEqual((new.at[0], new.states["air_volume"], new.sets), ("length / 2", 2500, {"feet": 0}))
        self.client.post(url, {"text": contracts.text_of(self.frame).replace("label: Side", "label: Flank")})
        self.assertEqual(contracts.load(self.frame)[1].label, "Flank")
        self.client.post(f"/design/{self.frame.pk}/connections/delete", {"name": "side"})
        self.assertEqual(len(contracts.load(self.frame)), 1)
        self.assertContains(self.client.post("/combinations/types", {"key": "air_duct", "text": contracts.as_text([])}), "already exists", status_code=400)


class OnlyIf(SimpleTestCase):
    """A requirement for something an option leaves out, such as the strength of a base frame that another project brings along."""
    def test_requirement_rests_while_its_option_is_off(self):
        a = {"id": "A-1", "text": "Strong enough", "kind": "F", "only_if": {"own": 1}, "check_spec": {"metric": "safety", "op": ">=", "limit": 2, "tolerance": 0}}
        status = lambda own, **values: worker.check_requirements({"parameter": [{"name": "own", "value": own}], "requirements": [a]}, values)[0]["status"]  # noqa: E731
        self.assertEqual([status(1, safety=3), status(1, safety=1), status(1), status(0)], ["met", "violated", "missing", "not applicable"])


class Assembly(SimpleTestCase):
    def test_interference_between_projects_and_files(self):
        """Two cubes of 10 mm, the second one 1 mm inside the first: 100 mm³."""
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as tmp:
            d = Path(d)
            code = "import sys; from build123d import *; b = Box(10, 10, 10); b.label = 'K01 Cube'; c = Box(2, 2, 2).moved(Location((0, 0, 20))); c.label = 'K02 Small'; [export_step(Compound(label='x', children=[b, c]), f'{sys.argv[1]}/{n}.step') for n in '12']"
            self.assertEqual(execution.run([sys.executable, "-c", code, str(d)], d, execution.environment(Path(tmp)), 100)[0], 0)
            turned = [[0, -1, 0, 9], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
            job = {"name": "Cubes", "number": "1", "members": [{"number": n, "title": f"Cube {n}", "step": f"{n}.step", "mass_kg": 1, "matrix": turned if n == 2 else np.eye(4).tolist()} for n in (1, 2)]}
            (d / "job.json").write_text(json.dumps(job), encoding="utf-8")
            execution.run([sys.executable, "-I", str(assembly.SCRIPT), str(d)], d, execution.environment(Path(tmp)), 100)
            r = json.loads((d / "combined.json").read_text(encoding="utf-8"))
            self.assertTrue(r["ok"], r)
            self.assertEqual((r["collision_mm3"], r["pairs"][0]["a"], r["pairs"][0]["b"], r["export_error"], r["size"]), (100, [1, "K01.1"], [2, "K01.1"], [], [19, 10, 26]))
            self.assertEqual({x["k"] for x in json.loads((d / "scene.json").read_text(encoding="utf-8"))}, {"1-K01", "1-K02", "2-K01", "2-K02"})
            for name in ("model.step", "drawing.pdf", "drawing.dxf", "drawing.png"):
                self.assertTrue((d / name).stat().st_size > 1000, name)


class Language(SimpleTestCase):
    def test_everything_is_translated(self):
        own, missing = {}, []
        for name in ("django", "messages"):
            folder = HERE / "locale/de/LC_MESSAGES"
            with mock.patch("studio.tests_language.LOCALE", folder):
                own[name] = catalogue(name)
            compiled = (folder / f"{name}.mo").read_bytes()
            self.assertTrue(all(t.encode() in compiled for texts in own[name].values() for t in texts), f"{name}.mo is older than {name}.po, run msgfmt")
        for d in (HERE / "templates").rglob("*.html"):
            for t in re.findall(r'(?:translate|_\()\s*"([^"]+)"', d.read_text(encoding="utf-8")):
                if t not in own["django"]:
                    missing.append(t)
        with translation.override("de"):
            for d in HERE.glob("*.py"):
                for k in ast.walk(ast.parse(d.read_text(encoding="utf-8"))):
                    if isinstance(k, ast.Raise) and isinstance(k.exc, ast.Call) and k.exc.args:
                        a = k.exc.args[0]
                        t = a.value if isinstance(a, ast.Constant) else "".join(x.value if isinstance(x, ast.Constant) else "7" for x in a.values) if isinstance(a, ast.JoinedStr) else ""
                        if re.search("[a-z]{3}", t) and say(t) == t:
                            missing.append(f"{d.name}:{k.lineno} {t}")
            for d in (HERE / "types").glob("*.yaml"):
                t = contracts.types()[d.stem]
                missing += [x for x in (t.name, t.purpose, *t.sides.values(), *(q.label for q in t.quantities)) if say(x) == x]
        self.assertEqual(missing, [])
