"""Manual changes to a finished version.

hand.json   holes, cut-outs and externally edited parts. The list moves along to every later version, cad/manual_work.py applies it after build(p).
documents.json  drawings someone has replaced with their own. This applies only to this one version, the original lies in original/.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from .. import storage
from . import parts
from ..spec.specification import error_text

DOCUMENT = re.compile(r"(?:drawing(?:_K\d\d|_inner|_section)?|flat_pattern_K\d\d(?:_laser)?|laser(?:_K\d\d)?)\.(?:dxf|pdf)")


class Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: Literal["min", "centre", "max"]
    mm: float = Field(ge=-20000, le=20000)


class _Basis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^H\d{1,3}$")
    part: str = Field(pattern=r"^(K\d\d)?$")
    remark: str = Field(default="", max_length=120)


class _Section(_Basis):
    instance: int = Field(default=1, ge=1, le=9999)
    area: Literal["+x", "-x", "+y", "-y", "+z", "-z"]
    u: Anchor
    v: Anchor
    through: Literal["wall", "everything", "depth"] = "wall"
    depth: float | None = Field(default=None, gt=0, le=5000)
    depth_from: float = 0
    edge: float | None = Field(default=None, ge=0, le=1000, description="Least distance to every edge, set by the publisher of a configurator")

    @model_validator(mode="after")
    def _depth(self):
        if self.through == "depth" and not self.depth:
            raise ValueError("Please enter a depth in mm.")
        return self


class Hole(_Section):
    kind: Literal["hole"]
    d: float = Field(gt=0, le=5000)


class Cutout(_Section):
    kind: Literal["cutout"]
    b: float = Field(gt=0, le=20000)
    h: float = Field(gt=0, le=20000)


class File(_Basis):
    kind: Literal["file"]
    file: str = Field(pattern=r"^[A-Za-z0-9_]+\.step$")
    state: dict


LISTING = TypeAdapter(Annotated[list[Annotated[Hole | Cutout | File, Field(discriminator="kind")]], Field(max_length=200)])


def listing(v) -> list[dict]:
    return v.data("hand.json") or []


def lies(v, text) -> list[dict]:
    """Checks the list from the browser. File entries must already belong to this version."""
    try:
        new = [x.model_dump(mode="json", exclude_none=True) for x in LISTING.validate_json(text or "[]")]
    except ValidationError as e:
        raise ValueError(error_text(e)) from e
    if len({x["id"] for x in new}) != len(new):
        raise ValueError("Two changes have the same number.")
    old = {x["id"]: x for x in listing(v) if x["kind"] == "file"}
    if any(x["kind"] == "file" and old.get(x["id"]) != x for x in new):
        raise ValueError("An edited file does not belong to this version.")
    return new


def write(folder, records):
    (folder / "hand.json").write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")


def adopt(start, to):
    """Manual changes move along to the next version."""
    if (start / "hand.json").exists():
        shutil.copy2(start / "hand.json", to / "hand.json")
    if (start / "hand").is_dir():
        shutil.copytree(start / "hand", to / "hand", dirs_exist_ok=True)


def text(a):
    """Row of the order page: what, where and what for."""
    return short(a) + (f", {a['remark']}" if a.get("remark") else "")


def short(a):
    m = {"hole": lambda: f"Hole Ø {a['d']:g} mm", "cutout": lambda: f"Cut-out {a['b']:g} × {a['h']:g} mm", "file": lambda: "File from Inventor"}
    return (m[a["kind"]]() + (f" in {a['part']}" if a["part"] else ""))


def file_record(v, records, part, step, remark) -> tuple[dict, bytes]:
    """Checks an externally edited STEP file against the part it is to replace."""
    state = (v.data("identifiers.json") or {}).get(part)
    if not state:
        raise ValueError("The reference state for this part is missing. Please rebuild the version once.")
    with parts.surveying(step, part or "Design") as probe:
        g = json.loads((probe / "geometry.json").read_text(encoding="utf-8"))
    lo, hi = state["min"], state["max"]
    offset_ = max(abs(g["min"][i] + g["envelope"][i] / 2 - (lo[i] + hi[i]) / 2) for i in range(3))
    if offset_ > 0.5 * max(b - a for a, b in zip(lo, hi)):
        raise ValueError(f"In the file the part lies {offset_:.0f} mm away from its place. Please keep the origin of the downloaded STEP file in Inventor.")
    nr = f"H{max([int(x['id'][1:]) for x in records] or [0]) + 1}"
    return {"id": nr, "kind": "file", "part": part, "file": f"{nr}_{part or 'design'}.step", "state": state, "remark": remark[:120]}, step


# ---------------------------------------------------------------- Replacing drawings
def replaced_documents(v) -> dict:
    return v.data("documents.json") or {}


def replaceable(v) -> list[str]:
    out = {n for n in storage.names(v.folder) if DOCUMENT.fullmatch(n)}
    for k, d in (v.data("production.json") or {}).items():   # Sheet metal from Inventor brings its own blank
        if d.get("external_edited"):
            out |= {f"flat_pattern_{k}.pdf", f"flat_pattern_{k}_laser.dxf"}
    return sorted(out)


def replace_document(v, name, content, remark):
    if v.orders.exists():
        raise ValueError("This version has already been released for production. Please make the change to a new version.")
    if name not in replaceable(v):
        raise ValueError("This file does not exist in the version.")
    if name.endswith(".pdf") and not content.startswith(b"%PDF-"):
        raise ValueError("This is not a PDF file.")
    if name.endswith(".dxf") and not (b"SECTION" in content[:4000] or content.startswith(b"AutoCAD Binary DXF")):
        raise ValueError("This is not a DXF file. Please save DWG as DXF first.")
    storage.fetch(v.folder, name)
    original = v.folder / "original"
    original.mkdir(exist_ok=True)
    if (v.folder / name).exists() and not (original / name).exists():
        shutil.copy2(v.folder / name, original / name)
    (v.folder / name).write_bytes(content)
    d = replaced_documents(v) | {name: {"duration": datetime.now(timezone.utc).isoformat(timespec="seconds"), "remark": remark[:200]}}
    (v.folder / "documents.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def document_spot(v, name):
    if v.orders.exists():
        raise ValueError("This version has already been released for production.")
    d = replaced_documents(v)
    if d.pop(name, None) is None:
        return
    old = v.folder / "original" / name
    shutil.move(old, v.folder / name) if old.exists() else (v.folder / name).unlink(missing_ok=True)
    (v.folder / "documents.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
