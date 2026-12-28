"""Starts the CAD process separately from the web server: without an API key in the environment, with a time limit."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .cad.code_check import check

WORKER = Path(__file__).resolve().parent / "cad" / "worker.py"
ENVIRONMENT = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "TEMP", "TMP", "TMPDIR", "LONG", "LC_ALL", "HOME", "USERPROFILE",
            "LOCALAPPDATA", "APPDATA", "LD_LIBRARY_PATH", "NUMBER_OF_PROCESSORS")
TIME_LIMIT = 900


def environment() -> dict:
    """The CAD process sees only these variables, the API key is not among them."""
    return {k: os.environ[k] for k in ENVIRONMENT if k in os.environ} | {"PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}


def build_version(folder: Path, export: bool = False) -> dict:
    """Full run: geometry, FEM, MuJoCo and parameter test. The result is in measurement.json."""
    return _job(folder, ["--export"] if export else [], folder / "measurement.json")


def quick_build(folder: Path, only=()) -> dict:
    """Only geometry, metrics, collisions and 3D mesh, plus individual FEM and MuJoCo cases on request. The result is in quick.json."""
    return _job(folder, ["--only=" + ",".join(only)] if only else ["--preview"], folder / "quick.json")


def attempt(folder: Path, code: str) -> dict:
    """Runs a small script by the agent, same rules as for model.py."""
    if violations := check(code, probe=True):
        return {"ok": False, "error": "Script rejected:\n" + "\n".join(violations)}
    if (folder / "model.py").exists() and (violations := check((folder / "model.py").read_text(encoding="utf-8"))):
        return {"ok": False, "error": "model.py rejected:\n" + "\n".join(violations)}
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "probe.py").write_text(code, encoding="utf-8")
        return _launch(folder, [f"--probe={Path(d) / 'probe.py'}"], Path(d) / "result.json", 180)


def _job(folder, option_list, dest):
    for f in ("spec.json", "model.py"):
        if not (folder / f).exists():
            return {"ok": False, "error": f"{f} missing"}
    violations = check((folder / "model.py").read_text(encoding="utf-8"))
    if violations:
        return {"ok": False, "error": "Code rejected:\n" + "\n".join(violations)}
    return _launch(folder, option_list, dest, TIME_LIMIT)


def _launch(folder, option_list, dest, time_limit):
    dest.unlink(missing_ok=True)
    try:
        job = subprocess.run([sys.executable, "-I", str(WORKER), str(folder), *option_list, f"--dest={dest}"],
                              cwd=folder, env=environment(), capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=time_limit)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Time limit of {time_limit} s exceeded"}
    if not dest.exists():
        return {"ok": False, "error": f"CAD process crashed (code {job.returncode}): {job.stderr[-1500:]}"}
    return json.loads(dest.read_text(encoding="utf-8"))


def violated(measurement: dict) -> list[dict]:
    """Fixed and minimum requirements that are not verified. Wishes do not count."""
    return [p for p in measurement.get("checks", []) if p["kind"] in "FM" and p["status"] in ("violated", "missing")]


SYSTEM = {"id": "System", "name": "Whole system", "components": []}   # Selection for the coarse model


def belongs_to(p: dict, group: dict | None) -> bool:
    """Does a check row belong to the subassembly? Without a group every row counts, for SYSTEM only the system level."""
    if group is None:
        return True
    if p.get("rule") and p["status"] == "missing":   # Metrics from the rulebook may be missing until final assembly
        return False
    return p.get("level", "System") == "System" if group == SYSTEM else p.get("reference") in (group["id"], *group["components"])


def collisions(m: dict, group: dict | None) -> list[str]:
    if m["metrics"].get("collision_mm3", 0) <= 1:   # Numerical noise at contact faces
        return []
    return [x for x in m["collisions"] if group in (None, SYSTEM) or any(k + "." in x for k in group["components"])]


def report(m: dict, group: dict | None = None) -> str:
    """Summary of the measurement for the agent. Everything met goes on one line so that the open points stand out."""
    if not m["ok"]:
        return "ERROR\n" + m["error"]
    st, butt_joints = m.get("stress_test"), collisions(m, group)
    item_rows = [p for p in m["checks"] if belongs_to(p, group)]
    value = lambda p: f"{p['metric']} = {p['actual']} (target {p['op']} {p['target']})" if "metric" in p else p["text"]  # noqa: E731
    z = [f"Geometry valid: {'ja' if m['valid'] else 'NO, affected ' + ', '.join(m.get('invalid_parts') or ['?'])}", "Metrics: " + json.dumps(m["metrics"], ensure_ascii=False)]
    if st:
        z += [f"Parameter test: {st['passed']}/{st['cases']} passed"] + [f"  - {x}" for x in st["error"]]
    z += [f"Collision {x}" for x in butt_joints[:20]]
    z += [f"{p['id']} [{p['kind']}] {p['status']}: {value(p)}" for p in item_rows if p["status"] in ("violated", "missing")]
    if met := [f"{p['id']} {p['metric']} = {p['actual']}" if "metric" in p else p["id"] for p in item_rows if p["status"] == "met"]:
        z.append("Met: " + "; ".join(met))
    for status, text in (("pending", "Not calculated yet (FEM, MuJoCo, sheet metal)"), ("visual check", "To be judged later by the visual reviewer"), ("trial", "Can only be verified by a physical test")):
        if pending := [p["id"] for p in item_rows if p["status"] == status]:
            z.append(f"{text}: {', '.join(pending)}")
    return "\n".join(z + ["RESULT: " + ("passed" if passed(m, group) else "not passed yet") + ("" if st else ", without parameter test")])


def passed(m: dict, group: dict | None = None, tolerated=frozenset()) -> bool:
    st = m.get("stress_test")
    return bool(m["ok"] and m["valid"] and not collisions(m, group) and not [p for p in violated(m) if belongs_to(p, group) and p["id"] not in tolerated]
                and (not st or st["passed"] == st["cases"]))
