"""Starts the CAD process separately from the web server: without an API key in the environment, with a time limit.
On Linux and in the container cad/sandbox.py also takes network, other files and other processes away from it."""
import atexit
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import nullcontext, suppress
from functools import lru_cache
from pathlib import Path

from django.conf import settings

from ..spec import specification
from ..cad import sandbox
from ..cad.code_check import check

WORKER = Path(__file__).resolve().parents[1] / "cad" / "worker.py"
ENVIRONMENT = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "TEMP", "TMP", "TMPDIR", "LONG", "LC_ALL", "HOME", "USERPROFILE",
            "LOCALAPPDATA", "APPDATA", "LD_LIBRARY_PATH", "NUMBER_OF_PROCESSORS", "SPECPRODUCE_PROCESSES")


# Other modules can add checks to a measurement and files to an export without this module knowing them. An entry has complete(folder, measurement, dest) -> measurement
# and export(folder) -> list of errors, see electronics/controls.py and apps.py.
EXTENSIONS: list = []

_lock = threading.Lock()
FONTS = """import matplotlib.font_manager
from ezdxf.fonts import fonts
fonts.load()"""


def environment(tmp: Path) -> dict:
    """The CAD process sees only these variables, the API key is not among them. tmp becomes its home and temporary folder,
    apart from the folder of the job the only place it may write to."""
    fonts = str(_font_folder())
    return ({k: os.environ[k] for k in ENVIRONMENT if k in os.environ}
            | {"PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg", "MPLCONFIGDIR": fonts, "XDG_CACHE_HOME": fonts, **dict.fromkeys(("HOME", "TMPDIR", "TEMP", "TMP"), str(tmp))})


def _font_folder() -> Path:
    with _lock:   # otherwise two threads would create it at the same time
        return _fonts_once()


@lru_cache
def _fonts_once() -> Path:
    """matplotlib and ezdxf keep a list of the installed fonts. Created once per server start by a process without generated code, read-only for the others."""
    folder = Path(tempfile.mkdtemp(prefix="specproduce-fonts-"))
    atexit.register(shutil.rmtree, folder, True)
    env = {k: os.environ[k] for k in ENVIRONMENT if k in os.environ} | {"MPLBACKEND": "Agg", "MPLCONFIGDIR": str(folder), "XDG_CACHE_HOME": str(folder)}
    subprocess.run([sys.executable, "-I", "-c", FONTS], env=env, capture_output=True, timeout=300)   # if it fails, each process makes its own list
    return folder


@lru_cache
def isolation() -> dict:
    """{"network": bool, "files": bool}, what this machine locks for the CAD process."""
    return sandbox.report()


def code_errors(folder: Path) -> str:
    """model.py and every tool it may import go through the same check. Empty if everything is allowed."""
    f = check((folder / "model.py").read_text(encoding="utf-8")) if (folder / "model.py").exists() else []
    for d in sorted((folder / "tools").glob("*.py")):
        f += [f"tools/{d.name}: {x}" for x in check(d.read_text(encoding="utf-8"), probe=True)]
    for d in sorted((folder / "blocks").glob("*.py")):
        f += [f"blocks/{d.name}: {x}" for x in check(d.read_text(encoding="utf-8"), probe=True)]
    return "Code rejected:\n" + "\n".join(f) if f else ""


def build_version(folder: Path, export: bool = False) -> dict:
    """Full run: geometry, FEM, MuJoCo and parameter test. The result is in measurement.json."""
    m = _complete(folder, _job(folder, ["--export"] if export else [], folder / "measurement.json"), folder / "measurement.json")
    if export and m["ok"]:
        m["export_error"] = m.get("export_error", []) + [x for e in EXTENSIONS for x in e.export(folder)]
    return m


def quick_build(folder: Path, only=()) -> dict:
    """Only geometry, metrics, collisions and 3D mesh, plus individual FEM and MuJoCo cases on request. The result is in quick.json."""
    return _complete(folder, _job(folder, ["--only=" + ",".join(only)] if only else ["--preview"], folder / "quick.json"), folder / "quick.json")


def _complete(folder, m, dest):
    for e in EXTENSIONS:
        m = e.complete(folder, m, dest)
    return m


def attempt(folder: Path, code: str) -> dict:
    """Runs a small script by the agent, same rules as for model.py."""
    if violations := check(code, probe=True):
        return {"ok": False, "error": "Script rejected:\n" + "\n".join(violations)}
    if error := code_errors(folder):
        return {"ok": False, "error": error}
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "probe.py").write_text(code, encoding="utf-8")
        return _launch(folder, [f"--probe={Path(d) / 'probe.py'}"], Path(d) / "result.json", 180, d)


def _job(folder, option_list, dest):
    for f in ("spec.json", "model.py"):
        if not (folder / f).exists():
            return {"ok": False, "error": f"{f} missing"}
    if error := code_errors(folder):
        return {"ok": False, "error": error}
    return _launch(folder, option_list, dest, settings.SPECPRODUCE_TIME_LIMIT)


def _launch(folder, option_list, dest, time_limit, job_tmp=None):
    dest.unlink(missing_ok=True)
    with nullcontext(job_tmp) if job_tmp else tempfile.TemporaryDirectory(prefix="specproduce-") as tmp:
        code, output = run([sys.executable, "-I", str(WORKER), str(folder), *option_list, f"--dest={dest}"], folder, environment(Path(tmp)), time_limit)
    if code is None:
        return {"ok": False, "error": f"Time limit of {time_limit} s exceeded. SPECPRODUCE_TIME_LIMIT in .env sets it for full calculations"}
    if not dest.exists():
        reason = " The system stopped it, usually because memory ran out. In Docker SPECPRODUCE_MEMORY sets the limit. SPECPRODUCE_PROCESSES=2 needs less." if code == -9 else ""
        return {"ok": False, "error": f"CAD process crashed (code {code}).{reason} {output[-1500:]}".strip()}
    return json.loads(dest.read_text(encoding="utf-8"))


_running: set[subprocess.Popen] = set()


def _stop(job):
    """The process and, on Linux and macOS, all its helper processes."""
    if os.name == "posix":
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(job.pid, signal.SIGKILL)
    job.kill()
    job.wait()


@atexit.register
def _stop_all():   # they have a session of their own, so Ctrl+C on the server does not reach them
    for job in list(_running):
        _stop(job)


def _wait(job, time_limit, stop):
    until = time.monotonic() + time_limit
    while (rest := until - time.monotonic()) > 0 and not (stop and stop()):
        with suppress(subprocess.TimeoutExpired):
            return job.wait(timeout=min(rest, 0.3) if stop else rest)
    return None


def run(command, cwd, env, time_limit, stop=None) -> tuple[int | None, str]:
    """Return code (None = time limit exceeded or stop() became true) and error output. The output goes to a file, not a pipe: if the process dies, its helper
    processes keep a pipe open and the server would wait forever. They are stopped here together with it."""
    with tempfile.TemporaryFile() as f:
        job = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=f, start_new_session=True)
        _running.add(job)
        try:
            code = _wait(job, time_limit, stop)
        finally:
            _stop(job)
            _running.discard(job)
        f.seek(0)
        return code, f.read().decode("utf-8", "replace")


def violated(measurement: dict) -> list[dict]:
    """Fixed and minimum requirements that are not verified. Wishes do not count."""
    return [p for p in measurement.get("checks", []) if p["kind"] in "FM" and p["status"] in ("violated", "missing")]


SYSTEM = {"id": "System", "name": "Whole system", "components": []}   # Selection for the coarse model


def belongs_to(p: dict, group: dict | None) -> bool:
    """Does a check row belong to the subassembly? Without a group every row counts, for SYSTEM only the system level.
    Circuit and software have gates of their own, the code agent can do nothing about them."""
    if p.get("method") in specification.CONTROL_METHODS:
        return False
    if group is None:
        return True
    if p.get("rule") and p["status"] == "missing":   # Metrics from the rulebook may be missing until final assembly
        return False
    if used_by := p.get("used_by"):   # a main dimension belongs to every subassembly that meets there, and the coarse model already has to keep it
        return group == SYSTEM or group["id"] in used_by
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
    value = lambda p: f"{p['metric']} = {p['actual']} (target {p['op']} {p['target']})" if "metric" in p else f"{p['text']} {p.get('verdict', '')}".strip()  # noqa: E731
    z = [f"Geometry valid: {'yes' if m['valid'] else 'NO, affected ' + ', '.join(m.get('invalid_parts') or ['?'])}", "Metrics: " + json.dumps(m["metrics"], ensure_ascii=False)]
    if st:
        z += [f"Parameter test: {st['passed']}/{st['cases']} passed"] + [f"  - {x}" for x in st["error"]]
    z += [f"Collision {x}" for x in butt_joints[:20]]
    z += [f"{p['id']} [{p['kind']}] {p['status']}: {value(p)}" for p in item_rows if p["status"] in ("violated", "missing")]
    if met := [f"{p['id']} {p['metric']} = {p['actual']}" if "metric" in p else p["id"] for p in item_rows if p["status"] == "met"]:
        z.append("Met: " + "; ".join(met))
    for status, text in (("pending", "Not calculated yet (FEM, MuJoCo, sheet metal, configurations)"), ("visual check", "To be judged later by the visual reviewer"), ("trial", "Can only be verified by a physical test")):
        if pending := [p["id"] for p in item_rows if p["status"] == status]:
            z.append(f"{text}: {', '.join(pending)}")
    return "\n".join(z + ["RESULT: " + ("passed" if passed(m, group) else "not passed yet") + ("" if st else ", without parameter test")])


def passed(m: dict, group: dict | None = None, tolerated=frozenset()) -> bool:
    st = m.get("stress_test")
    return bool(m["ok"] and m["valid"] and not collisions(m, group) and not [p for p in violated(m) if belongs_to(p, group) and p["id"] not in tolerated]
                and (not st or st["passed"] == st["cases"]))
