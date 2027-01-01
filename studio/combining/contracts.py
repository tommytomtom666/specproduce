"""Connection types and connections: the only things two projects know about each other.

A connection type is a contract between two sides, one YAML file each: which quantities they agree on, who gives each of them and how the other side is
compared with it. The app brings some along in types/, your own lie in the data folder under connection_types/.
A connection is the place at which a design fulfils such a type: connections.yaml in the design folder. It says where the place is, which value the design
states for every quantity and which of its own parameters follow the other side. Neither side names the other project, so every project that
offers the matching side can take its place.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated, Literal

import yaml
from django.conf import settings
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, model_validator

from ..cad import rules as core
from ..spec.specification import AUTO_METRICS, AUTO_PREFIXES, error_text

OWN = Path(__file__).parent / "types"
NAME = r"^[a-z][a-z0-9_]*$"
SYMBOL = {"==": "=", ">=": "≥", "<=": "≤"}
HEAD = """# Connections of this design: where other projects can be attached. Edit it in the app under "Connections".
# type, side:  connection type and the side this design takes
# at:          the point of the connection in the coordinates of the model, numbers or formulas
# turn:        rotation of its axes about x, y and z in degrees, usually 0
# states:      what this design states for the quantities of the type, formulas of parameters, main dimensions and metrics
# follows:     own parameter: formula of the quantities the other side gives, set as soon as something is connected
# sets:        own parameter: fixed value as soon as something is connected
"""


def _value(x):
    if isinstance(x, str):
        try:
            return float(x.strip().replace(",", "."))
        except ValueError:
            return x.strip()
    return x


Value = Annotated[float | str, BeforeValidator(_value)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Quantity(Strict):
    name: str = Field(pattern=NAME)
    label: str = Field(min_length=2, max_length=80)
    unit: str = Field(default="mm", max_length=12)
    given_by: str
    op: Literal["==", ">=", "<="] = Field(default="==", description="What the other side states, compared with the given value")
    tolerance: float = Field(default=0, ge=0)
    optional: bool = False


class Type(Strict):
    name: str = Field(min_length=3, max_length=80)
    purpose: str = Field(default="", max_length=300)
    sides: dict[str, str] = Field(min_length=2, max_length=2)
    quantities: list[Quantity] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent(self):
        names = [q.name for q in self.quantities]
        if double := {n for n in names if names.count(n) > 1}:
            raise ValueError(f"Duplicate quantity: {', '.join(sorted(double))}")
        if wrong := [q.name for q in self.quantities if q.given_by not in self.sides]:
            raise ValueError(f"given_by must be one of the two sides: {', '.join(wrong)}")
        return self

    def other(self, side):
        return next(s for s in self.sides if s != side)


class Connection(Strict):
    name: str = Field(pattern=NAME, max_length=40)
    label: str = Field(min_length=2, max_length=80)
    type: str
    side: str
    at: list[Value] = Field(default=[0.0, 0.0, 0.0], min_length=3, max_length=3)
    turn: list[Value] = Field(default=[0.0, 0.0, 0.0], min_length=3, max_length=3)
    states: dict[str, Value] = {}
    follows: dict[str, Value] = {}
    sets: dict[str, float] = {}


class Connections(Strict):
    connections: list[Connection] = []

    @model_validator(mode="after")
    def unique(self):
        names = [c.name for c in self.connections]
        if double := {n for n in names if names.count(n) > 1}:
            raise ValueError(f"Duplicate connection: {', '.join(sorted(double))}")
        return self


def _read(model, text):
    try:
        return model.model_validate(yaml.safe_load(text) or {})
    except yaml.YAMLError as e:
        raise ValueError(f"The YAML is not readable: {e}") from e
    except ValidationError as e:
        raise ValueError(error_text(e).replace("Value error, ", "")) from e


# ---------------------------------------------------------------- Connection types
def type_folder() -> Path:
    return settings.DATA_DIR / "connection_types"


def types() -> dict[str, Type]:
    """{id: type}. A faulty file of your own is left out, its page says why."""
    out = {}
    for d in [*sorted(OWN.glob("*.yaml")), *sorted(type_folder().glob("*.yaml"))]:
        try:
            out.setdefault(d.stem, _read(Type, d.read_text(encoding="utf-8")))
        except ValueError:
            continue
    return out


def store_type(key, text):
    """A connection type of your own. What is already in use may not change its meaning, so the app refuses to overwrite one."""
    if not re.fullmatch(NAME, key or ""):
        raise ValueError("The short name may only contain lowercase letters, digits and _ and must start with a letter")
    if key in types():
        raise ValueError(f"The connection type {key} already exists. Please choose another short name")
    _read(Type, text)
    type_folder().mkdir(parents=True, exist_ok=True)
    (type_folder() / f"{key}.yaml").write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- Connections of a design
def file(design) -> Path:
    return design.folder / "connections.yaml"


def text_of(design) -> str:
    return file(design).read_text(encoding="utf-8") if file(design).exists() else ""


def read(text) -> list[Connection]:
    return _read(Connections, text).connections


def load(design) -> list[Connection]:
    return read(text_of(design))


def as_text(connections) -> str:
    rows = [{k: w for k, w in c.model_dump().items() if w not in ({}, [0, 0, 0]) or k == "at"} for c in connections]
    return HEAD + yaml.safe_dump({"connections": rows}, allow_unicode=True, sort_keys=False, width=140)


def check(connections, spec, metrics) -> list[str]:
    """Does every connection state what its type asks for, in quantities this design knows?"""
    known_types, f = types(), []
    parameter = {p["name"]: p for p in spec["parameter"]}
    known = set(parameter) | {d["name"] for d in spec.get("main_dimensions") or []} | set(metrics) | AUTO_METRICS
    for c in connections:
        t = known_types.get(c.type)
        if not t:
            f.append(f"{c.label}: the connection type {c.type} does not exist")
            continue
        if c.side not in t.sides:
            f.append(f"{c.label}: the side must be {' or '.join(t.sides)}")
            continue
        names = {q.name: q for q in t.quantities}
        given = {n for n, q in names.items() if q.given_by != c.side}
        if missing := [q.label for q in t.quantities if not q.optional and q.name not in c.states]:
            f.append(f"{c.label}: no value for {', '.join(missing)}")
        if foreign := sorted(set(c.states) - set(names)):
            f.append(f"{c.label}: the connection type does not know {', '.join(foreign)}")
        for what, formula, allowed in [*((f"{c.label}, place", x, known) for x in (*c.at, *c.turn)), *((f"{c.label}, {n}", x, known) for n, x in c.states.items()),
                                       *((f"{c.label}, {n}", x, given) for n, x in c.follows.items())]:
            try:
                unknown = sorted(n for n in (core.names(formula) if isinstance(formula, str) else ()) if n not in allowed and not (allowed is known and n.startswith(AUTO_PREFIXES)))
            except ValueError as e:
                f.append(f"{what}: {e}")
                continue
            if unknown:
                f.append(f"{what}: {', '.join(unknown)} is not known here")
        for n in [*c.follows, *c.sets]:
            if n not in parameter:
                f.append(f"{c.label}: {n} is not a parameter of this design")
            elif n in c.sets and not parameter[n]["min"] <= c.sets[n] <= parameter[n]["max"]:
                f.append(f"{c.label}: {n} can only be set to {parameter[n]['min']:g} to {parameter[n]['max']:g}")
    return f


def evaluate(formula, values) -> float | None:
    """None if a quantity in it is only known after the build."""
    try:
        return float(core.calculate(formula, values))
    except core.Unknown:
        return None


def compare(q: Quantity, given, stated) -> bool:
    return {"==": abs(stated - given) <= q.tolerance + 1e-6, ">=": stated >= given - q.tolerance - 1e-6, "<=": stated <= given + q.tolerance + 1e-6}[q.op]


def from_form(entries, old: Connection | None = None) -> Connection:
    """The form on the page "Connections". Empty fields are left out."""
    kind = entries.get("type", "")
    t = types().get(kind)
    if not t:
        raise ValueError(f"The connection type {kind or '?'} does not exist")
    get = lambda n: entries.get(n, "").strip()  # noqa: E731
    table = lambda prefix: {get(f"{prefix}-name-{i}"): get(f"{prefix}-value-{i}") for i in range(12) if get(f"{prefix}-name-{i}") and get(f"{prefix}-value-{i}")}  # noqa: E731
    try:
        return Connection.model_validate({"name": get("name"), "label": get("label"), "type": kind, "side": get("side"), "at": [get(f"at-{a}") or 0 for a in "xyz"], "turn": [get(f"turn-{a}") or 0 for a in "xyz"],
                                          "states": {q.name: get(f"states-{q.name}") for q in t.quantities if get(f"states-{q.name}")}, "follows": table("follows"), "sets": table("sets")})
    except ValidationError as e:
        raise ValueError(error_text(e)) from e
