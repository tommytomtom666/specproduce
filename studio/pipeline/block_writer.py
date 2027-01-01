"""The language model writes, changes and repairs building blocks. The user describes a wish, the agent works in a folder of its own, builds the result at all its dimensions and improves it.

Nothing of that touches the design: the page takes the finished code over as a draft, and one click brings back what was there before. The code of the agent only ever runs in the locked CAD process.
One run per design at a time. What it is doing stands in block_ai.json, so that the page can show it and a reload loses nothing.
"""
from __future__ import annotations

import difflib
import json
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version as package_version
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission
from django.db import close_old_connections
from django.db.models import F
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from . import workflow
from ..ai import agents, costs, prompts, tools
from ..design import building, extract
from ..electronics import controls
from ..engine import execution, postprocessing, preview
from ..spec import rulebook
from ..design.building import BASE, BlockError
from ..cad import blocks, image
from ..ai.language_models import Task
from ..models import Version

FILE = "block_ai.json"
ROUNDS = 3    # how often the app sends the agent back to work because the finished code does not build
CALLS = 80    # answers of the model per run, a run that goes round in circles must not cost more and more
WISH_MAX = 4000
DOING = {"write_file": "Writes the file {}", "edit_file": "Edits the file {}", "block_build": "Builds the model and checks it", "model_inspect": "Looks at the model", "trial": "Measures the model",
         "look_up": "Reads the base model", "read_file": "Reads the base model", "grep": "Reads the base model", "ls": "Reads the base model", "glob": "Reads the base model"}
LANGUAGES = {"de": "German", "en": "English"}

_running: dict[int, threading.Event] = {}   # design -> stop
_lock = threading.Lock()


class Place:
    """The working folder of the agent. Offers what the tools need of a version."""
    def __init__(self, folder: Path):
        self.folder = folder

    def has(self, name):
        return (self.folder / name).exists()

    def text(self, name):
        return (self.folder / name).read_text(encoding="utf-8") if self.has(name) else ""

    def data(self, name):
        return json.loads(self.text(name)) if self.has(name) else None


# ---------------------------------------------------------------- State for the page
def state(design) -> dict | None:
    d = design.folder / FILE
    try:
        s = json.loads(d.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if s["status"] == "running" and design.pk not in _running:
        s |= {"status": "failed", "text": "The server was stopped during the run. Please start again.", "files": {}}
    return s


def _store(design, s):
    if design.folder.exists():   # the design may have been deleted in the meantime
        tmp = design.folder / f"{FILE}.new"
        tmp.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        tmp.replace(design.folder / FILE)


def difference(s) -> list[dict]:
    """Changed lines per file, for files that existed before. A new file is in the editor anyway."""
    out = []
    for name, code in s.get("files", {}).items():
        old = (s.get("before") or {}).get(name)
        if old is None or building.tidy(old) == code:
            continue
        rows = [x for x in difflib.unified_diff(old.splitlines(), code.splitlines(), lineterm="", n=1)][2:]
        out.append({"file": name if name == BASE else f"blocks/{name}.py", "rows": [{"kind": {"+": "new", "-": "old", "@": "gap"}.get(x[0], ""), "text": "…" if x[0] == "@" else x} for x in rows]})
    return out


# ---------------------------------------------------------------- Start, stop, take over
def start(design, v, wish, target="", spot=None, error="", language="en"):
    """target is the block to change, model.py, or empty for a new block."""
    wish = wish.strip()[:WISH_MAX]
    if len(wish) < 5 and not error:
        raise ValueError("Please describe in a sentence what the building block should do.")
    if not agents.key_present(Task.CODE):
        raise ValueError("Writing with AI needs an API key. Everything else on this page works without one.")
    codes = building.working(design, v)
    if target and target != BASE and target not in codes:
        raise ValueError("This building block no longer exists.")
    with _lock:
        if design.pk in _running:
            raise ValueError("The AI is still working on this design.")
        stop = _running[design.pk] = threading.Event()
    s = {"id": uuid.uuid4().hex[:12], "status": "running", "target": target, "wish": wish, "steps": ["Reads the base model"], "text": "", "files": {}, "block": target, "hints": [], "dollars": 0.0, "unpriced": False, "started": time.time()}
    try:
        _store(design, s)
        _launch(design, v, s, spot, error, language, stop)
    except BaseException:
        _running.pop(design.pk, None)
        raise


def _launch(*args):
    threading.Thread(target=_in_thread, args=args, daemon=True).start()


def stop(design):
    if event := _running.get(design.pk):
        event.set()


def adopt(design, v) -> str | None:
    """The finished code becomes a draft. What was there before is kept for the way back. Returns the block to show."""
    s = state(design)
    if not s or s["status"] not in ("ready", "failed") or not s["files"]:
        return None
    codes = building.working(design, v) | {BASE: building.base_code(design, v)}
    s["before"] = {n: codes.get(n) for n in s["files"]}
    for n, code in s["files"].items():
        building.save(design, v, n, code)
    _store(design, s | {"status": "adopted", "works": s["status"] == "ready"})
    return s["block"]


def undo(design, v) -> str | None:
    s = state(design)
    if not s or s["status"] != "adopted":
        return None
    for n, code in s["before"].items():
        if code is None:
            building.delete(design, v, n)
        else:
            building.save(design, v, n, code)
    _store(design, s | {"status": "undone"})
    return s["block"] if s["before"].get(s["block"]) is not None else None


def close(design):
    if design.pk not in _running:
        (design.folder / FILE).unlink(missing_ok=True)


# ---------------------------------------------------------------- The run
def _in_thread(design, v, s, spot, error, language, stop):
    close_old_connections()
    try:
        s |= work(design, v, s, spot, error, language, stop)
    except workflow.Stopped:
        s |= {"status": "stopped", "files": {}}
    except Exception as e:   # login, limit, network: show in words
        s |= {"status": "failed", "text": workflow._message(e), "files": {}}
    finally:
        s["seconds"] = round(time.time() - s["started"])
        _store(design, s)
        _running.pop(design.pk, None)
        close_old_connections()


def work(design, v, s, spot=None, error="", language="en", stop=None, llm=None) -> dict:
    """Runs the agent until its code builds. Returns what changes in the state."""
    workflow._check_credit(Task.CODE)
    target, folder = s["target"], design.folder / "block_ai"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    try:
        everything, code = building.working(design, v), building.base_code(design, v)
        codes, spec = _readable(design, v, everything)
        if target and target != BASE:
            codes[target] = everything[target]
        preview.fill(v, folder, json.dumps(spec, ensure_ascii=False, indent=1), postprocessing.listing(v), rulebook.state(v)["rules"], code.encode(), codes)
        (folder / "blocks").mkdir(exist_ok=True)
        bench = Bench(design, v, Place(folder), target, codes, code, set(everything))
        allowed = [f"/{BASE}"] if target == BASE else [f"/blocks/{target or '*'}.py", f"/{BASE}"]
        agent = create_deep_agent(
            model=llm or agents.language_model(Task.CODE),
            tools=[bench.tool(), tools.look_up(bench.place), tools.inspect(bench.place), tools.trial(bench.place)],
            system_prompt=prompts.BLOCK.replace("{b3d}", package_version("build123d")).replace("{language}", LANGUAGES.get(language, "English")),
            backend=FilesystemBackend(root_dir=folder, virtual_mode=True),
            permissions=[FilesystemPermission(operations=["write"], paths=[f"/blocks/{n}.py" for n in codes if n != target], mode="deny")] * any(n != target for n in codes) + agents._write_permissions(*allowed),
            checkpointer=InMemorySaver(), name="block")
        text = order(v, s["wish"], target, codes, code, spec, spot, error)
        for _ in range(ROUNDS + 1):
            answer = _drive(agent, text, design, v, s, stop)
            files, problem = bench.files()
            if not files and not problem:
                return {"status": "answer", "text": answer}
            if not problem:
                _step(design, s, "Builds the model and checks it")
                problem, report, _ = bench.check()
            _check(stop)
            if not problem:
                break
            text = f"The app checked your result and it is not finished yet:\n{problem}\n\nPlease correct it."
        block = next((n for n in files if n != BASE), target)
        if problem:
            return {"status": "failed", "text": "The AI did not get the building block to work. Last error:\n" + problem[:1500], "files": files, "block": block}
        return {"status": "ready", "text": answer, "files": files, "block": block, "hints": bench.hints}
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _readable(design, v, codes) -> tuple[dict, dict]:
    """The blocks that can be read, and the specification with them. A faulty one must not keep the others from being worked on."""
    codes = dict(codes)
    while True:
        try:
            return codes, building.specification_of(design, v, codes)
        except BlockError as e:
            del codes[e.file]


def _check(stop):
    if stop and stop.is_set():
        raise workflow.Stopped


def _step(design, s, text):
    if s["steps"][-1] != text:
        s["steps"].append(text)
    _store(design, s)


def _drive(agent, text, design, v, s, stop) -> str:
    last = ""
    for _, messages in workflow._steps_start(agent, text, "1"):
        _check(stop)
        for n in messages:
            if getattr(n, "type", "") != "ai":
                continue
            s["calls"] = s.get("calls", 0) + 1
            if s["calls"] > CALLS:
                raise workflow.StageError(f"The AI did not find a result after {CALLS} steps. Please describe the wish in smaller steps.")
            if u := getattr(n, "usage_metadata", None):
                meta = getattr(n, "response_metadata", None) or {}
                Version.objects.filter(pk=v.pk).update(tokens_in=F("tokens_in") + u.get("input_tokens", 0), tokens_out=F("tokens_out") + u.get("output_tokens", 0))
                dollars, priced = costs.record(v, 2, "block", "Building blocks", u, meta.get("model_name") or "", meta.get("cost"))
                s["dollars"] += dollars
                s["unpriced"] = s["unpriced"] or not priced
            last = (n.text if isinstance(n.text, str) else n.text()).strip() or last
            for c in n.tool_calls:
                _step(design, s, DOING.get(c["name"], "Plans the next steps").format(str(c["args"].get("file_path", "")).lstrip("/")))
    return last


# ---------------------------------------------------------------- Building and checking
class Bench:
    """Builds what the agent wrote and says what is wrong with it. The same state is only built once."""
    def __init__(self, design, v, place, target, codes, code, taken):
        self.design, self.v, self.place, self.target, self.codes, self.code, self.taken = design, v, place, target, codes, code, taken
        self.known, self.hints = {}, []

    def files(self) -> tuple[dict, str]:
        """({name: code} of what changed, problem)"""
        now = {d.stem: building.tidy(d.read_text(encoding="utf-8")) for d in sorted((self.place.folder / "blocks").glob("*.py"))}
        out = {n: c for n, c in now.items() if building.tidy(self.codes.get(n, "")) != c}
        base = building.tidy(self.place.text(BASE))
        if base != building.tidy(self.code):
            out[BASE] = base
        own = [n for n in out if n != BASE]
        if self.target == BASE and own or self.target and self.target != BASE and set(own) - {self.target}:
            return out, f"Only {self.target if self.target == BASE else f'blocks/{self.target}.py'} may be changed"
        if not self.target and len(own) > 1:
            return out, f"Exactly one new building block is wanted, there are {', '.join(own)}. Empty files count as well"
        if not self.target and set(own) & self.taken:
            return out, f"There already is a building block {own[0]}. Please choose another name"
        if not self.target and out and not own:
            return out, "The building block itself is missing, only model.py was changed"
        return out, ""

    def tool(self):
        @tool
        def block_build():
            """Builds the model with your building block: as set, at its smallest and largest dimensions, and switched off where that matters. Reports errors, collisions and dimensions, with a picture. Call without arguments."""
            files, problem = self.files()
            if not files and not problem:
                return "ERROR: Nothing has been written yet."
            if problem:
                return "ERROR: " + problem
            problem, report, folder = self.check()
            text = (f"NOT FINISHED\n{problem}\n\n" if problem else "RESULT: passed\n") + report
            if not folder or not (folder / "scene.json").exists():
                return text
            for name in ("scene.bin", "scene.json"):   # model_inspect shows this one
                shutil.copyfile(folder / name, self.place.folder / name)
            try:
                return image.content(image.overview(folder, self.place.data("spec.json")), text)
            except ValueError:
                return text
        return block_build

    def check(self) -> tuple[str, str, Path | None]:
        """(what is wrong or empty, report, folder of the model as set)"""
        files, _ = self.files()
        key = json.dumps(files, sort_keys=True)
        if key not in self.known:
            self.known[key] = self._build(files)
        problem, report, folder, self.hints = self.known[key]
        return problem, report, folder

    def _build(self, files):
        codes = self.codes | {n: c for n, c in files.items() if n != BASE}
        name = next((n for n in files if n != BASE), self.target)
        try:
            spec = building.specification_of(self.design, self.v, codes)
        except BlockError as e:
            return str(e), "", None, []
        (self.place.folder / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        own = next((a for a in spec["requirements"] if a["source"] == blocks.OWN + name), None)
        cases = [(s["name"], s["when"], s["then"][0]["limit"]) for s in own["scenarios"]] if own else []
        if BASE in files:   # the base model alone must remain what it was. A part that can now be switched off is on
            limit = max(1.0, (self.v.data("measurement.json")["metrics"].get("collision_mm3") or 0) * 1.01)
            cases.append(("Base model", {n: float(blocks.read(n, c).default) for n, c in codes.items()}, limit))
        root = self.place.folder / "cases"
        shutil.rmtree(root, ignore_errors=True)

        def one(x):
            nr, (_, when, _) = x
            dest = root / str(nr)
            dest.mkdir(parents=True)
            values = spec | {"parameter": [p | {"value": when.get(p["name"], p["value"])} for p in spec["parameter"]]}
            preview.fill(self.v, dest, json.dumps(values, ensure_ascii=False), postprocessing.listing(self.v), rulebook.state(self.v)["rules"], files.get(BASE, self.code).encode(), codes)
            return execution.quick_build(dest)
        with ThreadPoolExecutor(2) as pool:
            built = list(pool.map(one, enumerate(cases)))
        before = {p["id"] for p in execution.violated(self.v.data("measurement.json"))}
        problems, report, hints = [], [], []
        for (title, _, limit), m in zip(cases, built):
            if not m["ok"]:
                problems.append(f"{title}: {m['error'][-1500:]}")
                continue
            if not m["valid"]:
                problems.append(f"{title}: invalid geometry at {', '.join(m.get('invalid_parts') or ['?'])}")
            if m["metrics"].get("collision_mm3", 0) > limit:
                problems.append(f"{title}: parts penetrate each other, " + "; ".join(m["collisions"][:8]))
            # Circuit and software are not in this folder. A block changes the shape only, the complete build checks them again
            new = [p for p in execution.violated(m) if p["id"] not in before and not p["id"].startswith("BB-") and p.get("method") not in controls.METHODS]
            lines = [f"{p['id']} {p['text']}" + (f" ({p['actual']} instead of {p['op']} {p['target']})" if "metric" in p else "") for p in new]
            if title == "Base model":
                problems += [f"{title}: requirement now violated: {x}" for x in lines]
            else:
                hints += [x for x in lines if x not in hints]
            k = m["metrics"]
            report.append(f"{title}: built, mass {k.get('mass_kg')} kg, {k.get('length_x_mm')} × {k.get('width_y_mm')} × {k.get('height_z_mm')} mm, collisions {k.get('collision_mm3', 0)} mm³")
        if hints:
            report.append("New violated requirements with the block switched on, tell the user: " + "; ".join(hints))
        return "\n".join(problems), "\n".join(report), root / "0" if cases else None, hints


# ---------------------------------------------------------------- The task
def order(v, wish, target, codes, code, spec, spot, error) -> str:
    boxes = v.data("identifiers.json") or {}
    amount = {z["id"]: z for z in (v.data("measurement.json") or {}).get("bom") or []}
    listing = [f"- {k['id']} {k['name']}, {amount.get(k['id'], {}).get('qty', 0)} pieces, {k['material']}" + (
        "" if k["id"] not in boxes else ", first piece from " + " to ".join("(" + ", ".join(f"{x:.1f}" for x in boxes[k["id"]][e]) + ")" for e in ("min", "max"))) for k in spec.get("components") or []]
    parameters = [f"- {p['name']} = {p['value']:g} {p.get('unit', '')} ({p['min']:g} to {p['max']:g}): {p['description']}" for p in spec["parameter"]]
    t = [f"Design: {v.design.title}", "Parts with their bounding boxes in mm (x to the right, y to the rear, z up):\n" + ("\n".join(listing) or "The design is a single part. It is called \"\" in a.parts, a building block can cut and reshape it but not add parts."),
         "Parameters:\n" + "\n".join(parameters)]
    try:
        t.append("Contents of /model.py:\n" + extract.outline_(code))
    except SyntaxError as e:
        t.append(f"/model.py has a syntax error in line {e.lineno}: {e.msg}")
    if others := [n for n in codes if n != target]:
        t.append("Other building blocks, not to be changed: " + ", ".join(f"/blocks/{n}.py" for n in others))
    if spot:
        t.append("The user clicked here, the wish refers to this place unless it says otherwise:\n" + spot)
    if target == BASE:
        t.append("Your task: change /model.py itself. Write no building block.")
    elif target:
        t.append(f"Your task: change the building block /blocks/{target}.py. Keep what the wish does not mention, also its name and the names of its fields. It reads now:\n```python\n{codes[target]}```")
    else:
        t.append("Your task: write one new building block as /blocks/<name>.py. Choose a short English name in lowercase letters, digits and _.")
    if error:
        t.append(f"It does not build at the moment. Find the cause and repair it, without changing what it is meant to do:\n{error[:3000]}")
    if wish:
        t.append(f"<wish>\n{wish}\n</wish>")
    return "\n\n".join(t)
