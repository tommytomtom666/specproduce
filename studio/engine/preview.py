"""Fast preview for the configurator: only geometry, metrics and collision, every set of values is calculated only once."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time

from . import execution, parts, postprocessing, toolbox
from ..spec import rulebook

KEEP = 12
STRETCH = "stretch.json"
_preparing: dict[int, subprocess.Popen] = {}   # version -> process
_tried: set[tuple] = set()   # once per start of the server, also if it fails
_active_run: dict[int, tuple[str, subprocess.Popen]] = {}   # design -> (key, process)
_lock = threading.Lock()


def folder(version, key):
    return version.design.folder / "preview" / key


def fill(version, dest, text, hand, rules, code, codes=None):
    """Everything the CAD process needs to build a draft in the folder dest. text is spec.json."""
    (dest / "spec.json").write_text(text, encoding="utf-8")
    (dest / "model.py").write_bytes(code)
    postprocessing.adopt(version.folder, dest)
    postprocessing.write(dest, hand)
    rulebook.write(dest, rules)
    if version.has("parts"):
        shutil.copytree(version.folder / "parts", dest / "parts")
    parts.supplement(version.design.project, json.loads(text), dest)
    toolbox.adopt(version.folder, dest)
    if codes is not None:
        toolbox.write_blocks(dest, codes)


def launch(version, spec, hand=None, rules=None, code=None, codes=None) -> str:
    """Calculates the preview in the background and aborts an older one of the same design. Returns the key. code and codes are drafts of model.py and the building blocks."""
    code = (version.folder / "model.py").read_bytes() if code is None else code.encode()
    text = json.dumps(spec, ensure_ascii=False, sort_keys=True)
    hand = postprocessing.listing(version) if hand is None else hand
    rules = rulebook.state(version)["rules"] if rules is None else rules
    s = hashlib.sha256(code + toolbox.source(version.folder).encode() + text.encode() + json.dumps([hand, rules, codes], sort_keys=True).encode()).hexdigest()[:16]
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
        fill(version, dest, text, hand, rules, code, codes)
        if error := execution.code_errors(dest):
            (dest / "measurement.json").write_text(json.dumps({"ok": False, "error": error}), encoding="utf-8")
            return s
        tmp = dest / "tmp"   # goes away together with the preview
        tmp.mkdir()
        _active_run[version.design_id] = (s, subprocess.Popen(
            [sys.executable, "-I", str(execution.WORKER), str(dest), "--preview"], cwd=dest, env=execution.environment(tmp),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        return s


def prepare(version):
    """Works out once per version how its parts move with the dimensions, so that the browser can show a change at once. Runs in the background, everything works without it."""
    dest, code = version.folder / STRETCH, execution.code_errors(version.folder)
    source = max((version.folder / n).stat().st_mtime for n in ("model.py", "spec.json"))
    with _lock:
        old = _preparing.get(version.pk)
        if dest.exists() and dest.stat().st_mtime >= source or code or old and old.poll() is None or (version.pk, source) in _tried:
            return
        _tried.add((version.pk, source))
        tmp = version.design.folder / "preview" / f"stretch_{version.number}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        _preparing[version.pk] = subprocess.Popen(
            [sys.executable, "-I", str(execution.WORKER), str(version.folder), "--stretch", f"--dest={dest}"], cwd=version.folder, env=execution.environment(tmp),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stretch(version) -> dict | None:
    d = version.data(STRETCH)
    return d if d and d.get("ok") else None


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
