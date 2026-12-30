"""Configurator: created automatically from the parameters of the specification, can be tailored in configurator.yaml.

The file lies in the design folder and applies to all versions. The app adds missing parameters when reading
and leaves out those that no longer exist. The CAD model sets the outer limits, tighter ones can be set here.
"""
from __future__ import annotations

import math

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .specification import error_text

HEAD = """# Configurator for this design, generated automatically from the parameters.
# Here you define what can be adjusted in the customer view:
#   visible: false     hides a parameter there
#   min, max            tighter limits than in the CAD model
#   step             step size
#   selection: [600, 700] fixed values instead of a slider
# presets: ready-made sets of values that are loaded with one click.
"""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InputField(Strict):
    parameter: str
    label: str
    visible: bool = True
    min: float | None = None
    max: float | None = None
    step: float | None = Field(default=None, gt=0)
    selection: list[float] | None = Field(default=None, min_length=1)


class Group(Strict):
    name: str
    fields: list[InputField]


class Preset(Strict):
    name: str = Field(min_length=1, max_length=60)
    values: dict[str, float]
    article: dict[str, str] = Field(default={}, description="component -> article number, for presets with swapped purchased parts")


class Configurator(Strict):
    title: str
    groups: list[Group]
    presets: list[Preset] = []

    @model_validator(mode="after")
    def unique(self):
        names = [f.parameter for g in self.groups for f in g.fields]
        double = {n for n in names if names.count(n) > 1}
        if double:
            raise ValueError("Duplicate parameters: " + ", ".join(sorted(double)))
        return self


def file(design):
    return design.folder / "configurator.yaml"


NEW = "Newly added"


def is_option(p) -> bool:
    """Something that is either there or not, such as a roof. The configurator shows it as yes or no."""
    return bool(p.get("integer")) and p["min"] == 0 and p["max"] == 1


def step_size(p):
    """Round step size with about 50 steps: 1, 2 or 5 times a power of ten."""
    if p.get("integer"):
        return 1
    x = (p["max"] - p["min"]) / 50
    if x <= 0:
        return 1
    z = 10 ** math.floor(math.log10(x))
    return round(next(f * z for f in (1, 2, 5, 10) if f * z >= x * 0.999), 6)


def from_specification(spec) -> Configurator:
    fields = [InputField(parameter=p["name"], label=p["description"], step=step_size(p)) for p in spec["parameter"] if p["min"] < p["max"]]
    return Configurator(title=spec["designation"], groups=[Group(name="Dimensions", fields=fields)])


def lies(text) -> Configurator:
    try:
        return Configurator.model_validate(yaml.safe_load(text))
    except yaml.YAMLError as e:
        raise ValueError(f"The YAML is not readable: {e}") from e
    except ValidationError as e:
        raise ValueError(error_text(e)) from e


def as_text(k: Configurator):
    data = k.model_dump(exclude_none=True)
    for x in data["presets"]:
        if not x["article"]:
            del x["article"]
    return HEAD + yaml.safe_dump(data, allow_unicode=True, sort_keys=False)


def load(design, spec) -> Configurator:
    new, d = from_specification(spec), file(design)
    if not d.exists():
        return new
    k = lies(d.read_text(encoding="utf-8"))
    all_items = {f.parameter: f for f in new.groups[0].fields}
    for g in k.groups:
        g.fields = [f for f in g.fields if f.parameter in all_items]
    known = {f.parameter for g in k.groups for f in g.fields}
    missing = [f for n, f in all_items.items() if n not in known]
    if missing:
        k.groups.append(Group(name=NEW, fields=missing))
    k.groups = [g for g in k.groups if g.fields]
    return k


def place_an(version):
    """After the first successful build: create the file for customising. An existing one is left untouched."""
    d = file(version.design)
    if not d.exists():
        d.write_text(as_text(from_specification(version.data("spec.json"))), encoding="utf-8")


def limits(input_field, p):
    return max(p["min"], input_field.min if input_field.min is not None else p["min"]), min(p["max"], input_field.max if input_field.max is not None else p["max"])


def view(k: Configurator, spec, values=None, only_visible=False):
    """Ready-made fields for user interface and API: groups with limits, step, unit and current value."""
    param = {p["name"]: p for p in spec["parameter"]}
    groups = []
    for g in k.groups:
        fields = []
        for f in g.fields:
            p = param[f.parameter]
            if only_visible and not f.visible:
                continue
            u, o = limits(f, p)
            fields.append({"name": f.parameter, "label": f.label, "min": u, "max": o, "step": f.step or step_size(p), "unit": p.get("unit", "mm"),
                           "integer": bool(p.get("integer")), "selection": f.selection, "option": is_option(p), "visible": f.visible, "value": (values or {}).get(f.parameter, p["value"])})
        if fields:
            groups.append({"name": g.name, "fields": fields})
    return groups


def adopt(spec, entries, k: Configurator | None = None, only_visible=False):
    """Puts entries (name -> text) into a copy of spec. Returns (spec, [(name, old, new)]) or raises ValueError."""
    from .specification import Specification
    rules = {f.parameter: f for g in k.groups for f in g.fields} if k else {}
    new, changed, error = [], [], []
    for p in spec["parameter"]:
        w, f = p["value"], rules.get(p["name"])
        if p["name"] in entries and not (only_visible and f and not f.visible):
            try:
                w = float(str(entries[p["name"]]).replace(",", "."))
            except ValueError:
                w = math.nan
            u, o = limits(f, p) if f else (p["min"], p["max"])
            if not u <= w <= o:
                error.append(f"{f.label if f else p['description']}: allowed is {u:g} to {o:g} {p.get('unit', 'mm')}")
            elif f and f.selection and w not in f.selection and w != p["value"]:
                error.append(f"{f.label}: allowed are {', '.join(f'{x:g}' for x in f.selection)}")
        if w != p["value"]:
            changed.append((p["name"], p["value"], w))
        new.append(p | {"value": w})
    if error:
        raise ValueError("\n".join(error))
    new = spec | {"parameter": new}
    try:
        Specification.model_validate(new)
    except ValidationError as e:
        raise ValueError(error_text(e)) from e
    return new, changed
