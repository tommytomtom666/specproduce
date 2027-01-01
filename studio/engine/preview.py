"""Fast preview for the configurator: only geometry, metrics and collision, every set of values is calculated only once."""
import hashlib
import json
import os
import shutil
import sys
import threading
from pathlib import Path

from django.conf import settings

from .. import jobs
from . import execution, parts, postprocessing, toolbox
from ..spec import rulebook

KEEP = 12
STRETCH = "stretch.json"
TIME_LIMIT = 600   # seconds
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
    dest, name = folder(version, s), _key(version)
    with _lock:   # two requests at the same time
        if (old := jobs.current(name)) and old.args == [_relative(dest)]:
            return s
        if (dest / "measurement.json").exists():
            os.utime(dest)
            return s
        jobs.cancel(name)
        jobs.wait(name, 5)   # the old process must not write into the folder any more
        shutil.rmtree(dest, ignore_errors=True)
        _clear_up(dest.parent)
        dest.mkdir(parents=True)
        fill(version, dest, text, hand, rules, code, codes)
        if error := execution.code_errors(dest):
            (dest / "measurement.json").write_text(json.dumps({"ok": False, "error": error}), encoding="utf-8")
            return s
        jobs.submit("preview.build", _relative(dest), key=name)
        return s


def _key(version):
    return f"preview:{version.design_id}"


def _relative(path: Path) -> str:
    return path.relative_to(settings.DATA_DIR).as_posix()


@jobs.task("preview.build", queue=jobs.QUICK)
def _build(place):
    dest = settings.DATA_DIR / place
    tmp = dest / "tmp"   # goes away together with the preview
    tmp.mkdir(exist_ok=True)
    execution.run([sys.executable, "-I", str(execution.WORKER), str(dest), "--preview"], dest, execution.environment(tmp), TIME_LIMIT, jobs.cancelled)


def prepare(version):
    """Works out once per version how its parts move with the dimensions, so that the browser can show a change at once. Runs in the background, everything works without it."""
    dest, code = version.folder / STRETCH, execution.code_errors(version.folder)
    source = max((version.folder / n).stat().st_mtime for n in ("model.py", "spec.json"))
    name = f"stretch:{version.pk}:{source:.0f}"
    if code or dest.exists() and dest.stat().st_mtime >= source or (old := jobs.last(name)) and old.state not in ("lost", "cancelled"):   # once, also if it fails
        return
    jobs.submit("preview.stretch", _relative(version.folder), _relative(version.design.folder / "preview" / f"stretch_{version.number}"), key=name)


@jobs.task("preview.stretch", queue=jobs.QUICK)
def _stretch(place, tmp):
    folder_, tmp = settings.DATA_DIR / place, settings.DATA_DIR / tmp
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    execution.run([sys.executable, "-I", str(execution.WORKER), str(folder_), "--stretch", f"--dest={folder_ / STRETCH}"], folder_, execution.environment(tmp), TIME_LIMIT)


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
    job = jobs.current(_key(version))
    running = bool(job and job.args == [_relative(dest)])
    m = None
    if not running:   # only read once the process has finished writing
        try:
            m = json.loads((dest / "measurement.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            m = {"ok": False, "error": "The preview was aborted because a new one started or the server was restarted."}
    return {"done": not running, "image": (dest / "scene.json").exists(), "measurement": m if m and m.get("ok") else None,
            "error": m["error"] if m and not m.get("ok") else None}
