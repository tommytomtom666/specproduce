"""Import a finished model: STEP and DXF become a parametric design with a configurator.

Everything about the original lies in the version folder under original/ and moves along to every later version:
  original.step, *.dxf   the uploaded files
  findings.md, findings.json what the app measured on them (cad/findings.py)
  values.json             the parameter values with which the code yields the original
  exceptions.json         permitted deviations, "*" ends the comparison
  comparison.json         last result of cad/comparison.py
While the comparison is active, stage 3 also builds the model with the dimensions of the original for every version and reports every deviation.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from ..engine import execution, parts
from ..spec import configurator, rulebook, specification
from ..cad.code_check import check
from ..models import Design, Version, short_name

SCRIPT_CODE = execution.WORKER.with_name("findings.py")
FILE = re.compile(r"(?:original\.step|findings\.md|scene\.(?:json|bin)|[a-z0-9][a-z0-9_-]*\.dxf)")
MAX_DXF = 30


def folder(v) -> Path:
    return v.folder / "original"


def present(v) -> bool:
    return (folder(v) / "original.step").exists()


def waiting(v) -> bool:
    """The files are measured, the rebuild has not started yet."""
    return v.status == Version.Status.RELEASE and present(v) and not v.has("spec.json")


def first(v) -> bool:
    """The rebuild itself, not a later change to it."""
    return present(v) and not v.predecessor_id


# ---------------------------------------------------------------- Upload and measure
def survey(o: Path):
    """Writes findings and 3D mesh into the folder. ValueError if a file is not readable."""
    with tempfile.TemporaryDirectory(prefix="specproduce-") as tmp:
        code, output = execution.run([sys.executable, "-I", str(SCRIPT_CODE), str(o)], o, execution.environment(Path(tmp)), 300)
    if code is None:
        raise ValueError("The files could not be read within five minutes.")
    if code or not (o / "findings.json").exists():
        raise ValueError("The files are not readable: " + (output.strip().splitlines() or ["unknown error"])[-1][:300])


def create_new(project, title: str, wish: str, step, dxf=()) -> Version:
    """New design from uploaded files. It then waits for approval before anything costs money."""
    from .versions import create_version
    if len(dxf) > MAX_DXF:
        raise ValueError(f"Please upload at most {MAX_DXF} drawings at once.")
    if any(f.size > parts.MAX_BYTES for f in (step, *dxf)):
        raise ValueError("A file is larger than 60 MB.")
    content = step.read()
    if b"ISO-10303-21" not in content[:200]:
        raise ValueError("This is not a STEP file (.step or .stp).")
    title = title.strip()[:60] or Path(step.name).stem[:60]
    with tempfile.TemporaryDirectory() as tmp:
        o = Path(tmp) / "original"
        o.mkdir()
        (o / "original.step").write_bytes(content)
        (o / "name.txt").write_text(title, encoding="utf-8")
        for f in dxf:
            raw, name = f.read(), short_name(Path(f.name).stem) or "drawing"
            if b"SECTION" not in raw[:4000] and not raw.startswith(b"AutoCAD Binary DXF"):
                raise ValueError(f"{f.name} is not a DXF file. Please save DWG as DXF first.")
            n, dest = 2, o / f"{name}.dxf"
            while dest.exists():
                n, dest = n + 1, o / f"{name}-{n}.dxf"
            dest.write_bytes(raw)
        survey(o)
        b = Design.objects.create(project=project, title=title, description=wish.strip() or f"{title} Imported from STEP and DXF, to be made adjustable.")
        v = create_version(b, b.description, status=Version.Status.RELEASE)
        shutil.copytree(o, folder(v))
    b = findings(v)
    v.log(1, f"Measured: {b['solid']} bodies, {len(b['parts'])} different parts, {sum(len(d['mass']) for d in b['dxf'])} dimensions from {len(b['dxf'])} drawings")
    return v


def findings(v) -> dict:
    return json.loads((folder(v) / "findings.json").read_text(encoding="utf-8"))


def adopt(start: Path, to: Path):
    if (start / "original").is_dir():
        shutil.copytree(start / "original", to / "original", dirs_exist_ok=True)


# ---------------------------------------------------------------- Finished code instead of agent
def put_code(v, files: dict[str, str], was="") -> Version:
    """Specification and code created outside the app. After that only stage 3 runs. Returns v or, if v is already built, the new version, which then has to be accepted."""
    from . import changes
    try:
        spec = specification.load(files["spec.json"])
    except ValueError as e:
        raise ValueError("spec.json is invalid:\n" + specification.error_text(e)) from e
    if error := check(files["model.py"]):
        raise ValueError("model.py is rejected:\n" + "\n".join(error))
    old = v.data("spec.json")
    if missing := specification.untested_options(json.loads(files["spec.json"]), old):
        raise ValueError("\n".join(missing))
    if not waiting(v):
        v = changes.propose(v.design, v, was.strip()[:300] or "New code from outside", only_parameter=True)
    for name, text in files.items():
        (v.folder / name).write_text(text, encoding="utf-8")
    if not v.to_accept:
        Design.objects.filter(pk=v.design_id).update(title=spec.designation)
        v.design.title = spec.designation
    rulebook.pass_along(v)
    return v


# ---------------------------------------------------------------- Dimensions of the original
def _lies(v, name):
    d = folder(v) / name
    return json.loads(d.read_text(encoding="utf-8")) if d.exists() else {}


def _write(o: Path, name, data):
    (o / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def remember_values(v):
    """Before the build. The first time, the values of the specification are those of the original. If a parameter is added later, for example by a rule,
    the value with which it was introduced applies."""
    if present(v):
        old = _lies(v, "values.json")
        _write(folder(v), "values.json", {p["name"]: p["value"] for p in v.data("spec.json")["parameter"]} | old)


def supplement_preset(v):
    """The configurator gets a preset that leads back to the original."""
    if not present(v):
        return
    try:
        k = configurator.load(v.design, v.data("spec.json"))
    except ValueError:   # edited manually and faulty, the configurator shows this itself
        return
    if all(x.name != "Original" for x in k.presets):
        fields = {f.parameter for g in k.groups for f in g.fields}
        k.presets.insert(0, configurator.Preset(name="Original", values={n: w for n, w in _lies(v, "values.json").items() if n in fields}))
        configurator.file(v.design).write_text(configurator.as_text(k), encoding="utf-8")


# ---------------------------------------------------------------- Comparison
def item_rows(v) -> list[dict]:
    return [p for p in (v.data("measurement.json") or {}).get("checks", []) if p.get("original")]


def exception(v, part: str, mm: float | None, cause: str) -> Version:
    """New version in which a deviation is permitted. part "*" ends the comparison, mm None withdraws the exception."""
    from .versions import create_version
    if part != "*" and part not in {p.get("reference", "") for p in item_rows(v)}:
        raise ValueError("This part does not exist in the comparison.")
    if mm is not None and not cause.strip():
        raise ValueError("Please give a short reason why the deviation is acceptable.")
    if mm is not None and not 0 <= mm <= 1000:
        raise ValueError("The permitted deviation must be between 0 and 1000 mm.")
    all_items = _lies(v, "exceptions.json")
    all_items.pop(part, None)
    if mm is not None:
        all_items[part] = {"mm": mm, "cause": cause.strip()[:200]}
    text = "Comparison with the original ended" if part == "*" and mm is not None else f"Deviation from the original at {part or 'the design'} " + (f"up to {mm:g} mm permitted" if mm is not None else "no longer permitted")
    n = create_version(v.design, text + (f": {cause.strip()}" if mm is not None else ""), v, only_parameter=True)
    _write(folder(n), "exceptions.json", all_items)
    return n


# ---------------------------------------------------------------- Tasks for the agents
def order_analysis(v) -> str:
    return f"""A finished design is to become adjustable. The user has uploaded STEP and DXF and wants:

{v.instruction}

The design is fixed, you do not redesign it. /original/findings.md contains everything the app measured on the files: every part with position, outline,
holes and radii, plus dimensions and texts of the drawings. Read this file completely, but not the STEP and DXF files themselves.
Your task is the parametrisation:
- Separate driving dimensions from derived ones. Driving is what the user names or what one would order such a part by. Everything else follows from it: if one dimension fits
  another (slot equals sheet thickness plus clearance, hole spacing equals width minus margin), write down the formula with the numbers of the original. What the files do not
  reveal is an assumption and goes under assumptions. This includes which dimensions grow along when something changes and which stay fixed.
- value of every parameter is exactly the dimension of the original. Set limits so that the part remains buildable.
- The three variants are three ways of parametrising, not three designs.
- components: one for every different part in the findings, in the same order. The coordinate system is that of the STEP file.
- Material and mass are often given in the title block, the density follows from mass and volume. If they are missing, this is an assumption.
- Loads are not in the files. Do not state them as facts. Without information from the user there is no strength verification, and that goes under notes.
- The app itself checks that the model equals the original. You do not need a requirement for that."""


def order_code(v) -> str:
    return """Write the complete build123d code for the specification in /spec.json. It is a rebuild: with the values from spec.json the model must match the uploaded
STEP file exactly, same position, same faces. All dimensions are in /original/findings.md, look them up there and not in the STEP and DXF files. Components in
the order of the findings, coordinates as given there.
A dimension that depends on no parameter is a named constant with a comment at the top of the code. Derive relationships as formulas and write the original value after them.
quick_build compares every part with the original (rows O-...): it names the largest deviation in mm and where it occurs. Work your way along until all are
met, then finally model_build with the parameter test. If a part cannot be matched exactly, such as a free-form surface or a thread, build it as closely as possible
and state the deviation. Only the user can permit it."""


def note(v) -> str:
    """Addition for later changes."""
    if not present(v) or first(v) or "*" in _lies(v, "exceptions.json"):
        return ""
    return ("\n\nThe design is a rebuild of an uploaded STEP file (/original/findings.md). With the values in /original/values.json the code must still match it "
            "exactly, the app checks this in the rows O-.... New parameters therefore get as value the setting at which nothing changes on the original.")


def with_note(v, order):
    """order is text or, with pictures, a list of contents."""
    if not (addition := note(v)):
        return order
    return order + addition if isinstance(order, str) else [*order, {"type": "text", "text": addition}]
