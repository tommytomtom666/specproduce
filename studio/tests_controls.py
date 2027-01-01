"""Electronics and software: one specification for housing, circuit and program."""
import copy
import io
import json
import zipfile
from unittest import mock, skipUnless

from django.test import SimpleTestCase

from .ai import costs, prompts
from .design import changes, extract
from .electronics import circuit, controls, software
from .engine import execution
from .pipeline import workflow
from .spec import specification
from . import tests as base   # not the classes themselves, otherwise their tests would run here once more

Playbook, report, reviewer, write = base.Playbook, base.report, base.reviewer, base.write

LOCKED = all(execution.isolation().values())
T = lambda method: {"method": method, "description": "fits"}  # noqa: E731


def device(id_, name, kind, rail=None, ma=0, **more):
    return {"id": id_, "name": name, "kind": kind, "component": "K02", "rail": rail, "typical_ma": ma, "peak_ma": ma} | more


ELECTRONICS = {
    "controller": "E02", "states": ["on", "charge"], "battery": {"device": "E01", "capacity_ah": 2, "voltage_v": 5, "efficiency": 0.8},
    "rails": [{"name": "main", "voltage_v": 5, "max_a": 1, "source": "E01"}, {"name": "logic", "voltage_v": 3.3, "max_a": 0.3, "source": "E02", "fed_from": "main", "efficiency": 0.66},
              {"name": "usb", "voltage_v": 5, "max_a": 1, "source": "E07"}],
    "devices": [device("E01", "Battery", "supply", "usb", 500, states=["charge"]), device("E02", "Controller", "controller", "main", 150), device("E03", "Lamp", "actuator", "logic", 10), device("E04", "Button", "sensor"),
                device("E05", "Fuse", "protection"), device("E06", "Switch", "switch"), device("E07", "Port", "interface")],
    "signals": [{"name": "lamp", "kind": "digital_out", "pin": "GPIO5", "device": "E03", "description": "Lamp"}, {"name": "button", "kind": "digital_in", "pin": "GPIO6", "device": "E04", "active_low": True, "description": "Button"}]}
SOFTWARE = {"platform": "Small computer", "functions": [{"id": "S01", "name": "Lamp", "behaviour": "Lights up while the button is pressed", "signals": ["lamp", "button"]}],
            "settings": [{"name": "delay_s", "value": 2, "min": 0, "max": 5, "unit": "s", "description": "Afterglow"}]}
REQUIREMENTS = [
    {"id": "A5", "text": "Fuse protects", "kind": "F", "source": "x", "level": "System", "test": T("circuit"),
     "paths": [{"state": "on", "source": "E01", "dest": "E02", "connected": True, "through": ["E05", "E06"]}, {"state": "charge", "source": "E01", "dest": "E02", "connected": False}, {"state": "charge", "source": "E07", "dest": "E01", "connected": True}]},
    {"id": "A6", "text": "Runs 5 h", "kind": "M", "source": "x", "level": "System", "test": T("circuit"), "check_spec": {"metric": "elc_runtime_h", "op": ">=", "limit": 5}},
    {"id": "A-7", "text": "Lamp follows the button", "kind": "F", "source": "x", "level": "System", "test": T("software")}]
P = lambda name, kind, net, **more: {"name": name, "kind": kind, "net": net} | more  # noqa: E731
CIRCUIT = {
    "parts": [
        {"ref": "BT1", "name": "Battery", "device": "E01", "source": "data sheet", "pins": [P("+", "power_out", "BAT", volt=5), P("IN", "power_in", "CHG", volt=5, max_v=6), P("-", "ground", "GND")]},
        {"ref": "F1", "name": "Fuse", "device": "E05", "source": "data sheet", "rating_a": 1, "pins": [P("1", "passive", "BAT"), P("2", "passive", "FUSED")], "links": [{"a": "1", "b": "2"}]},
        {"ref": "SW1", "name": "Switch", "device": "E06", "source": "data sheet", "rating_a": 1, "pins": [P("A", "passive", "FUSED"), P("C", "passive", "V5"), P("B", "passive", "CHG"), P("D", "passive", "USB")],
         "links": [{"a": "A", "b": "C", "states": ["on"]}, {"a": "B", "b": "D", "states": ["charge"]}]},
        {"ref": "J1", "name": "Port", "device": "E07", "source": "unverified", "pins": [P("V", "power_out", "USB", volt=5), P("G", "ground", "GND")]},
        {"ref": "U1", "name": "Controller", "device": "E02", "source": "data sheet", "pins": [P("5V", "power_in", "V5", volt=5, min_v=4.5, max_v=5.5), P("GND", "ground", "GND"), P("3V3", "power_out", None, volt=3.3),
                                                                                              P("GPIO5", "output", "LAMP", volt=3.3, max_v=3.3, max_ma=12), P("GPIO6", "input", "BUTTON", max_v=3.3, pull="up")]},
        {"ref": "R1", "name": "Resistor", "value": "130 Ohm", "device": "E03", "source": "calculated", "pins": [P("1", "passive", "LAMP"), P("2", "passive", "LED")], "links": [{"a": "1", "b": "2", "load": True}]},
        {"ref": "D1", "name": "LED", "device": "E03", "source": "data sheet", "pins": [P("A", "passive", "LED"), P("K", "ground", "GND")], "links": [{"a": "A", "b": "K", "load": True, "one_way": True}]},
        {"ref": "S1", "name": "Button", "device": "E04", "source": "data sheet", "pins": [P("1", "passive", "BUTTON"), P("2", "ground", "GND")]}],
    "wires": [{"id": f"W{i:02d}", "start": a, "end": b, "mm2": 0.25, "colour": "red", "length_mm": 100} for i, (a, b) in enumerate((
        ("BT1.+", "F1.1"), ("F1.2", "SW1.A"), ("SW1.C", "U1.5V"), ("J1.V", "SW1.D"), ("SW1.B", "BT1.IN"), ("J1.G", "BT1.-"), ("BT1.-", "U1.GND"), ("U1.GPIO5", "R1.1"), ("R1.2", "D1.A"), ("D1.K", "U1.GND"), ("U1.GPIO6", "S1.1"), ("S1.2", "U1.GND")), 1)],
    "commissioning": ["5 V at U1.5V"]}
CODE = {
    "logic.py": 'import board\n\n\nclass Lamp:\n    def __init__(self, hardware, clock):\n        self.hardware, self.clock, self.until = hardware, clock, 0\n\n    def step(self):\n        if self.hardware.pressed():\n'
                '            self.until = self.clock() + board.SETTINGS["delay_s"][0]\n        self.hardware.light(self.clock() < self.until)\n',
    "hardware.py": "import board\n\n\nclass Hardware:\n    def __init__(self):\n        from gpiozero import LED, Button\n        self.led, self.button = LED(board.LAMP), Button(board.BUTTON)\n\n"
                   "    def light(self, on):\n        self.led.value = on\n\n    def pressed(self):\n        return self.button.is_pressed\n",
    "main.py": 'import time\n\nfrom logic import Lamp\n\nif __name__ == "__main__":\n    from hardware import Hardware\n    lamp = Lamp(Hardware(), time.monotonic)\n    while True:\n        lamp.step()\n        time.sleep(0.1)\n',
    "README.md": "# Lamp\n",
    "tests/test_lamp.py": 'import unittest\n\nfrom logic import Lamp\n\n\nclass Device:\n    on = down = False\n\n    def light(self, on):\n        self.on = on\n\n    def pressed(self):\n        return self.down\n\n\n'
                          'class LampTest(unittest.TestCase):\n    def test_a7_lamp_follows(self):\n        """Pressed: on, 2 s after letting go: off"""\n        d, now = Device(), [10.0]\n        lamp = Lamp(d, lambda: now[0])\n        lamp.step()\n        self.assertFalse(d.on)\n'
                          '        d.down = True\n        lamp.step()\n        self.assertTrue(d.on)\n        d.down = False\n        now[0] += 2\n        lamp.step()\n        self.assertFalse(d.on)\n'}


def with_controls(spec):
    s = copy.deepcopy(spec) | {"electronics": copy.deepcopy(ELECTRONICS), "software": copy.deepcopy(SOFTWARE)}
    s["requirements"] += copy.deepcopy(REQUIREMENTS)
    return s


def of(cls):
    """Only the helpers of a test class, not its tests once more."""
    return type(cls.__name__ + "Helpers", (cls,), {k: None for k in dir(cls) if k.startswith("test_")})


VModel, Basis = of(base.VModel), of(base.Basis)


class CircuitCheck(SimpleTestCase):
    def setUp(self):
        self.spec = specification.load(json.dumps(with_controls(VModel().spec())))

    def errors(self, modify=lambda c: None, spec=None):
        c = copy.deepcopy(CIRCUIT)
        modify({"part": {p["ref"]: p for p in c["parts"]}, "pin": {f"{p['ref']}.{x['name']}": x for p in c["parts"] for x in p["pins"]}, "wire": {w["id"]: w for w in c["wires"]}, "all": c})
        return " | ".join(circuit.check(circuit.load(json.dumps(c)), spec or self.spec)["errors"])

    def test_good_circuit(self):
        res = circuit.check(circuit.load(json.dumps(CIRCUIT)), self.spec)
        self.assertEqual(res["errors"], [])
        # 150 mA at 5 V plus 10 mA at 3.3 V with 66 % = 160 mA. 2 Ah * 0.8 / 0.16 A = 10 h
        self.assertEqual((res["metrics"]["elc_rail_main_load_a"], res["metrics"]["elc_runtime_h"], res["metrics"]["elc_rail_main_reserve_pct"]), (0.16, 10, 84))
        current = {w["id"]: w["a"] for w in res["wires"]}
        self.assertEqual([current[f"W{i:02d}"] for i in (1, 2, 3, 4, 5, 6, 7)], [0.16, 0.16, 0.16, 0.5, 0.5, 0.5, 0.16])

    def test_every_kind_of_mistake_is_found(self):
        for text, modify in {
            "E04 Button is missing in the circuit": lambda c: c["all"]["parts"].remove(c["part"]["S1"]),
            "GPIO6 is not connected": lambda c: (c["pin"]["U1.GPIO6"].update(net=None), c["pin"]["S1.1"].update(net="GND"), c["wire"]["W11"].update(start="U1.GND")),
            "Short circuit in state on": lambda c: c["part"]["F1"]["links"].append({"a": "2", "b": "3"}) or c["part"]["F1"]["pins"].append(P("3", "ground", "GND")),
            "BT1.+, J1.V feed the same net": lambda c: c["part"]["SW1"]["links"].append({"a": "A", "b": "D"}),
            "U1.GPIO6 sees 5 V, allowed are 3.3 V": lambda c: c["all"]["parts"].append({"ref": "R2", "name": "Pull-up", "device": "E04", "source": "x", "pins": [P("1", "passive", "V5"), P("2", "passive", "BUTTON")], "links": [{"a": "1", "b": "2", "load": True}]}),
            "F1 Fuse: carries 0.16 A, rated for 0.1 A": lambda c: c["part"]["F1"].update(rating_a=0.1),
            "rating_a is missing": lambda c: c["part"]["SW1"].update(rating_a=None),
            "0.50 A need at least 0.06 mm²": lambda c: c["wire"]["W05"].update(mm2=0.05),
            "Net GND: no wire between": lambda c: c["all"]["wires"].remove(c["wire"]["W07"]),
            "W08: joins U1.GPIO5 (net LAMP) with D1.A (net LED)": lambda c: c["wire"]["W08"].update(end="D1.A"),
            "Net ALONE ends at": lambda c: c["pin"]["R1.2"].update(net="ALONE"),
            "nothing holds the line at a defined level": lambda c: c["pin"]["U1.GPIO6"].update(pull=None),
            "a digital output needs output or bidirectional": lambda c: c["pin"]["U1.GPIO5"].update(kind="input"),
            "U1.GPIO7 is connected, but spec.json has no signal": lambda c: c["part"]["U1"]["pins"].append(P("GPIO7", "input", "LAMP", max_v=3.3)),
            "E02 Controller gets no current from rail main": lambda c: c["part"]["SW1"]["links"].pop(0),
            "U1: has a supply but no ground pin": lambda c: c["pin"]["U1.GND"].update(kind="passive"),
            "max_v is missing": lambda c: c["pin"]["U1.5V"].update(max_v=None),
            "commissioning is empty": lambda c: c["all"].update(commissioning=[]),
        }.items():
            with self.subTest(text):
                self.assertIn(text, self.errors(modify))

    def test_too_much_for_the_source(self):
        s = with_controls(VModel().spec())
        s["electronics"]["devices"][1]["peak_ma"] = 1200
        self.assertIn("Rail main: peak load 1.21 A, the source delivers 1 A", self.errors(spec=specification.load(json.dumps(s))))

    def test_two_grounds_need_a_connection(self):
        def modify(c):
            for x in ("U1.GND", "D1.K", "S1.2"):
                c["pin"][x]["net"] = "GND_2"
            c["all"]["wires"].remove(c["wire"]["W07"])
        self.assertIn("Ground GND_2 is not connected to ground GND", self.errors(modify))

    def test_paths_follow_switch_and_fuse(self):
        g = circuit.Grid(circuit.load(json.dumps(CIRCUIT)))
        way = {"state": "on", "source": "E01", "dest": "E02", "connected": True, "through": ["E05", "E06"]}
        self.assertEqual(circuit.path_result(g, way), "")
        self.assertIn("E07 reaches E01", circuit.path_result(g, {"state": "charge", "source": "E07", "dest": "E01", "connected": False, "through": []}))
        c = copy.deepcopy(CIRCUIT)
        c["parts"][2]["links"].append({"a": "C", "b": "E"})
        c["parts"][2]["pins"].append(P("E", "passive", "BAT"))   # a second way around the fuse
        self.assertIn("when E05 opens", circuit.path_result(circuit.Grid(circuit.load(json.dumps(c))), way))
        self.assertEqual(circuit.route(g, self.spec.electronics, "on")[0], "Battery → Fuse → Switch → Controller")

    def test_specification_holds_the_trades_together(self):
        def error(modify):
            s = with_controls(VModel().spec())
            modify(s)
            try:
                return " ".join(specification.load(json.dumps(s)).v_model()[0])
            except ValueError as e:
                return specification.error_text(e)
        self.assertEqual(error(lambda s: None), "")
        self.assertIn("Every device needs a place", error(lambda s: s["electronics"]["devices"][0].update(component=None)))
        self.assertIn("K77 does not exist", error(lambda s: s["electronics"]["devices"][0].update(component="K77")))
        self.assertIn("Pin GPIO5 is used by several signals", error(lambda s: s["electronics"]["signals"][1].update(pin="GPIO5")))
        self.assertIn("less than or equal to 60", error(lambda s: s["electronics"]["rails"][0].update(voltage_v=230)))
        self.assertIn("feed each other in a circle", error(lambda s: s["electronics"]["rails"][0].update(fed_from="logic")))
        self.assertIn("needs the section electronics", error(lambda s: s.update(electronics=None, software=None)))
        self.assertIn("min <= value <= max", error(lambda s: s["software"]["settings"][0].update(value=9)))


class SoftwareCheck(Basis):
    def folder(self, **change):
        v = self.version()
        (v.folder / "spec.json").write_text(json.dumps(with_controls(VModel().spec())), encoding="utf-8")
        for name, text in (CODE | change).items():
            if text is not None:
                (v.folder / "software" / name).parent.mkdir(parents=True, exist_ok=True)
                (v.folder / "software" / name).write_text(text, encoding="utf-8")
        return v

    def errors(self, **change):
        v = self.folder(**change)
        return " | ".join(software.test(v.folder, specification.load(v.text("spec.json")))["errors"])

    @skipUnless(LOCKED, "needs the isolation of Linux")
    def test_tests_prove_the_requirement(self):
        v = self.folder()
        self.assertIn("1 of 1 tests passed", controls.software_report(v.folder))
        self.assertTrue(controls.passed(v.folder, "software"))
        self.assertIn("LAMP = 'GPIO5'", v.text("software/board.py"))
        with mock.patch.object(execution, "run", side_effect=AssertionError("runs again although nothing has changed")):
            controls.software_report(v.folder)
        (v.folder / "software" / "logic.py").write_text(CODE["logic.py"].replace("<", ">"), encoding="utf-8")
        self.assertIn("test_a7_lamp_follows failed", controls.software_report(v.folder))
        self.assertFalse(controls.passed(v.folder, "software"))

    def test_rules_without_running(self):
        for text, change in {"requests only belongs in hardware.py": {"logic.py": "import requests\n" + CODE["logic.py"]}, "Signal lamp is not used": {"hardware.py": "import board\nboard.BUTTON\n"},
                             "pin GPIO5 as a fixed value": {"logic.py": CODE["logic.py"] + "\nx = 'GPIO5'\n"}, "Setting delay_s is not used": {"logic.py": CODE["logic.py"].replace('board.SETTINGS["delay_s"][0]', "2")},
                             "main.py is missing": {"main.py": None}, "tests/test_*.py is missing": {"tests/test_lamp.py": None}}.items():
            with self.subTest(text):
                self.assertIn(text, self.errors(**change))

    @skipUnless(LOCKED, "needs the isolation of Linux")
    def test_generated_code_is_locked_in(self):
        test = "import socket\nimport unittest\nfrom pathlib import Path\n\n\nclass T(unittest.TestCase):\n    def test_a7_net(self):\n        socket.create_connection(('127.0.0.1', 80), 2)\n\n    def test_a7_file(self):\n        Path('/etc/hostname').read_text()\n"
        text = self.errors(**{"tests/test_lamp.py": test})
        self.assertIn("test_a7_net failed", text)
        self.assertIn("test_a7_file failed", text)
        self.assertNotIn("ConnectionRefused", text)

    def test_without_isolation_nothing_runs(self):
        with mock.patch.object(execution, "isolation", return_value={"files": False, "network": False}):
            self.assertIn("cannot lock in", self.errors())

    def test_name_of_the_test_names_the_requirement(self):
        self.assertTrue(software.belongs("test_x.T.test_a57_alarm", "A-57"))
        self.assertFalse(software.belongs("test_x.T.test_a571_alarm", "A-57"))


@skipUnless(LOCKED, "needs the isolation of Linux")
class Agents(VModel):
    def spec(self):
        return with_controls(super().spec())

    JA = [{"id": "A4", "met": True, "reason": "sits"}]
    COMPLETE = [write("/model.py", VModel.COARSE), "Coarse done.", ("spots_change", VModel.IMPORT), ("blocks_replace", {"blocks": VModel.FINE}), "B2 done.", "Overall good."]

    def scripts(self, **more):
        broken = copy.deepcopy(CIRCUIT)
        broken["wires"].pop(2)
        return {"electronics": Playbook(steps=[write("/circuit.json", json.dumps(broken)), ("circuit_checking", {}), "Circuit done.", write("/circuit.json", json.dumps(CIRCUIT)), ("circuit_checking", {}), "Wire added."]),
                "software": Playbook(steps=[write("/software/board.py", "LAMP = 1"), *(write(f"/software/{n}", t) for n, t in CODE.items()), ("software_testing", {}), "Program done."]),
                "code": Playbook(steps=["B1 good." if x is None else x for x in [*self.COMPLETE[:2], None, *self.COMPLETE[2:]]]),
                "visibility": reviewer(report((), self.JA)), "technical": reviewer(report()), "control": reviewer(report())} | more

    def test_one_specification_three_trades(self):
        v, llm = self.ready(), self.scripts()
        workflow.run_pass(v, ab=2, llm=llm)
        v.refresh_from_db()
        self.assertEqual((v.status, v.error), ("done", ""))
        checks = {p["id"]: p["status"] for p in v.data("measurement.json")["checks"]}
        self.assertEqual({k: checks[k] for k in ("A5", "A6", "A-7", "ERC", "SW")}, dict.fromkeys(("A5", "A6", "A-7", "ERC", "SW"), "met"))
        self.assertIn("Net V5: no wire between", str(llm["electronics"].seen[3]))   # the gate of the app sent it back
        self.assertIn("GPIO5", v.text("software/board.py"))                         # not what the agent wrote
        self.assertIn("GPIO5", str(llm["software"].seen[0][-1].content))
        self.assertIn("circuit_checking", str(llm["control"].seen[0]))
        steps = [e.text for e in v.events.all()]
        self.assertLess(next(i for i, x in enumerate(steps) if "Gate “Software with tests” passed" in x), next(i for i, x in enumerate(steps) if "Coarse model" in x))
        page = self.client.get(f"/design/{v.design_id}/")
        for x in ("Way of the current", "Battery → Fuse → Switch → Controller", "Tests with the simulated device", "Pressed: on, 2 s after letting go: off", "Not built, not measured", "has not been run", "schematic.svg"):
            self.assertContains(page, x)
        for name in (*controls.EXPORTS, "circuit.json", "software_test.json"):
            self.assertEqual(self.client.get(f"/version/{v.pk}/file/{name}").status_code, 200, name)
        names = zipfile.ZipFile(io.BytesIO(b"".join(self.client.get(f"/version/{v.pk}/package").streaming_content))).namelist()
        self.assertTrue({"circuit.json", "wiring.csv", "software/main.py", "software/tests/test_lamp.py"} <= set(names))
        everything = "".join(p.read_text(encoding="utf-8") for p in v.design.project.folder.rglob("spec.md"))
        for x in ("GPIO5", "delay_s", "Lights up while the button is pressed"):
            self.assertIn(x, everything)
        print_ = v.fingerprint()
        (v.folder / "circuit.json").write_text(json.dumps(CIRCUIT | {"notes": ["x"]}), encoding="utf-8")
        self.assertNotEqual(v.fingerprint(), print_)   # an acceptance does not cover a circuit that was changed afterwards

    def test_defects_go_to_the_trade_that_can_fix_them(self):
        flaw = lambda site: {"severity": "significant", "site": site, "findings": f"Defect at {site}", "correction": "Correct"}  # noqa: E731
        llm = self.scripts(control=reviewer(report([flaw("Circuit: F1"), flaw("Software: logic.py"), flaw("Mechanics: K02")]), report()), visibility=reviewer(report((), self.JA), report((), self.JA)), technical=reviewer(report(), report()))
        llm["electronics"].steps.append("The fuse is right.")
        llm["software"].steps.append("The logic is right.")
        llm["code"].steps.append("The block is right.")
        v = self.ready()
        workflow.run_pass(v, ab=2, llm=llm)
        v.refresh_from_db()
        self.assertEqual((v.status, v.error), ("done", ""))
        for who, own in (("electronics", "Circuit: F1"), ("software", "Software: logic.py"), ("code", "Mechanics: K02")):
            last = str(llm[who].seen[-1][-1].content) + str(llm[who].seen[-1][1].content)
            self.assertIn(f"Defect at {own}", last)
            self.assertEqual(last.count("Defect at") // max(1, last.count(f"Defect at {own}")), 1, who)
        self.assertIn("The fuse is right.", str(llm["control"].seen[2][-1].content))
        self.assertEqual({"Electronics agent", "Software agent", "Electronics and software reviewer"} - {a["agent"] for a in costs.overview(v)["agents"]}, set())

    def test_agent_must_not_change_requirements_or_files_of_others(self):
        llm = self.scripts(electronics=Playbook(steps=[write("/spec.json", "{}"), write("/model.py", "x"), write("/circuit.json", json.dumps(CIRCUIT)), "Done."]))
        v = self.ready()
        workflow.run_pass(v, ab=2, llm=llm)
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)

    def test_forgotten_device_gets_a_place(self):
        extra = {"id": "E08", "name": "Buzzer", "kind": "actuator", "component": "K03"}
        part = {"id": "K03", "name": "Buzzer", "material": "x", "density_kg_m3": 1000, "kind": "Purchased part", "qty": 1, "envelope_mm": [5, 5, 5]}
        v = self.ready()
        llm = Playbook(steps=[("device_add_missing", {"device": extra, "cause": "alarm"}), ("component_add_missing", {"component": part, "subassembly": "B2", "cause": "alarm"}), ("device_add_missing", {"device": extra, "cause": "alarm"}), "Added."])
        workflow._drive(workflow.agents.control_agent(v, "electronics", llm), "go", v, 2)
        self.assertIn("K03 does not exist", str(llm.seen[1]))
        self.assertEqual([d["id"] for d in v.data("spec.json")["electronics"]["devices"]][-1], "E08")


class MechanicalOnly(VModel):
    def test_nothing_changes_without_electronics(self):
        v = self.ready()
        self.assertEqual(controls.rows(v.folder), [])
        self.assertEqual((controls.view(v), controls.source_text(v.folder), prompts.roles(v.data("spec.json"))), ({}, "", ["visibility", "technical"]))
        workflow._controls(v, {}, {"done": [], "memos": {}})
        self.assertFalse(v.events.filter(stage=2).exists())
        self.assertNotIn("electronics", extract.whole(v))


@skipUnless(LOCKED, "needs the isolation of Linux")
class LaterAdded(VModel):
    def test_change_adds_electronics_to_a_finished_design(self):
        v = self.ready()
        code = Playbook(steps=[*Agents.COMPLETE[:2], "B1 good.", *Agents.COMPLETE[2:]])
        workflow.run_pass(v, ab=2, llm={"code": code, "visibility": reviewer(report((), Agents.JA)), "technical": reviewer(report())})
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        n = changes.create(v.design, "Add a lamp with a button.", "Lamp")
        changes.by_hand(n)
        for name, text in (("proposal.md", "## Why\n\nLight.\n"), ("tasks.md", "## 1. Lamp\n- [ ] 1.1 Circuit\n"), ("delta.yaml", changes.dump({"added": {"requirements": REQUIREMENTS}, "electronics": ELECTRONICS, "software": SOFTWARE}))):
            changes.store(n, name, text)
        n.refresh_from_db()
        self.assertTrue(any(r["title"] == "Signal" and r["id"] == "lamp" for r in changes.rows(n)))
        changes.apply(n)
        llm = Agents.scripts(Agents(), code=Playbook(steps=["Nothing to do."] * 4))
        workflow.run_pass(n, ab=2, llm=llm)
        n.refresh_from_db()
        self.assertEqual((n.status, n.error), ("done", ""))
        changes.accept(n)
        self.assertIn("software", n.data("spec.json"))
        # The next version starts from this circuit and program
        w = workflow.create_version(v.design, "Other length", predecessor=n, only_parameter=True)
        self.assertEqual(w.text("circuit.json"), n.text("circuit.json"))
        self.assertTrue(w.has("software/main.py"))
