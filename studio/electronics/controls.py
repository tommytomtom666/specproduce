"""Electronics and software of a design in one place: what the workflow, the measurement and the pages need from circuit.py and software.py.

Both exist only if spec.json has the sections electronics and software. For a purely mechanical design every function here does nothing.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import circuit, software
from ..spec import specification

METHODS = specification.CONTROL_METHODS
EXPORTS = ("schematic.svg", "schematic.pdf", "schematic.png", "wiring.csv", "electrical_parts.csv", "software.zip")
NOT_TESTED = {"electronics": "Checked on paper: connections, voltages, currents, paths and wires. Not built, not measured, not tested for safety, battery or radio standards.",
              "software": "Tested with a simulated device. hardware.py, which talks to the real parts, has not been run."}


def wanted(spec: dict | None) -> list[str]:
    return [x for x in ("electronics", "software") if (spec or {}).get(x)]


def adopt(source: Path, dest: Path):
    """Circuit and software move along to the next version."""
    if (source / circuit.FILE).exists():
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / circuit.FILE, dest / circuit.FILE)
    if (source / software.FOLDER).is_dir():
        shutil.copytree(source / software.FOLDER, dest / software.FOLDER, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))


def carry_over(folder: Path):
    """What the previous version has and this one does not have yet."""
    old = folder / "previous"
    if not (folder / circuit.FILE).exists() and not software.present(folder):
        adopt(old, folder)


def source_text(folder: Path) -> str:
    """For the fingerprint of a version. Empty without electronics, so that older acceptances stay valid."""
    c = folder / circuit.FILE
    return (c.read_text(encoding="utf-8") if c.exists() else "") + (software.fingerprint(folder) if software.present(folder) else "")


def _spec(folder) -> specification.Specification | None:
    try:
        return specification.load((folder / "spec.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def check_circuit(folder: Path, s=None) -> dict:
    """Result of circuit.check() plus "circuit" and "grid" if the file is readable."""
    s = s or _spec(folder)
    try:
        c = circuit.load((folder / circuit.FILE).read_text(encoding="utf-8"))
    except OSError:
        return {"errors": ["circuit.json is missing"], "notes": [], "metrics": {}, "wires": [], "absent": True}
    except ValueError as e:
        return {"errors": ["circuit.json is invalid:", *specification.error_text(e).splitlines()], "notes": [], "metrics": {}, "wires": []}
    return circuit.check(c, s) | {"circuit": c, "grid": circuit.Grid(c)}


def rows(folder: Path, spec: dict | None = None) -> list[dict]:
    """The requirements with the methods circuit and software as check rows like those of the CAD process."""
    s = _spec(folder)
    if not s or not wanted(spec := spec or json.loads((folder / "spec.json").read_text(encoding="utf-8"))):
        return []
    out, checked, tested = [], None, None
    for a in spec["requirements"]:
        test = a.get("test") or {}
        if test.get("method") not in METHODS:
            continue
        z = {"id": a["id"], "text": a["text"], "kind": a["kind"], "level": a.get("level", "System"), "reference": a.get("reference"), "method": test["method"], "test": test["description"]}
        if test["method"] == "circuit":
            checked = checked or check_circuit(folder, s)
            out.append(z | _circuit_row(a, checked))
        else:
            tested = tested or (software.test(folder, s) if software.present(folder) else {"errors": ["There is no software yet"], "rows": [], "absent": True})
            out.append(z | _software_row(a, tested))
    # A circuit with a defect may meet every single requirement and still burn
    if s.electronics:
        checked = checked or check_circuit(folder, s)
        out.append(_whole("circuit", "Circuit without defects: connections, voltages, currents, wires", checked))
    if s.software:
        tested = tested or (software.test(folder, s) if software.present(folder) else {"errors": ["There is no software yet"], "rows": [], "absent": True})
        out.append(_whole("software", "All software tests pass with the simulated device", tested))
    return out


def _whole(method, text, res):
    return {"id": {"circuit": "ERC", "software": "SW"}[method], "text": text, "kind": "F", "level": "System", "reference": None, "method": method, "test": "Checked by the app for every design with " + ("electronics" if method == "circuit" else "software"),
            "status": "missing" if res.get("absent") else "violated" if res["errors"] else "met", "verdict": _short(res["errors"]) or (f"{len(res['rows'])} tests passed" if method == "software" else f"{len(res['circuit'].parts)} parts and {len(res['wires'])} connections checked")}


def _compared(pr, actual) -> bool:
    eps = 1e-6 * max(1, abs(pr["limit"]))
    return {"<=": actual <= pr["limit"] + eps, ">=": actual >= pr["limit"] - eps, "==": abs(actual - pr["limit"]) <= pr.get("tolerance", 0.01) + eps}[pr["op"]]


def _short(errors, at_most=6):
    return "; ".join(x[:300] for x in errors[:at_most]) + (f"; and {len(errors) - at_most} more" if len(errors) > at_most else "")


def _circuit_row(a, res):
    if not res.get("grid"):
        return {"status": "missing" if res.get("absent") else "violated", "verdict": _short(res["errors"])}
    if a.get("paths"):
        if "elc_voltage_max_v" not in res["metrics"]:   # the netlist cannot be followed yet
            return {"status": "violated", "verdict": _short(res["errors"])}
        bad = [x for w in a["paths"] if (x := circuit.path_result(res["grid"], w))]
        return {"status": "violated" if bad else "met", "verdict": "; ".join(bad) or f"{len(a['paths'])} current path{'s' * (len(a['paths']) > 1)} followed in the netlist"}
    pr = a["check_spec"]
    actual = res["metrics"].get(pr["metric"])
    return {"metric": pr["metric"], "op": pr["op"], "target": pr["limit"], "actual": actual, "status": "missing" if actual is None else "met" if _compared(pr, actual) else "violated"}


def _software_row(a, res):
    if res.get("absent"):
        return {"status": "missing", "verdict": res["errors"][0]}
    own = [r for r in res["rows"] if software.belongs(r["name"], a["id"])]
    if not own:
        return {"status": "missing", "verdict": f"No test has {software.test_key(a['id'])} in its name" if res["rows"] else _short(res["errors"])}
    bad = [r for r in own if r["status"] != "passed"]
    return {"status": "violated" if bad else "met", "verdict": "Failed: " + ", ".join(r["name"] for r in bad) if bad else "Tests with a simulated device: " + "; ".join(r["about"] or r["name"].rsplit(".", 1)[-1] for r in own)}


def complete(folder: Path, m: dict, dest: Path) -> dict:
    """Adds the rows to the measurement of the CAD process and saves it."""
    if not m.get("ok") or not (more := rows(folder)):
        return m
    ids = {z["id"]: z for z in more}
    m["checks"] = [ids.pop(p["id"], p) for p in m["checks"]] + list(ids.values())
    dest.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    return m


def report(rows_: list[dict], errors=(), notes=(), metrics=None) -> str:
    """For the agent."""
    z = [f"ERROR: {x}" for x in errors] + [f"Note: {x}" for x in notes]
    if metrics:
        z.append("Metrics: " + json.dumps(metrics, ensure_ascii=False))
    z += [f"{p['id']} [{p['kind']}] {p['status']}: " + (f"{p['metric']} = {p['actual']} (target {p['op']} {p['target']})" if "metric" in p else p.get("verdict", "")) for p in rows_]
    return "\n".join([*z, "RESULT: " + ("not passed yet" if errors or any(p["status"] != "met" for p in rows_ if p["kind"] in "FM") else "passed")])


def circuit_report(folder: Path) -> str:
    res = check_circuit(folder)
    s = _spec(folder)
    way = [f"{z}: {x}" for z in s.electronics.states for x in circuit.route(res["grid"], s.electronics, z)] if "elc_voltage_max_v" in res["metrics"] else []
    return report([p for p in rows(folder) if p["method"] == "circuit" and p["id"] != "ERC"], res["errors"], res["notes"], res["metrics"]) + "".join(f"\nCurrent path {x}" for x in way)


def software_report(folder: Path) -> str:
    res = software.test(folder, _spec(folder))
    return f"{sum(r['status'] == 'passed' for r in res['rows'])} of {len(res['rows'])} tests passed\n" + report([p for p in rows(folder) if p["method"] == "software" and p["id"] != "SW"], res["errors"])


REPORT = {"electronics": circuit_report, "software": software_report}


def passed(folder: Path, trade: str) -> bool:
    method = {"electronics": "circuit", "software": "software"}[trade]
    return all(p["status"] == "met" for p in rows(folder) if p["method"] == method and p["kind"] in "FM")


def export(folder: Path) -> list[str]:
    """Schematic, lists and software package. Returns the errors."""
    for name in EXPORTS:
        (folder / name).unlink(missing_ok=True)
    s, f = _spec(folder), []
    if s and s.electronics and (res := check_circuit(folder, s)).get("circuit"):
        try:
            from . import schematic   # loads matplotlib, only needed here
            schematic.write(res["circuit"], s, folder)
            (folder / "wiring.csv").write_text(circuit.wiring_csv(res["wires"]), encoding="utf-8")
            (folder / "electrical_parts.csv").write_text(circuit.parts_csv(res["circuit"], s), encoding="utf-8")
        except Exception as e:   # the model must not fail because of a drawing
            f.append(f"Schematic: {type(e).__name__}: {e}")
    if s and s.software and software.present(folder):
        software.write_board(folder, s)
        (folder / "software.zip").write_bytes(software.as_zip(folder))
    return f


def view(v) -> dict:
    """What the design page shows. Empty without electronics."""
    s = _spec(v.folder)
    if not s or not s.electronics:
        return {}
    res, out = check_circuit(v.folder, s), {"limits": NOT_TESTED, "devices": specification.device_rows(s), "device_head": specification.DEVICE_HEAD, "signals": specification.signal_rows(s), "signal_head": specification.SIGNAL_HEAD}
    if c := res.get("circuit"):
        out |= {"circuit": c, "wires": res["wires"], "errors": res["errors"], "notes": res["notes"], "drawing": v.has("schematic.svg"),
                "paths": [(z, circuit.route(res["grid"], s.electronics, z)) for z in s.electronics.states] if "elc_voltage_max_v" in res["metrics"] else []}
    if s.software:
        root = v.folder / software.FOLDER
        out |= {"software": s.software, "files": [(d.relative_to(root).as_posix(), d.read_text(encoding="utf-8", errors="replace")) for d in software.files(v.folder)], "tests": v.data(software.RESULT), "zip": v.has("software.zip")}
    return out
