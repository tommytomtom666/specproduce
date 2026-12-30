"""Fast preview for the configurator: only geometry, metrics and collision, every set of values is calculated only once."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time

from . import execution, postprocessing, rulebook, parts, toolbox

KEEP = 12
_active_run: dict[int, tuple[str, subprocess.Popen]] = {}   # design -> (key, process)
_lock = threading.Lock()


def folder(version, key):
    return version.design.folder / "preview" / key


def launch(version, spec, hand=None, rules=None) -> str:
    """Calculates the preview in the background and aborts an older one of the same design. Returns the key."""
    code = (version.folder / "model.py").read_bytes()
    text = json.dumps(spec, ensure_ascii=False, sort_keys=True)
    hand = postprocessing.listing(version) if hand is None else hand
    rules = rulebook.state(version)["rules"] if rules is None else rules
    s = hashlib.sha256(code + toolbox.source(version.folder).encode() + text.encode() + json.dumps([hand, rules], sort_keys=True).encode()).hexdigest()[:16]
    dest = folder(version, s)
    with _lock:
        old = _active_run.get(version.design_id)
        if old and old[1].poll() is None:
            if old[0] == s:
                return s
            old[1].kill()
            old[1].wait()
        if (dest / "measurement.json").exists():
            os.utime(dest)
            return s
        shutil.rmtree(dest, ignore_errors=True)
        _clear_up(dest.parent)
        dest.mkdir(parents=True)
        (dest / "spec.json").write_text(text, encoding="utf-8")
        (dest / "model.py").write_bytes(code)
        postprocessing.adopt(version.folder, dest)
        postprocessing.write(dest, hand)
        rulebook.write(dest, rules)
        if version.has("parts"):
            shutil.copytree(version.folder / "parts", dest / "parts")
        parts.supplement(version.design.project, spec, dest)
        toolbox.adopt(version.folder, dest)
        if error := execution.code_errors(dest):
            (dest / "measurement.json").write_text(json.dumps({"ok": False, "error": error}), encoding="utf-8")
            return s
        tmp = dest / "tmp"   # goes away together with the preview
        tmp.mkdir()
        _active_run[version.design_id] = (s, subprocess.Popen(
            [sys.executable, "-I", str(execution.WORKER), str(dest), "--preview"], cwd=dest, env=execution.environment(tmp),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        return s


def _clear_up(basis):
    if basis.exists():
        for d in sorted(basis.iterdir(), key=lambda d: d.stat().st_mtime, reverse=True)[KEEP - 1:]:
            shutil.rmtree(d, ignore_errors=True)


def state(version, key) -> dict:
    """{done, image, measurement | None, error | None}"""
    dest = folder(version, key)
    job = _active_run.get(version.design_id)
    running = bool(job and job[0] == key and job[1].poll() is None)
    m = None
    if not running:   # only read once the process has finished writing
        try:
            m = json.loads((dest / "measurement.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            m = {"ok": False, "error": "The preview was aborted because a new one started or the server was restarted."}
    elif time.time() - dest.stat().st_mtime > 600:
        job[1].kill()
    return {"done": not running, "image": (dest / "scene.json").exists(), "measurement": m if m and m.get("ok") else None,
            "error": m["error"] if m and not m.get("ok") else None}
