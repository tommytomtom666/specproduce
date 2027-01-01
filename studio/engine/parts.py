"""Parts library of a project: uploaded STEP files with article number, material, purpose and processing.

The source for each part is a Markdown file with YAML header, projects/<project>/parts/<article number>/part.md. It can also be maintained outside the app.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import execution
from ..cad.parts import NUMBER, lies_md
from ..spec.specification import PROCESS, error_text

MAX_BYTES = 60_000_000
DATA_NAME = r"^[a-z][a-z0-9_]{0,39}$"
DIM_NAMES = {"length_x_mm": 0, "width_y_mm": 1, "height_z_mm": 2}   # like the metrics of the check
SCRIPT_CODE = execution.WORKER.with_name("parts.py")


class Details(BaseModel):
    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)
    article_number: str = Field(pattern=f"^{NUMBER.pattern}$")
    designation: str = Field(min_length=1, max_length=80)
    kind: Literal["Made part", "Purchased part"] = "Purchased part"
    material: str = Field(default="", max_length=80)
    density_kg_m3: float | None = Field(default=None, gt=10, lt=25000)
    mass_kg: float | None = Field(default=None, gt=0, description="Manufacturer's figure per piece, takes precedence over density times volume")
    manufacturer: str = Field(default="", max_length=80)
    norm: str = Field(default="", max_length=80)
    purpose: str = Field(default="", max_length=400)
    processing: list[Literal[tuple(PROCESS)]] = Field(default=[], description="Process sequence for made parts")
    assembly_note: str = Field(default="", max_length=600)
    exchange_group: str = Field(default="", max_length=40, description="Articles of the same group can be swapped for each other in the configurator")
    data: dict[Annotated[str, Field(pattern=DATA_NAME)], float | str] = Field(default={}, max_length=60, description="Technical data from the data sheet, name with unit")


class Day(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(description="Lowercase letters, digits and _, with the unit at the end, e.g. hole_spacing_mm")
    value: float | str


class Suggestion(BaseModel):
    """Answer of the language model. Empty means: not known."""
    model_config = ConfigDict(extra="forbid")
    designation: str
    kind: Literal["Made part", "Purchased part"]
    material: str
    density_kg_m3: float | None
    mass_kg: float | None
    manufacturer: str
    norm: str
    purpose: str
    processing: list[Literal[tuple(PROCESS)]]
    assembly_note: str
    data: list[Day] = Field(description="Technical data from the documents")
    uncertain: list[str] = Field(description="Details that are estimated and must be checked, one short sentence each")


class Part:
    def __init__(self, folder: Path):
        self.folder, self.number, self.error = folder, folder.name, None
        raw, self.text = lies_md((folder / "part.md").read_text(encoding="utf-8"))
        try:
            self.a = Details.model_validate({"article_number": self.number} | raw)
        except ValidationError as e:   # edited manually and broken: show it instead of crashing
            self.a, self.error = Details(article_number=self.number, designation=str(raw.get("designation") or self.number)[:80]), error_text(e)

    @property
    def step(self):
        return (self.folder / "model.step").exists()

    @property
    def geometry(self):
        d = self.folder / "geometry.json"
        return json.loads(d.read_text(encoding="utf-8")) if d.exists() else None

    @property
    def deviations(self):
        """Where the technical data does not match the STEP model. Bounding dimensions and diameters (names ending in _d_mm) are compared."""
        if not (g := self.geometry):
            return []
        out = []
        for name, w in self.a.data.items():
            if isinstance(w, str):
                continue
            if name in DIM_NAMES and abs(g["envelope"][DIM_NAMES[name]] - w) > 0.1:
                out.append(f"{name}: according to the data sheet {w:g}, measured on the model {g['envelope'][DIM_NAMES[name]]:g}")
            if name.endswith("_d_mm") and not any(abs(float(d) - w) <= 0.05 for d in g.get("cylinder") or {}):
                out.append(f"{name}: the model has no round face with diameter {w:g}")
        return out

    @property
    def processing_names(self):
        return [PROCESS[v] for v in self.a.processing]


def basis(project):
    return project.folder / "parts"


def all_items(project) -> dict[str, Part]:
    return {d.parent.name: Part(d.parent) for d in sorted(basis(project).glob("*/part.md")) if NUMBER.fullmatch(d.parent.name)}


def find(project, number) -> Part | None:
    d = basis(project) / number
    return Part(d) if NUMBER.fullmatch(number) and (d / "part.md").exists() else None


def as_md(a: Details, text=""):
    head = yaml.safe_dump({k: v for k, v in a.model_dump().items() if v not in ("", None, [], {})}, allow_unicode=True, sort_keys=False)
    return f"---\n{head}---\n\n{text.strip()}\n"


@contextmanager
def surveying(step: bytes, name):
    """Reads a STEP file in its own process and provides the folder with mesh and dimensions. ValueError if it is not readable."""
    if len(step) > MAX_BYTES:
        raise ValueError("The STEP file is larger than 60 MB.")
    if b"ISO-10303-21" not in step[:200]:
        raise ValueError("This is not a STEP file (.step or .stp).")
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / name
        probe.mkdir()
        (probe / "model.step").write_bytes(step)
        try:
            job = subprocess.run([sys.executable, "-I", str(SCRIPT_CODE), str(probe)], cwd=tmp, env=execution.environment(Path(tmp)), capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            raise ValueError("The STEP file could not be read within three minutes.") from None
        if job.returncode or not (probe / "geometry.json").exists():
            raise ValueError("The STEP file is not readable: " + (job.stderr.strip().splitlines() or ["unknown error"])[-1][:300])
        yield probe


def save(project, a: Details, text="", step: bytes | None = None) -> Part:
    """Creates or changes a part. An unreadable STEP file changes nothing."""
    dest = basis(project) / a.article_number
    if step is not None:
        with surveying(step, a.article_number) as probe:
            dest.mkdir(parents=True, exist_ok=True)
            for n in ("model.step", "geometry.json", "scene.bin", "scene.json"):
                shutil.copy2(probe / n, dest / n)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "part.md").write_text(as_md(a, text), encoding="utf-8")
    return Part(dest)


def lies_data(text) -> dict:
    """One value per line, "name: value". Numbers may contain a comma."""
    out = {}
    for z in filter(None, map(str.strip, text.splitlines())):
        name, separator, w = (x.strip() for x in z.partition(":"))
        if not separator or not w:
            raise ValueError(f"Technical data: {z!r} is not readable, please use name: value on each line")
        try:
            out[name] = float(w.replace(",", "."))
        except ValueError:
            out[name] = w
    return out


def data_text(data) -> str:
    return "\n".join(f"{k}: {w:g}" if isinstance(w, float) else f"{k}: {w}" for k, w in data.items())


def from_form(post, guideline=None) -> Details:
    """Form fields over details from an uploaded Markdown file. Empty fields overwrite nothing."""
    d = dict(guideline or {})
    for k in Details.model_fields:
        if k == "kind" and k in d:   # the selection in the form is never empty, the file knows better
            continue
        if k == "processing":
            w = [x for x in post.getlist(k) if x]
        elif k == "data":
            w = lies_data(post.get(k, ""))
        else:
            w = post.get(k, "").strip()
            if k in ("density_kg_m3", "mass_kg"):
                w = w.replace(",", ".")
        if w:
            d[k] = w
        elif guideline is None:
            d.pop(k, None)
    try:
        return Details.model_validate(d)
    except ValidationError as e:
        raise ValueError(error_text(e)) from e


# ---------------------------------------------------------------- Final assembly
def pass_along(version):
    """State of the library into the version folder: the agent reads part.md, the CAD process loads the STEP files from there."""
    if (q := basis(version.design.project)).exists():
        shutil.copytree(q, version.folder / "parts", dirs_exist_ok=True, ignore=shutil.ignore_patterns("scene.*"))


def check(spec, library: dict[str, Part]) -> tuple[list[str], list[str]]:
    """(errors, notes) on the articles the specification refers to."""
    error, notes = [], []
    for k in spec.get("components") or []:
        if not k.get("article"):
            continue
        t = library.get(k["article"])
        if not t:
            error.append(f"{k['id']}: article {k['article']} does not exist in the parts library")
            continue
        if t.error:
            notes.append(f"{k['article']}: faulty details, {t.error}")
        notes += [f"{k['article']}: {x}" for x in t.deviations]
        if t.a.material and t.a.material != k["material"]:
            notes.append(f"{k['id']} {k['name']}: material according to library {t.a.material}, according to specification {k['material']}")
        if t.a.kind != k["kind"]:
            notes.append(f"{k['id']} {k['name']}: according to library {t.a.kind}, according to specification {k['kind']}")
    return error, notes


def swappable(spec, library: dict[str, Part]) -> list[dict]:
    """Components for which the library has alternatives from the same exchange group."""
    out = []
    for k in spec.get("components") or []:
        t = library.get(k.get("article"))
        if t and t.a.exchange_group:
            choice = [x for x in library.values() if x.a.exchange_group == t.a.exchange_group and x.step and not x.error or x is t]
            if len(choice) > 1:
                out.append({"id": k["id"], "name": k["name"], "input_field": f"article-{k['id']}", "article": t, "choice": choice})
    return out


def swap_article(spec, entries, library: dict[str, Part]):
    """Puts article-K07 = <article number> into a copy of spec. Returns (spec, [(component, old, new)]) or raises ValueError."""
    new, changed = {}, []
    for f in swappable(spec, library):
        nr = entries.get(f["input_field"], f["article"].number)
        t = next((x for x in f["choice"] if x.number == nr), None)
        if not t:
            raise ValueError(f"{f['name']}: article {nr} is not available for selection")
        if nr != f["article"].number:
            changed.append((f["id"], f["article"].number, nr))
            new[f["id"]] = {"article": nr, "kind": t.a.kind} | ({"material": t.a.material} if t.a.material else {}) | ({"density_kg_m3": t.a.density_kg_m3} if t.a.density_kg_m3 else {})
    return spec | {"components": [k | new.get(k["id"], {}) for k in spec.get("components") or []]}, changed


def supplement(project, spec, dest: Path):
    """Add swapped-in articles that are not yet in the version folder from the library."""
    for k in spec.get("components") or []:
        if (nr := k.get("article")) and not (dest / "parts" / nr).exists() and (t := find(project, nr)):
            shutil.copytree(t.folder, dest / "parts" / nr, ignore=shutil.ignore_patterns("scene.*"))


def usage(project) -> dict[str, list]:
    """{article number: [(design, component)]} from the latest built versions."""
    out = {}
    for b in project.designs.all():
        if v := b.built:
            for k in (v.data("spec.json") or {}).get("components") or []:
                if k.get("article"):
                    out.setdefault(k["article"], []).append((b, k["id"]))
    return out
