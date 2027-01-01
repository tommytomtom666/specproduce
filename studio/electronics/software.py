"""The software of a design: folder software/ with Python modules and tests. Written by the software agent, checked here without a language model.

software/board.py       written by the app from spec.json: pins and settings. So a pin exists once, in the specification, and circuit and software cannot drift apart
software/hardware.py    the only module that touches the device (GPIO, camera, network interfaces). It is not executed here
software/*.py           the logic, runs on any computer
software/tests/         test_*.py with unittest and a simulated device. A test for requirement A-57 has a57 in its name
"""
from __future__ import annotations

import ast
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from ..engine import execution
from ..spec import specification

FOLDER, BOARD, RESULT = "software", "board.py", "software_test.json"
RUNNER = Path(__file__).resolve().parents[1] / "cad" / "software_test.py"
TIME_LIMIT = 180
SUFFIXES = {".py", ".md", ".txt", ".html", ".css", ".js", ".service", ".sh", ".toml", ".json", ".conf"}
AT_MOST = 2_000_000   # bytes of all files


def files(folder: Path) -> list[Path]:
    root = folder / FOLDER
    return [d for d in sorted(root.rglob("*")) if d.is_file() and not d.is_symlink() and "__pycache__" not in d.parts]


def present(folder: Path) -> bool:
    return any(d.name != BOARD for d in files(folder))


def test_key(id_: str) -> str:
    """A-57 becomes a57, that is how the tests name it."""
    return re.sub(r"[^a-z0-9]", "", id_.lower())


def belongs(name: str, id_: str) -> bool:
    return test_key(id_) in re.split(r"[._\s(]+", name.lower())


def board(s: specification.Specification) -> str:
    z = ['"""Pins and settings, written by SpecProduce from the specification. Do not edit: the next build overwrites it."""', ""]
    if e := s.electronics:
        z += [*(f"{x.name.upper()} = {x.pin!r}   # {' '.join(x.description.split())}" for x in e.signals), "", f"ACTIVE_LOW = {sorted(x.pin for x in e.signals if x.active_low)!r}"]
    if s.software:
        z += ["", "SETTINGS = {   # name: (value, min, max, unit)", *(f"    {x.name!r}: ({x.value!r}, {x.min!r}, {x.max!r}, {x.unit!r}),   # {' '.join(x.description.split())}" for x in s.software.settings), "}"]
    return "\n".join(z) + "\n"


def write_board(folder: Path, s):
    dest, text = folder / FOLDER / BOARD, board(s)
    if not dest.exists() or dest.read_text(encoding="utf-8") != text:   # otherwise every check would make the model look outdated
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(text, encoding="utf-8")


def rules(folder: Path, s) -> list[str]:
    """What can be seen without running anything."""
    f, code, root = [], {}, folder / FOLDER
    for d in files(folder):
        rel = d.relative_to(root).as_posix()
        if d.suffix not in SUFFIXES:
            f.append(f"{rel}: only text files, no {d.suffix or 'file without extension'}")
        elif d.suffix == ".py":
            try:
                code[rel] = ast.parse(d.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError) as e:
                f.append(f"{rel}: {e}")
    if sum(d.stat().st_size for d in files(folder)) > AT_MOST:
        f.append("The software folder is larger than 2 MB")
    f += [f"{x} is missing" for x in ("main.py", "hardware.py", "README.md") if not (root / x).exists()]
    if not list((root / "tests").glob("test_*.py")):
        f.append("tests/test_*.py is missing")
    own = {Path(x).stem for x in code}
    for rel, tree in code.items():
        if rel in ("hardware.py", BOARD):
            continue
        for n in ast.walk(tree):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) and not n.level else []
            f += [f"{rel}, line {n.lineno}: {x} only belongs in hardware.py, otherwise the logic cannot be tested without the device" for x in names
                  if x.split(".")[0] not in sys.stdlib_module_names | own]
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"(?:GPIO|BCM)\d+", n.value):
                f.append(f"{rel}, line {n.lineno}: pin {n.value} as a fixed value. Use the name from board.py")
    used = {n.attr for t in code.values() for n in ast.walk(t) if isinstance(n, ast.Attribute)} | {a.name for t in code.values() for n in ast.walk(t) if isinstance(n, ast.ImportFrom) for a in n.names}
    texts = {n.value for rel, t in code.items() if rel != BOARD and not rel.startswith("tests/") for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    if s.electronics:   # buses such as the camera ribbon are opened by a driver, not by a pin number
        f += [f"Signal {x.name} is not used: board.{x.name.upper()}" for x in s.electronics.signals if x.kind in ("digital_out", "digital_in", "pwm", "analog_in") and x.name.upper() not in used]
    f += [f"Setting {x.name} is not used" for x in (s.software.settings if s.software else []) if x.name not in texts]
    return f


def fingerprint(folder: Path) -> str:
    h = hashlib.sha256()
    for d in files(folder):
        h.update(d.relative_to(folder).as_posix().encode() + b"\0" + d.read_bytes() + b"\0")
    return h.hexdigest()


def test(folder: Path, s) -> dict:
    """{"errors": [...], "rows": [...]}. Runs the tests once per state of the files, the result is kept in software_test.json."""
    write_board(folder, s)
    if f := rules(folder, s):
        return {"errors": f, "rows": []}
    if not all(execution.isolation().values()):
        return {"errors": ["This system cannot lock in the generated software, so its tests were not run. Use Docker."], "rows": [], "locked": False}
    store, key = folder / RESULT, fingerprint(folder) + hashlib.sha256(RUNNER.read_bytes()).hexdigest()
    try:
        if (old := json.loads(store.read_text(encoding="utf-8")))["key"] == key:
            return old
    except (OSError, ValueError, KeyError):
        pass
    with tempfile.TemporaryDirectory(prefix="specproduce-") as d:   # a copy: the tests may write, but not into the version
        work, tmp = Path(d) / "software", Path(d) / "tmp"
        shutil.copytree(folder / FOLDER, work, symlinks=True)
        tmp.mkdir()
        code, output = execution.run([sys.executable, "-I", str(RUNNER), str(work), f"--dest={work / 'result.json'}"], work, execution.environment(tmp), TIME_LIMIT)
        if code is None:
            res = {"errors": [f"The tests took longer than {TIME_LIMIT} s. Use a simulated clock instead of waiting"], "rows": []}
        elif not (work / "result.json").exists():
            res = {"errors": [f"The tests crashed (code {code}). {output[-1500:]}"], "rows": []}
        else:
            raw = json.loads((work / "result.json").read_text(encoding="utf-8"))
            res = {"errors": list(raw["error"]), "rows": raw["rows"], "output": raw.get("output", "")}
    res["errors"] += [f"{r['name']} {r['status']}: {r['text'].strip()}" for r in res["rows"] if r["status"] != "passed" and "_FailedTest" not in r["name"]]
    if not res["rows"] and not res["errors"]:
        res["errors"].append("There are no tests")
    store.write_text(json.dumps(res | {"key": key}, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def as_zip(folder: Path) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for d in files(folder):
            info = zipfile.ZipInfo(d.relative_to(folder).as_posix(), (2026, 1, 1, 0, 0, 0))   # same content, same file
            info.external_attr = (0o755 if d.suffix == ".sh" else 0o644) << 16
            z.writestr(info, d.read_bytes(), zipfile.ZIP_DEFLATED)
    return buffer.getvalue()
