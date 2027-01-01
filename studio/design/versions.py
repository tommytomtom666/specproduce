"""Versions of a design: creating one with everything it starts from, and removing a whole design."""
import shutil
from pathlib import Path

from django.db import transaction
from django.db.models import Max

from .. import storage
from . import changes, knowledge, rebuild, specs
from ..electronics import controls
from ..engine import parts, postprocessing, toolbox
from ..models import Design, Version
from ..spec import rulebook

TAKEOVER = ("analysis.md", "spec.json", "model.py")
PRESETS = {"3_ventilation_unit": "Ventilation unit with about 310 parts: doors, hinges, "
            "latches, bent parts, FEM and MuJoCo", "4_rope_cross_table": "Table made of panel material: slotted joints, calculations in metrics, cutting plan",
            "6_linear_axis": "Linear axis around uploaded purchased parts: technical data from the parts library, matching hole patterns, swappable articles"}


def create_version(design: Design, instruction: str, predecessor=None, **fields) -> Version:
    with transaction.atomic():
        nr = (design.versions.aggregate(n=Max("number"))["n"] or 0) + 1
        v = Version.objects.create(design=design, number=nr, instruction=instruction, predecessor=predecessor, **fields)
    v.folder.mkdir(parents=True, exist_ok=True)
    if predecessor:
        dest = v.folder if v.only_parameter else v.folder / "previous"
        dest.mkdir(exist_ok=True)
        for name in TAKEOVER:
            if predecessor.has(name):
                shutil.copy2(predecessor.folder / name, dest / name)
        controls.adopt(predecessor.folder, dest)
        postprocessing.adopt(predecessor.folder, v.folder)
        rebuild.adopt(predecessor.folder, v.folder)
    elif v.base_design:
        (v.folder / "previous").mkdir(exist_ok=True)
        for name in TAKEOVER:
            if v.base_design.has(name):
                shutil.copy2(v.base_design.folder / name, v.folder / "previous" / name)
        controls.adopt(v.base_design.folder, v.folder / "previous")
        knowledge.base_design_pass_along(v, v.base_design)
    if not v.only_parameter:
        knowledge.pass_along(v)
        parts.pass_along(v)
        presets_pass_along(v)
        toolbox.pass_along(v, v.base_design, predecessor)
        if v.targeted:
            rulebook.pass_along(v)
    else:   # only new dimensions: same parts, tools and rules as before
        toolbox.adopt(predecessor.folder, v.folder)
        if predecessor.has("parts"):
            shutil.copytree(predecessor.folder / "parts", v.folder / "parts", dirs_exist_ok=True)
        if predecessor.has("rules.json"):
            shutil.copy2(predecessor.folder / "rules.json", v.folder / "rules.json")
    return v


def presets_pass_along(version):
    """Puts good example projects into /presets/ so that the agent sees what a finished result looks like."""
    source, dest, item_rows = Path(__file__).resolve().parents[1] / "example", version.folder / "presets", ["# Example projects", ""]
    for name, was in PRESETS.items():
        (dest / name).mkdir(parents=True, exist_ok=True)
        for file in ("spec.json", "model.py", "image.png"):
            shutil.copy2(source / name / file, dest / name / file)
        item_rows.append(f"- /presets/{name}/: {was}. image.png shows the result, together with spec.json and model.py.")
    (dest / "README.md").write_text("\n".join(item_rows) + "\n", encoding="utf-8")


def discard(design: Design):
    """Removes a design with its folder, its specification and its changes."""
    project, folder, gone = design.project, design.folder, [changes.folder(v) for v in design.versions.exclude(change="")]
    design.delete()   # fails with ProtectedError or RestrictedError as long as production orders or combinations depend on it
    specs.forget(project, folder.name)
    storage.forget(folder)
    for d in (folder, *gone):
        shutil.rmtree(d, ignore_errors=True)
