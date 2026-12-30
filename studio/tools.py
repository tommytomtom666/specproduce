"""Tools of the agents: change in bulk, build quickly, calculate individual verifications, try things out and look at the model."""
from __future__ import annotations

import ast
import base64
import json
import shutil
from pathlib import Path

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from . import changes, execution, extract, production, specification, toolbox
from .cad import image
from .cad.code_check import check


class Spot(BaseModel):
    old: str = Field(description="Existing text, must occur exactly once")
    new: str = Field(description="New text")


class Block(BaseModel):
    name: str = Field(description="Name of the top-level function, class or constant")
    code: str = Field(description="Complete new code of this block, empty to delete")


class Look(BaseModel):
    direction: str = Field(default="front oblique", description=", ".join(image.CAMERA_VIEWS))
    parts: list[str] = Field(default=[], description="Components (K03) or subassemblies (B2) to zoom to. Empty for everything")
    only_these: bool = Field(default=False, description="true hides all other parts")
    hide: list[str] = Field(default=[], description="Components or subassemblies to leave out, such as a hood")
    section_axis: str = Field(default="", description="x, y or z cuts the model open")
    section_position: float = Field(default=0, description="Position of the section plane in mm")
    motion: str = Field(default="", description="Name of a calculated MuJoCo case, shows the moving parts in their position")
    share: float = Field(default=1.0, description="0 start, 1 end of the motion")


class Findings(BaseModel):
    severity: str = Field(description="critical (unsafe, unusable or fixed requirement missed), significant (to be changed before building) or Note")
    site: str = Field(description="Component or subassembly, such as K38")
    findings: str = Field(description="What is wrong and how can you tell, at most three sentences")
    correction: str = Field(description="Concrete suggestion with dimensions, one sentence")


class VisualVerdict(BaseModel):
    id: str = Field(description="Number of the requirement")
    met: bool
    reason: str = Field(description="What can be seen in the picture, one sentence")


def image_content(im, text) -> list[dict]:
    return [{"type": "text", "text": text}, {"type": "image", "base64": base64.b64encode(image.png(im)).decode(), "mime_type": "image/png"}]


def groups(version) -> list[dict]:
    return (version.data("spec.json") or {}).get("subassemblies") or []


def _components(version, names):
    """B2 becomes the components of the subassembly, K03 stays."""
    zu = {b["id"]: b["components"] for b in groups(version)}
    return {k for n in names for k in zu.get(n, [n])}


def stock_sheet(version, camera_views: list[Look]):
    spec, orders = version.data("spec.json"), []
    for b in camera_views[:4]:
        if b.direction not in image.CAMERA_VIEWS:
            raise ValueError(f"Direction {b.direction!r} does not exist, possible are {', '.join(image.CAMERA_VIEWS)}")
        if b.section_axis not in ("", "x", "y", "z"):
            raise ValueError("section_axis is x, y or z")
        parts = image.load(version.folder, spec, b.motion, b.share)
        dest, travel = _components(version, b.parts), _components(version, b.hide)
        parts = [t for t in parts if t["k"] not in travel and (not b.only_these or not dest or t["k"] in dest)]
        focus_ = [t for t in parts if t["k"] in dest]
        if not parts or dest and not focus_:
            raise ValueError(f"No parts for {b.parts or 'this selection'}")
        orders.append((parts, b.direction, {"cutout": focus_ or None, "section": (b.section_axis, b.section_position) if b.section_axis else None,
                                              "title": " ".join([*b.parts, b.direction, b.motion]).strip()}))
    return image.several(orders)


# ---------------------------------------------------------------- Tools
def change(version, *allowed):
    @tool
    def spots_change(file: str, spots: list[Spot]) -> str:
        """Changes many places of a file in one call. If one place does not match, nothing is changed. Use this instead of edit_file."""
        name = file.lstrip("/")
        if name not in allowed or not version.has(name):
            return f"ERROR: You may only change {', '.join(allowed)}, and the file must exist."
        text, error = version.text(name), []
        for i, s in enumerate(spots, 1):
            n = text.count(s.old) if s.old else 0
            if n == 1:
                text = text.replace(s.old, s.new)
            else:
                error.append(f"Place {i} comes {n} times: {s.old[:80]!r}")
        if error:
            return "ERROR, nothing changed:\n" + "\n".join(error)
        (version.folder / name).write_text(text, encoding="utf-8")
        return f"{len(spots)} places in {name} changed."
    return spots_change


def put_blocks(code: str, blocks: list[Block]) -> str:
    """Replaces top-level blocks or adds them. ValueError if the result is not valid Python."""
    for b in blocks:
        item_rows = code.splitlines(keepends=True)
        hits = [n for n in ast.parse(code).body if getattr(n, "name", None) == b.name
                   or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == b.name for t in n.targets)]
        new = b.code.strip("\n") + "\n" if b.code.strip() else ""
        if hits:
            n = hits[0]
            start = min([n.lineno, *[d.lineno for d in getattr(n, "decorator_list", [])]]) - 1
            code = "".join(item_rows[:start]) + new + "".join(item_rows[n.end_lineno:])
        elif new:
            code = code.rstrip("\n") + "\n\n\n" + new
        else:
            raise ValueError(f"{b.name} does not exist")
        try:
            ast.parse(code)
        except SyntaxError as e:
            raise ValueError(f"{b.name}: syntax error in line {e.lineno}: {e.msg}") from e
    return code


def code_tools(version):
    def group(name):
        if not name:
            return None
        if name == "System":
            return execution.SYSTEM
        g = next((b for b in groups(version) if b["id"] == name), None)
        if not g:
            raise ValueError(f"Subassembly {name} does not exist")
        return g

    @tool
    def blocks_replace(blocks: list[Block]) -> str:
        """Replaces whole functions or constants in /model.py by name, without repeating the old text. New names are added at the end."""
        try:
            code = put_blocks(version.text("model.py"), blocks)
        except (ValueError, SyntaxError) as e:
            return f"ERROR, nothing changed: {e}"
        (version.folder / "model.py").write_text(code, encoding="utf-8")
        return f"Replaced: {', '.join(b.name for b in blocks)}. " + "; ".join(check(code))

    @tool
    def quick_build(subassembly: str = "", images: bool = True):
        """Builds geometry, metrics and collision in seconds, without FEM, MuJoCo and parameter test, and shows four pictures.
        With subassembly B1, B2, ... only their pictures and tests, with "System" everything, but only the tests of the system level."""
        try:
            g = group(subassembly)
        except ValueError as e:
            return f"ERROR: {e}"
        m = execution.quick_build(version.folder)
        text = execution.report(m, g)
        if not m["ok"] or not images:
            return text
        try:
            im = image.overview(version.folder, version.data("spec.json"), set(g["components"]) if g and g["components"] else None, g["name"] if g else "")
        except ValueError as e:
            return f"{text}\nNo picture: {e}"
        return image_content(im, text)

    @tool
    def verification_calculating(cases: list[str]) -> str:
        """Calculates only the named FEM and MuJoCo cases, such as ["fem_arm", "mbs_door"]. Unchanged FEM cases come from the cache."""
        if not cases or any(not f.startswith(specification.AUTO_PREFIXES) or not f.replace("_", "").isalnum() for f in cases):
            return "ERROR: names start with fem_ or mbs_"
        m = execution.quick_build(version.folder, cases)
        if not m["ok"]:
            return execution.report(m)
        out = [{"case": f"{kind}_{x['name']}", **{k: x[k] for k in ("values", "mesh", "collisions") if x.get(k)}} for kind in ("fem", "mbs") for x in m.get(kind) or []]
        affected = [p for p in m["checks"] if any(p.get("metric", "").startswith(f + "_") for f in cases)]
        return json.dumps(out, ensure_ascii=False) + "\n" + "\n".join(f"{p['id']} {p['status']}: {p['metric']} = {p['actual']} (target {p['op']} {p['target']})" for p in affected)

    @tool
    def model_build() -> str:
        """Full run with FEM, MuJoCo, all requirements and parameter test. Takes minutes, only call it once quick build and individual verifications pass."""
        m = execution.build_version(version.folder)
        return execution.report(m) + ("\n" + production.notes(version) if m["ok"] else "")

    def write_spec(spec) -> str:
        """Saves if the specification stays valid. Otherwise returns the errors."""
        text = json.dumps(spec, ensure_ascii=False, indent=2)
        try:
            error = "\n".join(specification.load(text).v_model()[0]) if version.targeted else specification.load(text) and ""
        except ValueError as e:
            error = specification.error_text(e)
        if not error:
            (version.folder / "spec.json").write_text(text, encoding="utf-8")
        return error

    @tool
    def component_add_missing(component: specification.Component, subassembly: str, cause: str) -> str:
        """Adds a component that was forgotten in the specification, such as a cover or bracket. Requirements stay unchanged."""
        spec = version.data("spec.json")
        dest = next((b for b in spec.get("subassemblies") or [] if b["id"] == subassembly), None)
        if not dest:
            return f"ERROR: subassembly {subassembly} does not exist"
        spec["components"].append(component.model_dump())
        dest["components"].append(component.id)
        spec.setdefault("notes", []).append(f"{component.id} {component.name} added while designing: {cause}")
        if error := write_spec(spec):
            return "ERROR, nothing added:\n" + error
        return f"{component.id} added. build(p) now has to deliver it."

    # Only for notes on the model: what the user explicitly wants may change the specification. Every change is then listed under notes.
    @tool
    def parameter_set_value(parameter: specification.Parameter, memo: int, cause: str) -> str:
        """Changes value and limits of a parameter or creates a new one because a note from the user demands it."""
        spec, new = version.data("spec.json"), parameter.model_dump()
        old = next((p for p in spec["parameter"] if p["name"] == parameter.name), None)
        if old:
            was = f"{parameter.name} from {old['value']:g} to {parameter.value:g} {parameter.unit}"
            old.update(new)
        else:
            was = f"New parameter {parameter.name} = {parameter.value:g} {parameter.unit}"
            spec["parameter"].append(new)
        spec.setdefault("notes", []).append(f"Note {memo}: {was}. {cause}")
        error = write_spec(spec)
        return "ERROR, nothing changed:\n" + error if error else was

    @tool
    def main_dimension_set(dimension: specification.MainDimension, memo: int, cause: str) -> str:
        """Changes a main dimension or creates one because a note from the user demands it. Every subassembly under used_by then has to match it."""
        spec, new = version.data("spec.json"), dimension.model_dump()
        old = next((d for d in spec.get("main_dimensions") or [] if d["name"] == dimension.name), None)
        was = f"Main dimension {dimension.name} " + (f"from {old['value']} to {dimension.value}" if old else f"= {dimension.value}") + f", affects {', '.join(dimension.used_by)}"
        if old:
            old.update(new)
        else:
            spec.setdefault("main_dimensions", []).append(new)
        spec.setdefault("notes", []).append(f"Note {memo}: {was}. {cause}")
        error = write_spec(spec)
        return "ERROR, nothing changed:\n" + error if error else was

    @tool
    def adapt_limit(requirement: str, limit: float, memo: int, cause: str) -> str:
        """Adjusts the limit of a requirement, but only if the user's note explicitly contradicts it. Never to pass a check."""
        spec = version.data("spec.json")
        a = next((a for a in spec["requirements"] if a["id"] == requirement), None)
        if not a or not a.get("check_spec"):
            return f"ERROR: {requirement} does not exist or has no limit"
        spec.setdefault("notes", []).append(f"Note {memo}: limit of {requirement} ({a['text']}) changed from {a['check_spec']['limit']:g} to {limit:g}. {cause}")
        a["check_spec"]["limit"] = limit
        a["text"] += f" (limit changed by note {memo} from the user: {a['check_spec']['metric']} {a['check_spec']['op']} {limit:g})"
        error = write_spec(spec)
        return "ERROR, nothing changed:\n" + error if error else f"{requirement} now applies with {limit:g}"

    @tool
    def component_remove(component: str, memo: int, cause: str) -> str:
        """Removes a component together with its own requirements from the specification because the user no longer wants it."""
        spec = version.data("spec.json")
        if component not in {k["id"] for k in spec.get("components") or []}:
            return f"ERROR: {component} does not exist"
        travel = [a["id"] for a in spec["requirements"] if a.get("reference") == component]
        spec["components"] = [k for k in spec["components"] if k["id"] != component]
        spec["requirements"] = [a for a in spec["requirements"] if a["id"] not in travel]
        for b in spec["subassemblies"]:
            b["components"] = [k for k in b["components"] if k != component]
        spec.setdefault("notes", []).append(f"Note {memo}: {component} removed" + (f", which also drops {', '.join(travel)}" if travel else "") + f". {cause}")
        error = write_spec(spec)
        return "ERROR, nothing changed:\n" + error if error else f"{component} removed. build(p) must no longer deliver it."

    @tool
    def needs_new_analysis(cause: str) -> str:
        """Stops if the notes change the concept and not just individual parts. The user then decides on a new analysis."""
        (version.folder / "zu_large.txt").write_text(cause[:600], encoding="utf-8")
        return "Noted. Finish your work now with one sentence and change nothing more."

    @tool
    def tasks_done(numbers: list[str]) -> str:
        """Ticks off finished tasks of the change, such as ["1.1", "1.2"]."""
        unknown = changes.tick(version, numbers)
        return f"ERROR: {', '.join(unknown)} does not exist in tasks.md" if unknown else "Ticked off."

    return [blocks_replace, change(version, "model.py"), look_up(version), quick_build, verification_calculating, model_build, component_add_missing, inspect(version), trial(version),
            toolbox.agent_tool(version), *([tasks_done] if version.change else []),
            *([parameter_set_value, main_dimension_set, adapt_limit, component_remove, needs_new_analysis] if version.targeted else [])]


def look_up(version):
    @tool
    def look_up(names: list[str]) -> str:
        """Shows the source of functions and constants from /model.py, entries from /spec.json and tools by name, such as
        ["b3_culture", "A-12", "K07", "B2", "tank_l", "tools.flat_roof"]. Use this instead of reading the files in full."""
        return extract.look_up(version, names)
    return look_up


def change_tools(version):
    """For the agent that specifies a change: check its documents, and look at and measure the model that exists."""
    @tool
    def change_checking() -> str:
        """Checks /change/delta.yaml against the specification in force and the rulebook, and whether the other documents are there. Call without arguments."""
        error, notes, _ = changes.check(version, version.folder / "change")
        return "\n".join([*(f"ERROR: {x}" for x in error), *(f"Note: {x}" for x in notes)] + ([] if error else ["The change is valid."]))
    base = version.predecessor
    return [change_checking, change(version, *(f"change/{n}" for n in changes.DOCUMENTS)), look_up(base), inspect(base), trial(base)]


def inspect(version):
    @tool
    def model_inspect(camera_views: list[Look]):
        """Shows up to four pictures of the last built model: zoom to parts, sections, hidden parts or the end position of a motion."""
        if not version.has("scene.json"):
            return "ERROR: There is no built model yet."
        try:
            return image_content(stock_sheet(version, camera_views or [Look()]), "Pictures of the last built model. Reddish faces are cut faces.")
        except ValueError as e:
            return f"ERROR: {e}"
    return model_inspect


def trial(version):
    @tool
    def trial(code: str) -> str:
        """Runs a short Python script and returns what it prints. For trying out build123d or for measuring:
        from model import build; parts = build(p). p contains the nominal dimensions. No file access, at most three minutes."""
        e = execution.attempt(version.folder, code)
        return e["output"] or "(no output)" if e["ok"] else "ERROR\n" + e["error"]
    return trial


def reporting(store: dict, visual_tests: list[str]):
    """Receives the result of a reviewer. Without this call the review counts as not submitted."""
    @tool
    def review_report_submit(defects: list[Findings], visual_verdicts: list[VisualVerdict], summary: str) -> str:
        """Submits the review report, exactly once at the end. Without defects the list is empty."""
        wrong = [b.severity for b in defects if b.severity not in ("critical", "significant", "Note")]
        if wrong:
            return f"ERROR: severity is critical, significant or Note, not {wrong[0]}"
        missing = sorted(set(visual_tests) - {u.id for u in visual_verdicts})
        if missing:
            return f"ERROR: a visual verdict is missing for {', '.join(missing)}"
        store.update(defects=[b.model_dump() for b in defects], visual_verdicts=[u.model_dump() for u in visual_verdicts if u.id in visual_tests], summary=summary)
        return "Report received."
    return review_report_submit


PRESETS = {"3_ventilation_unit": "Ventilation unit with about 310 parts: doors, hinges, "
            "latches, bent parts, FEM and MuJoCo", "4_rope_cross_table": "Table made of panel material: slotted joints, calculations in metrics, cutting plan",
            "6_linear_axis": "Linear axis around uploaded purchased parts: technical data from the parts library, matching hole patterns, swappable articles"}


def presets_pass_along(version):
    """Puts good example projects into /presets/ so that the agent sees what a finished result looks like."""
    source, dest, item_rows = Path(__file__).resolve().parent / "example", version.folder / "presets", ["# Example projects", ""]
    for name, was in PRESETS.items():
        (dest / name).mkdir(parents=True, exist_ok=True)
        for file in ("spec.json", "model.py", "image.png"):
            shutil.copy2(source / name / file, dest / name / file)
        item_rows.append(f"- /presets/{name}/: {was}. image.png shows the result, together with spec.json and model.py.")
    (dest / "README.md").write_text("\n".join(item_rows) + "\n", encoding="utf-8")
