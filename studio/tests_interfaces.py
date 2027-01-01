"""Main and interface dimensions: schema, measurement on the model and who is checked again when one of them changes."""
import copy
import json

from . import tests
from .ai import prompts, tools
from .design import extract
from .engine import execution
from .pipeline import workflow
from .spec import specification

CODE = """from build123d import Box, Pos
def b1(p):
    return {"K01": Box(p["l"], 40, p["t"])}
def b2(p):
    return {"K02": Pos(0, 0, p["t"] / 2 + 5) * Box(20, 20, 10)}
def b3(p):
    return {"K03": [Pos(x, 0, -p["t"] / 2 - 5) * Box(10, 40, 10) for x in (-30, 30)]}
def build(p):
    return b1(p) | b2(p) | b3(p)
def metrics(p, parts):
    a, b = (t.bounding_box() for t in parts["K03"])
    return {"calc_last_n": sum(t.volume for t in parts["K01"]) * 0.01, "seat_z": parts["K01"][0].bounding_box().max.Z, "feet_gap": b.min.X - a.max.X}
"""


def dimension(name, value, *used_by, **kw):
    return {"name": name, "value": value, "description": name, "used_by": list(used_by)} | kw


class Base(tests.Basis):
    def spec(self):
        s = json.loads(tests.SPEC)
        s["parameter"] = [{"name": n, "value": w, "min": w - 1, "max": w + 1, "description": n} for n, w in (("l", 100), ("t", 10))]
        s["components"] = [{"id": k, "name": k, "material": "x", "density_kg_m3": 1000, "kind": "Made part", "process": ["milling"], "qty": q, "envelope_mm": e}
                           for k, q, e in (("K01", 1, ["l", 40, "t"]), ("K02", 1, [20, 20, 10]), ("K03", 2, [10, 40, 10]))]
        s["subassemblies"] = [{"id": f"B{i}", "name": f"Group {i}", "task": "carries", "interfaces": "seat", "components": [f"K0{i}"]} for i in (1, 2, 3)]
        s["main_dimensions"] = [dimension("seat_z", "t / 2", "B1", "B2"), dimension("feet_gap", 50, "B1", "B3")]
        t = lambda m: {"method": m, "description": "fits"}  # noqa: E731
        s["requirements"] = [
            {"id": "A1", "text": "Length", "kind": "F", "source": "x", "level": "System", "test": t("measurement"), "check_spec": {"metric": "length_x_mm", "op": "==", "limit": 100}},
            {"id": "A2", "text": "Load", "kind": "F", "source": "x", "level": "Subassembly", "reference": "B1", "test": t("calculation"), "check_spec": {"metric": "calc_last_n", "op": ">=", "limit": 300}},
            {"id": "A3", "text": "Block sits on top", "kind": "F", "source": "x", "level": "Part", "reference": "K02", "test": t("image"), "check_spec": None},
            {"id": "A4", "text": "Feet stand", "kind": "F", "source": "x", "level": "Part", "reference": "K03", "test": t("image"), "check_spec": None}]
        return s

    def ready(self, code=CODE, **changed):
        v = self.version()
        (v.folder / "analysis.md").write_text("# Test\n\n{{main_dimensions}}\n", encoding="utf-8")
        (v.folder / "spec.json").write_text(json.dumps(self.spec() | changed), encoding="utf-8")
        (v.folder / "model.py").write_text(code, encoding="utf-8")
        return v


class Schema(Base):
    def error(self, *dimensions, modify=lambda s: None):
        s = self.spec() | {"main_dimensions": list(dimensions)}
        modify(s)
        with self.assertRaises(ValueError) as e:
            specification.load(json.dumps(s))
        return specification.error_text(e.exception)

    def test_formulas(self):
        s = specification.load(json.dumps(self.spec() | {"main_dimensions": [dimension("b", "a + 1", "B1"), dimension("a", "max(l, t) - 2 * t", "B1", "B2")]}))
        self.assertEqual({k: s.values()[k] for k in "ab"}, {"a": 80, "b": 81})
        self.assertIn("in a circle", self.error(dimension("a", "b", "B1"), dimension("b", "a", "B1")))
        self.assertIn("refers to width", self.error(dimension("a", "width / 2", "B1")))
        self.assertIn("may contain only", self.error(dimension("a", "__import__('os')", "B1")))
        self.assertIn("unknown subassembly B9", self.error(dimension("a", 1, "B9")))
        self.assertIn("already taken", self.error(dimension("l", 1, "B1")))
        self.assertIn("already taken", self.error(dimension("mass_kg", 1, "B1")))
        self.assertIn("Main dimension duplicated: a", self.error(dimension("a", 1, "B1"), dimension("a", 2, "B1")))
        self.assertIn("K01: 'foo * 2' refers to foo", self.error(modify=lambda s: s["components"][0].update(qty="foo * 2")))

    def test_new_analysis_has_to_state_them(self):
        load = lambda s: specification.load(json.dumps(s))  # noqa: E731
        self.assertEqual(load(self.spec()).interfaces(), [])
        old = self.spec()
        del old["main_dimensions"]
        for k in old["components"]:
            del k["qty"], k["envelope_mm"]
        text = " ".join(load(old).interfaces())   # still loads, but a new analysis does not get through like this
        self.assertIn("B1, B2, B3", text)
        self.assertIn("without qty or envelope_mm: K01, K02, K03", text)
        lonely = self.spec()
        lonely["main_dimensions"][1]["used_by"] = ["B3"]
        self.assertIn("share with another one: B3", " ".join(load(lonely).interfaces()))
        v = self.ready(**{"main_dimensions": []})
        self.assertIn("hold the design together", workflow._analysis_error(v))

    def test_tables(self):
        s = specification.load(json.dumps(self.spec()))
        text = specification.tables_insert_into("{{main_dimensions}}", s)
        self.assertIn("| `seat_z` | seat_z | 5 mm | t / 2 | B1, B2 |", text)
        self.assertEqual(specification.tables_remove(text), "{{main_dimensions}}")


class Measured(Base):
    def rows(self, v):
        m = execution.quick_build(v.folder)
        self.assertTrue(m["ok"], m.get("error"))
        return m, {p["id"]: p for p in m["checks"]}

    def test_every_partner_sees_the_deviation(self):
        m, r = self.rows(self.ready(CODE.replace("(-30, 30)", "(-31, 30)")))
        self.assertEqual((r["D-seat_z"]["status"], r["D-feet_gap"]["status"], r["D-feet_gap"]["actual"]), ("met", "violated", 51))
        group = lambda i: {"id": f"B{i}", "components": [f"K0{i}"]}  # noqa: E731
        self.assertEqual([execution.passed(m, group(i)) for i in (1, 2, 3)], [False, True, False])
        self.assertFalse(execution.passed(m, execution.SYSTEM))
        self.assertIn("D-feet_gap", execution.report(m, group(3)))

    def test_not_measured_counts_as_missing(self):
        _, r = self.rows(self.ready(CODE.replace('"seat_z": parts', '"seat": parts')))
        self.assertEqual(r["D-seat_z"]["status"], "missing")

    def test_parts_as_specified_is_a_hint(self):
        m, r = self.rows(self.ready(CODE.replace("Box(20, 20, 10)", "Box(20, 26, 10)")))
        self.assertEqual((r["D-parts"]["kind"], r["D-parts"]["status"]), ("W", "violated"))
        self.assertIn("K02 measures 10 × 20 × 26 instead of 10 × 20 × 20 mm", r["D-parts"]["text"])
        self.assertEqual(execution.violated(m), [])
        s = self.spec()
        s["components"][2]["qty"] = 4
        _, r = self.rows(self.ready(components=s["components"]))
        self.assertIn("K03 2 pcs instead of 4", r["D-parts"]["text"])

    def test_parameter_test_measures_them_too(self):
        v = self.ready(CODE.replace('p["t"] / 2 - 5) * Box(10', '5 - 5) * Box(10').replace("(-30, 30)", '(-20 - p["t"], 20 + p["t"])'))
        m = execution.build_version(v.folder)
        self.assertEqual(m["stress_test"]["passed"] < m["stress_test"]["cases"], True)
        self.assertIn("main dimension feet_gap = 48", " ".join(m["stress_test"]["error"]))


class Neighbours(Base):
    def test_who_is_affected(self):
        old, new = self.spec(), self.spec()
        groups = new["subassemblies"]
        same = lambda: [g["id"] for g in groups if extract.unchanged(old, new, g)]  # noqa: E731
        self.assertEqual((same(), extract.affected(old, new), extract.difference(old, new)), (["B1", "B2", "B3"], {}, ""))
        new["main_dimensions"][1]["value"] = 60   # a different agreement: both partners go back to the agent, the third does not
        self.assertEqual((same(), extract.affected(old, new)), (["B2"], {"B1": ["feet_gap"], "B3": ["feet_gap"]}))
        self.assertIn("- feet_gap: 50 → 60, affects B1, B3", extract.difference(old, new))
        new = self.spec()
        new["parameter"][1]["value"] = 11   # only the size: the code calculates with it, the app checks who it hits
        self.assertEqual((same(), extract.affected(old, new)), (["B1", "B2", "B3"], {"B1": ["seat_z"], "B2": ["seat_z"]}))

    def test_older_versions_without_the_fields(self):
        old, new = self.spec(), self.spec()
        del old["main_dimensions"]
        for k in old["components"]:
            del k["qty"], k["envelope_mm"]
        self.assertTrue(all(extract.unchanged(old, new, g) for g in new["subassemblies"]))
        self.assertEqual(extract.affected(old, new), {})
        new["components"][0]["material"] = "other"
        self.assertEqual([extract.unchanged(old, new, g) for g in new["subassemblies"]], [False, True, True])

    def test_extract_names_partners(self):
        v = self.ready()
        t = extract.for_group(v, v.data("spec.json")["subassemblies"][1], {}, moved=["seat_z"])
        self.assertIn("- seat_z = 5 mm = t / 2: seat_z. Shared with B1", t)
        self.assertNotIn("feet_gap =", t)
        self.assertIn("The main dimensions seat_z are different", t)
        self.assertIn('"name":"feet_gap"', extract.look_up(v, ["feet_gap"]))

    def change(self, modify, code):
        """Second version on top of a finished one, only stage 2 and 3. Returns the version and what the agent was asked."""
        old = self.ready()
        (old.folder / "progress.json").write_text('{"done": ["coarse", "B1", "B2", "B3", "overall"]}')
        ja = [{"id": i, "met": True, "reason": "visible"} for i in ("A3", "A4")]
        good = lambda: {"visibility": tests.reviewer(tests.report([], ja)), "technical": tests.reviewer(tests.report())}  # noqa: E731
        workflow.run_pass(old, ab=2, llm={"code": tests.Playbook(steps=[]), **good()})
        old.refresh_from_db()
        self.assertEqual(old.status, "done", old.error)
        v = workflow.create_version(old.design, "change", old)
        spec = copy.deepcopy(old.data("spec.json"))
        modify(spec)
        (v.folder / "analysis.md").write_text("# Test")
        (v.folder / "spec.json").write_text(json.dumps(spec))
        agent = tests.Playbook(steps=code)
        workflow.run_pass(v, ab=2, llm={"code": agent, **good()})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        return v, [str(g[-1].content) for g in agent.seen if len(g) == 2]

    def test_changed_agreement_brings_in_the_neighbour(self):
        def modify(s):
            s["main_dimensions"][1]["value"] = 60
        v, asked = self.change(modify, [("spots_change", {"file": "model.py", "spots": [{"old": "(-30, 30)", "new": "(-35, 35)"}]}), "Feet moved.", "B1 fits.", "B3 fits."])
        self.assertEqual([a[:19] for a in asked], ["Step rework. /model", "Step subassembly B1", "Step subassembly B3"])
        self.assertIn("The main dimensions feet_gap are different", asked[1])
        log = [e.text for e in v.events.all()]
        self.assertTrue(any("Changed main dimensions: B1 Group 1 (feet_gap); B3 Group 3 (feet_gap)" in z for z in log))
        self.assertTrue(any("Subassembly B2 Group 2 is carried over unchanged" in z for z in log))

    def test_new_size_is_checked_by_the_app_alone(self):
        def modify(s):
            s["parameter"][1]["value"] = 11
        v, asked = self.change(modify, ["Nothing to do, everything calculates with t."])
        self.assertEqual(len(asked), 1)
        self.assertEqual(sum("is carried over unchanged" in e.text for e in v.events.all()), 4)
        self.assertEqual({p["id"]: p["actual"] for p in v.data("measurement.json")["checks"] if p["id"] == "D-seat_z"}, {"D-seat_z": 5.5})


class Tool(Base):
    def test_only_with_notes_of_the_user(self):
        v = self.ready()
        self.assertNotIn("main_dimension_set", [t.name for t in tools.code_tools(v)])
        v.targeted = True
        w = {t.name: t for t in tools.code_tools(v)}["main_dimension_set"]
        self.assertIn("nothing changed", w.invoke({"dimension": dimension("feet_gap", 60, "B7"), "memo": 1, "cause": "Wish"}))
        self.assertIn("affects B1, B3", w.invoke({"dimension": dimension("feet_gap", 60, "B1", "B3"), "memo": 1, "cause": "Wish"}))
        s = v.data("spec.json")
        self.assertEqual(s["main_dimensions"][1]["value"], 60)
        self.assertIn("Note 1: Main dimension feet_gap from 50 to 60", s["notes"][-1])
        self.assertIn("main_dimensions", prompts.CODE)
