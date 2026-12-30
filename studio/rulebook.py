"""Rulebook of a project: rulebook.yaml in the project folder. "If the table length is above 1500 mm, then at least one centre support."

The configurator sets parameters accordingly, without a language model. The agents get the same rules as rules.json, and the CAD process
checks them on the finished model. The calculation everywhere uses cad/rules.py.
rules.json in the version: {"rules": [...], "wish": {parameter: value}}. wish is what would be set without the rulebook. This is how
the centre support disappears again when the table gets shorter.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, model_validator

from . import configurator
from .cad import rules as core
from .specification import AUTO_METRICS, AUTO_PREFIXES, error_text
from .wording import say

HEAD = """# Rulebook of the project. Easier to maintain in the app under "Rulebook", where your own comments in this file get lost.
# when:   all conditions must apply, empty means always. op is >, >=, <, <= or ==
# then:   >=, <= or ==. The configurator sets parameters, metrics are checked on the finished model.
# value:   number or formula, such as round_up(length / 900)
# design: title of the design, if empty the rule applies to all designs of the project
# assumption: true as long as the limit has not been confirmed
"""
NAME = re.compile(r"[a-z][a-z0-9_]*")


def _op(x):
    return "==" if x == "=" else x


def _value(x):
    """Number from the form, also with a comma, otherwise a formula."""
    if isinstance(x, str):
        x = x.strip()
        try:
            return float(x.replace(",", "."))
        except ValueError:
            return x
    return x


Value = Annotated[float | str, BeforeValidator(_value)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Comparison(Strict):
    quantity: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    value: Value

    @model_validator(mode="after")
    def formula(self):
        if isinstance(self.value, str):
            if not self.value:
                raise ValueError(f"For {self.quantity} the value is missing")
            core.names(self.value)
        elif not abs(self.value) < 1e12:
            raise ValueError(f"{self.quantity}: not a valid number")
        return self


class Condition(Comparison):
    op: Annotated[Literal[">", ">=", "<", "<=", "=="], BeforeValidator(_op)]


class Sequence(Comparison):
    op: Annotated[Literal[">=", "<=", "=="], BeforeValidator(_op)]


class Rule(Strict):
    id: str = Field(pattern=r"^RB-\d{2,3}$")
    name: str = Field(min_length=3, max_length=80)
    text: str = Field(default="", max_length=1000)
    design: str = ""
    when: list[Condition] = []
    then: list[Sequence] = []
    reason: str = Field(default="", max_length=1000)
    assumption: bool = False
    active: bool = True

    @model_validator(mode="after")
    def content(self):
        if not self.then and not self.text.strip():
            raise ValueError(f"{self.id}: it does not say what should then apply. Either enter a consequence or describe the rule in words")
        return self


class Rulebook(Strict):
    rules: list[Rule] = []

    @model_validator(mode="after")
    def unique(self):
        ids = [r.id for r in self.rules]
        if double := {i for i in ids if ids.count(i) > 1}:
            raise ValueError("Duplicate number: " + ", ".join(sorted(double)))
        return self

    def following(self):
        return f"RB-{max((int(r.id[3:]) for r in self.rules), default=0) + 1:02d}"


# ---------------------------------------------------------------- File
def file(project):
    return project.folder / "rulebook.yaml"


def lies(text) -> Rulebook:
    try:
        return Rulebook.model_validate(yaml.safe_load(text) or {})
    except yaml.YAMLError as e:
        raise ValueError(f"The YAML is not readable: {e}") from e
    except ValidationError as e:
        raise ValueError(error_text(e).replace("Value error, ", "")) from e


def as_text(book: Rulebook):
    return HEAD + yaml.safe_dump(book.model_dump(), allow_unicode=True, sort_keys=False, width=140)


def load(project) -> Rulebook:
    d = file(project)
    if not d.exists():
        return Rulebook()
    try:
        return lies(d.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"The rulebook is faulty:\n{e}") from e


def save(project, book: Rulebook):
    file(project).write_text(as_text(book), encoding="utf-8")


def for_(design) -> list[dict]:
    """Enabled rules of this design in the form that the CAD process also reads."""
    return [r.model_dump() for r in load(design.project).rules if r.active and r.design in ("", design.title)]


# ---------------------------------------------------------------- State of a version
def state(v) -> dict:
    return v.data("rules.json") or {"rules": [], "wish": {}}


def write(folder, rules, wish=None):
    (folder / "rules.json").write_text(json.dumps({"rules": rules, "wish": wish or {}}, ensure_ascii=False, indent=1), encoding="utf-8")


def pass_along(v):
    """Put today's state of the rules into the version before the agent starts."""
    write(v.folder, for_(v.design))


def with_wish(v):
    """spec.json with the values that would be set without the rulebook. Basis for the fields of the configurator."""
    spec, wish = v.data("spec.json"), state(v)["wish"]
    return spec | {"parameter": [p | {"value": wish.get(p["name"], p["value"])} for p in spec["parameter"]]}


@dataclass
class Result:
    spec: dict          # with the values according to the rulebook
    changed: list     # [(name, old, new)] compared with the version
    rules: list
    wish: dict        # Input for the parameters changed by a rule
    in_force: list       # applicable rules with a condition or with an effect, for display
    new_ruled: bool  # the rulebook has changed since the version

    @property
    def unchanged(self):
        return not self.changed and not self.new_ruled

    def instruction(self):
        t = ", ".join(f"{n} {a:g} → {w:g}" + (" (rulebook)" if n in self.wish else "") for n, a, w in self.changed)
        return f"Dimensions: {t}" if t else "Rebuilt with the current rulebook"


def new_dimensions(v, entries, only_visible=False, k=None, rules=None) -> Result:
    """Check inputs and apply today's rulebook. Raises ValueError with a message for the user. A published configurator brings its own fields and rules."""
    k = k or configurator.load(v.design, v.data("spec.json"))
    spec, _ = configurator.adopt(with_wish(v), entries, k, only_visible)
    rules = for_(v.design) if rules is None else rules
    wish = {p["name"]: p["value"] for p in spec["parameter"]}
    values, active = core.solve(rules, wish, spec["parameter"], {f.parameter: f.selection for g in k.groups for f in g.fields if f.selection})
    so_far = {p["name"]: p["value"] for p in v.data("spec.json")["parameter"]}
    labels = {f.parameter: f.label for g in k.groups for f in g.fields}
    param, in_force = {p["name"]: p for p in spec["parameter"]}, []
    for r in active:
        effect = [{"label": labels.get(n, n), "start": wish[n], "onto": values[n], "unit": param[n].get("unit", "mm")}
                   for n in dict.fromkeys(f["quantity"] for f in r["then"]) if n in values and values[n] != wish[n]]
        if r["when"] or effect:
            in_force.append(r | {"effect": effect})
    return Result(spec | {"parameter": [p | {"value": values[p["name"]]} for p in spec["parameter"]]},
                    [(n, so_far[n], w) for n, w in values.items() if w != so_far[n]], rules, {n: w for n, w in wish.items() if values[n] != w},
                    in_force, state(v)["rules"] != rules)


def field_notes(res: Result | None, fields, customer=False) -> list[dict]:
    """For each field of the configurator, what the rulebook makes of it. text is empty if the input applies."""
    values = {p["name"]: p["value"] for p in res.spec["parameter"]} if res else {}
    out = []
    for f in fields:
        text = ""
        if res and f["name"] in res.wish:
            culprit = ", ".join(r["id"] for r in res.in_force if any(x["quantity"] == f["name"] for x in r["then"]))
            text = f"Will be built as {core.num(values[f['name']])} {f['unit']}".strip() + ("" if customer else f", rulebook {culprit}")
        out.append({"name": f["name"], "text": text})
    return out


# ---------------------------------------------------------------- Check for the agents
def check_specification(rules, spec) -> tuple[list[str], list[str]]:
    """(errors, notes): does the specification comply with the rulebook, and does it know the quantities the rules refer to?"""
    values = {p["name"]: p["value"] for p in spec["parameter"]}
    measurable = {a["check_spec"]["metric"] for a in spec["requirements"] if a.get("check_spec")} | AUTO_METRICS
    error, notes = [], []
    for r in rules:
        knows = lambda n: n in values or n in measurable or n.startswith(AUTO_PREFIXES)  # noqa: E731
        if foreign := sorted(n for n in _sizes(r) if not knows(n)):
            text = f"Rulebook {r['id']} {r['name']}: {', '.join(foreign)} exists neither as a parameter nor as a checked metric. If the rule concerns this design, use exactly these names"
            (error if r["design"] else notes).append(text)
        elif not r["then"]:
            notes.append(f"Rulebook {r['id']} applies in words: {r['text']}")
    parameter = [p for p in spec["parameter"]]
    try:
        target, _ = core.solve(rules, values, parameter)
        error += [f"Rulebook: parameter {n} has the value {values[n]:g}, according to the rules it must be {w:g}" for n, w in target.items() if w != values[n]]
    except core.Contradiction as e:
        error.append(f"Rulebook: {e}")
    return error, notes


def _sizes(r):
    return {n for v in r["when"] + r["then"] for n in {v["quantity"], *(core.names(v["value"]) if isinstance(v["value"], str) else ())}}


# ---------------------------------------------------------------- Display
def sizes(project) -> dict[str, str]:
    """name -> meaning of all parameters and measured metrics in the project, as suggestions for the form."""
    param, ident = {}, {}
    for b in project.designs.all():
        if v := b.built:
            for p in v.data("spec.json")["parameter"]:
                param.setdefault(p["name"], f"{p['description']}" + (f", {p.get('unit', 'mm')}" if p.get("unit", "mm") else ""))
            for k, w in v.data("measurement.json")["metrics"].items():
                if isinstance(w, (int, float)) and k not in param:
                    ident.setdefault(k, f"measured or calculated on the model, most recently {core.num(w)}")
    return param | dict(sorted(ident.items()))


FOLLOW_WORDS = {">=": "at least", "<=": "at most", "==": "exactly"}
WORDS = {">": "above", ">=": "from", "<": "below", "<=": "up to", "==": "equal to"}


def readable(v, meaning, sequence=False):
    """A comparison in words: table length above 1500."""
    b = meaning.get(v["quantity"], "")
    if not b or "measured" in b:   # metric without its own description
        name, unit = v["quantity"].replace("_", " "), ""
    else:
        name, unit = re.split(r"[:(,]", b)[0].strip(), b.rpartition(", ")[2] if b.endswith((", mm", ", kg", ", °", ", degrees")) else ""
    word = say(FOLLOW_WORDS[v["op"]] if sequence else WORDS[v["op"]])
    return f"{say(name)} {word} {v['value'] if isinstance(v['value'], str) else f"{core.num(v['value'])} {unit}"}".strip()


def raw(post, number) -> dict:
    """Fields of the form, unchecked. Empty rows do not count."""
    def item_rows(kind):
        columns = [post.getlist(f"{kind}_{s}") for s in ("quantity", "op", "value")]
        return [dict(zip(("quantity", "op", "value"), (x.strip() for x in z))) for z in zip(*columns) if z[0].strip() or z[2].strip()]
    return {"id": number, "when": item_rows("when"), "then": item_rows("then"), "design": post.get("design", ""), "assumption": "assumption" in post, "active": "active" in post,
            **{k: post.get(k, "").strip() for k in ("name", "text", "reason")}}


def from_form(post, number) -> Rule:
    try:
        return Rule(**raw(post, number))
    except ValidationError as e:
        raise ValueError(error_text(e).replace("Value error, ", "")) from e
