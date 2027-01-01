"""Rulebook of a project: rulebook.yaml in the project folder. "If the table length is above 1500 mm, then at least one centre support."

The configurator sets parameters accordingly, without a language model. The agents get the same rules as rules.json, and the CAD process
checks them on the finished model. The calculation everywhere uses cad/rules.py.
rules.json in the version: {"rules": [...], "wish": {parameter: value}}. wish is what would be set without the rulebook. This is how
the centre support disappears again when the table gets shorter.
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from typing import Annotated, Literal

import yaml
from django.utils.formats import number_format
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, model_serializer, model_validator

from . import configurator
from ..cad import blocks
from ..cad import rules as core
from .specification import AUTO_METRICS, AUTO_PREFIXES, choice_name, error_text, is_option
from ..wording import say

HEAD = """# Rulebook of the project. Easier to maintain in the app under "Rulebook", where your own comments in this file get lost.
# when:   all conditions must apply, empty means always. op is >, >=, <, <= or ==
# then:   >=, <= or ==. The configurator sets parameters, metrics are checked on the finished model.
# value:   number or formula, such as round_up(length / 900)
# forbid: true means the combination under when is not offered, text tells the user why
# hide:   parameters the configurator does not show while the conditions apply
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
    forbid: bool = Field(default=False, description="The combination under when is not offered at all. text tells the user why")
    hide: list[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]] = Field(default=[], description="Parameters whose fields the configurator does not show while the conditions apply")
    reason: str = Field(default="", max_length=1000)
    assumption: bool = False
    active: bool = True

    @model_validator(mode="after")
    def content(self):
        if self.forbid and not self.when:
            raise ValueError(f"{self.id}: which combination is not offered? A condition is missing")
        if self.forbid and (self.then or self.hide):
            raise ValueError(f"{self.id}: a combination that is not offered cannot set anything as well. Write two rules")
        if not self.then and not self.forbid and not self.hide and not self.text.strip():
            raise ValueError(f"{self.id}: it does not say what should then apply. Either enter a consequence or describe the rule in words")
        return self

    @model_serializer(mode="wrap")
    def short(self, handler):
        """Unused keys are left out, so that rules from before they existed stay the same."""
        return {k: x for k, x in handler(self).items() if k not in ("forbid", "hide") or x}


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
    values, active = core.solve(rules, wish, spec["parameter"], configurator.selections(k, spec))
    so_far = {p["name"]: p["value"] for p in v.data("spec.json")["parameter"]}
    labels = {f.parameter: f.label for g in k.groups for f in g.fields}
    param, in_force = {p["name"]: p for p in spec["parameter"]}, []
    for r in active:
        effect = [{"label": labels.get(n, n), "start": wish[n], "onto": values[n], "unit": param[n].get("unit", "mm"),
                   "start_text": amount(param[n], wish[n]), "onto_text": amount(param[n], values[n])}
                   for n in dict.fromkeys(f["quantity"] for f in r["then"]) if n in values and values[n] != wish[n]]
        if effect or r["when"] and (r["then"] or r.get("text")) and not r.get("hide"):
            in_force.append(r | {"effect": effect})
    return Result(spec | {"parameter": [p | {"value": values[p["name"]]} for p in spec["parameter"]]},
                    [(n, so_far[n], w) for n, w in values.items() if w != so_far[n]], rules, {n: w for n, w in wish.items() if values[n] != w},
                    in_force, state(v)["rules"] != rules)


def choices(v, entries, only_visible=False, k=None, rules=None) -> dict[str, dict]:
    """What the rules leave of every field with these entries: {name: {"hidden": bool, "left": see core.possible}}. Fields without a limit are missing."""
    k = k or configurator.load(v.design, v.data("spec.json"))
    try:
        rules = for_(v.design) if rules is None else rules
        spec, _ = configurator.adopt(with_wish(v), entries, k, only_visible)
    except ValueError:   # the page already says what is wrong with the entries
        return {}
    rules = [*rules, *blocks.hiding(spec)]
    parameter, wish = spec["parameter"], {p["name"]: p["value"] for p in spec["parameter"]}
    selection = configurator.selections(k, spec)
    try:
        values = core.solve(rules, wish, parameter, selection)[0]
    except core.Contradiction:
        values = wish
    hidden, out = {n for r in rules if r.get("hide") and core.applies(r, values) for n in r["hide"]}, {}
    for f in (f for g in configurator.view(k, spec, only_visible=only_visible) for f in g["fields"]):
        left = None if f["name"] in hidden else core.possible(rules, wish, parameter, f, selection)
        if left or f["name"] in hidden:
            out[f["name"]] = {"hidden": f["name"] in hidden, "left": left}
    return out


def amount(p, value) -> str:
    """A value of a parameter as the configurator shows it: 620 mm, Yes, or the name of the choice."""
    if name := choice_name(p, value):
        return say(name)
    if is_option(p):
        return say("Yes") if value else say("No")
    value = round(value, 2)
    text = number_format(int(value) if value == int(value) else value, use_l10n=True)
    return f"{text} {p.get('unit', 'mm')}".strip()


def _left(left, f):
    if "min" in left:
        return f"Now possible: {core.num(left['min'])} to {core.num(left['max'])} {f['unit']}".strip()
    if not left["options"]:
        return "With the other entries nothing is possible here"
    if f["option"] and not f["selection"]:
        return "Now only Yes is possible" if left["options"][0] else "Now only No is possible"
    if f.get("choices"):
        names = {x["value"]: x["name"] for x in f["choices"]}
        return say("Choices now:") + " " + ", ".join(say(names.get(x, core.num(x))) for x in left["options"])
    return f"Choices now: {', '.join(map(core.num, left['options']))} {f['unit']}".strip()


def field_notes(res: Result | None, fields, customer=False, limits=None) -> list[dict]:
    """For each field of the configurator, what the rulebook makes of it. text is empty if the input applies, left if everything can be entered."""
    values = {p["name"]: p["value"] for p in res.spec["parameter"]} if res else {}
    out = []
    for f in fields:
        text = ""
        if res and f["name"] in res.wish:
            culprit = ", ".join(r["id"] for r in res.in_force if any(x["quantity"] == f["name"] for x in r["then"]))
            if f.get("choices") or f["option"]:
                text = f"{say('Will be built as')} {amount(next(p for p in res.spec['parameter'] if p['name'] == f['name']), values[f['name']])}" + ("" if customer else f", {say('rulebook')} {culprit}")
            else:
                text = f"Will be built as {core.num(values[f['name']])} {f['unit']}".strip() + ("" if customer else f", rulebook {culprit}")
        limit = (limits or {}).get(f["name"], {})
        left = limit.get("left")
        out.append({"name": f["name"], "text": text, "hidden": limit.get("hidden", False), "left": _left(left, f) if left else "", "options": left.get("options") if left else None})
    return out


# ---------------------------------------------------------------- Check for the agents
def check_specification(rules, spec) -> tuple[list[str], list[str]]:
    """(errors, notes): does the specification comply with the rulebook, and does it know the quantities the rules refer to?"""
    values = {p["name"]: p["value"] for p in spec["parameter"]}
    measurable = {a["check_spec"]["metric"] for a in spec["requirements"] if a.get("check_spec")} | AUTO_METRICS
    error, notes = [], []
    for r in rules:
        knows = lambda n: n in values or n in measurable or n.startswith(AUTO_PREFIXES)  # noqa: E731
        if foreign := sorted(n for n in quantities(r) if not knows(n)):
            text = f"Rulebook {r['id']} {r['name']}: {', '.join(foreign)} exists neither as a parameter nor as a checked metric. If the rule concerns this design, use exactly these names"
            (error if r["design"] else notes).append(text)
        elif not r["then"] and not r.get("forbid") and not r.get("hide"):
            notes.append(f"Rulebook {r['id']} applies in words: {r['text']}")
    parameter = [p for p in spec["parameter"]]
    try:
        target, _ = core.solve(rules, values, parameter)
        error += [f"Rulebook: parameter {n} has the value {values[n]:g}, according to the rules it must be {w:g}" for n, w in target.items() if w != values[n]]
    except core.Contradiction as e:
        error.append(f"Rulebook: {e}")
    return error, notes


def quantities(r) -> set[str]:
    """All quantities a rule mentions, also in formulas."""
    return set(r.get("hide", ())) | {n for v in r["when"] + r["then"] for n in {v["quantity"], *(core.names(v["value"]) if isinstance(v["value"], str) else ())}}


# ---------------------------------------------------------------- Display
class Meaning(dict):
    """name -> meaning. choices holds the parameters that stand for a selection, so that rules name the choice instead of its number."""
    def __init__(self, *a):
        super().__init__(*a)
        self.choices = {}


def sizes(project) -> dict[str, str]:
    """name -> meaning of all parameters and measured metrics in the project, as suggestions for the form."""
    param, ident, lists = {}, {}, {}
    for b in project.designs.all():
        if v := b.built:
            for p in v.data("spec.json")["parameter"]:
                if p.get("choices") or is_option(p):
                    lists.setdefault(p["name"], p)
                param.setdefault(p["name"], f"{p['description']}" + (f", {p.get('unit', 'mm')}" if p.get("unit", "mm") else ""))
            for k, w in v.data("measurement.json")["metrics"].items():
                if isinstance(w, (int, float)) and k not in param:
                    ident.setdefault(k, f"measured or calculated on the model, most recently {core.num(w)}")
    out = Meaning(param | dict(sorted(ident.items())))
    out.choices = lists
    return out


FOLLOW_WORDS = {">=": "at least", "<=": "at most", "==": "exactly"}
HIDDEN = "hidden"
WORDS = {">": "above", ">=": "from", "<": "below", "<=": "up to", "==": "equal to"}


def consequences(r: dict, meaning) -> list[str]:
    """What follows from a rule, in words."""
    return ([say("This combination is not offered")] if r.get("forbid") else []) + [readable(x, meaning, True) for x in r["then"]] + [f"{quantity_name(n, meaning)} {say('is not shown')}" for n in r.get("hide", ())]


def readable(v, meaning, sequence=False):
    """A comparison in words: table length above 1500 mm."""
    return f"{quantity_name(v['quantity'], meaning)} {limit(v, meaning, sequence)}"


def quantity_name(n, meaning) -> str:
    """table length for length. A metric without a description of its own keeps its name."""
    b = meaning.get(n, "")
    if b and "measured" not in b:
        return say(re.split(r"[:(,]", b)[0].strip())
    name = re.sub(r"^(fem|mbs|calc)_|_(kg|mm|mm2|mm3|n|deg)$", "", n).replace("_", " ")
    return ("FEM: " if n.startswith("fem_") else "") + say(name[:1].upper() + name[1:])


UNITS = {"kg": "kg", "mm": "mm", "mm2": "mm²", "mm3": "mm³", "n": "N", "deg": "°"}


def limit(v, meaning, sequence=False) -> str:
    """The comparison without its quantity: above 1500 mm."""
    b, n = meaning.get(v["quantity"], ""), v["quantity"]
    if (p := getattr(meaning, "choices", {}).get(n)) and not isinstance(v["value"], str):
        names = [amount(p, x) for x in range(int(p["min"]), int(p["max"]) + 1) if core.COMPARISON[v["op"]](x, v["value"])]
        return "= " + f" {say('or')} ".join(names)
    if not b or "measured" in b:
        unit = UNITS.get(n.rpartition("_")[2], "")
    else:
        unit = b.rpartition(", ")[2] if b.endswith((", mm", ", kg", ", °", ", degrees")) else ""
    word = say(FOLLOW_WORDS[v["op"]] if sequence else WORDS[v["op"]])
    if isinstance(v["value"], str):
        return f"{word} " + re.sub(r"[a-z][a-z0-9_]*", lambda m: say(m[0]) if m[0] in core.FUNCTION_LIST else quantity_name(m[0], meaning), v["value"]).replace("*", "×")
    return f"{word} {core.num(v['value'])} {unit}".strip()


def raw(post, number) -> dict:
    """Fields of the form, unchecked. Empty rows do not count."""
    def item_rows(kind):
        columns = [post.getlist(f"{kind}_{s}") for s in ("quantity", "op", "value")]
        return [dict(zip(("quantity", "op", "value"), (x.strip() for x in z))) for z in zip(*columns) if z[0].strip() or z[2].strip()]
    then = item_rows("then")
    return {"id": number, "when": item_rows("when"), "then": [x for x in then if x["op"] != HIDDEN], "hide": [x["quantity"] for x in then if x["op"] == HIDDEN], "forbid": "forbid" in post, "design": post.get("design", ""), "assumption": "assumption" in post, "active": "active" in post,
            **{k: post.get(k, "").strip() for k in ("name", "text", "reason")}}


def from_form(post, number) -> Rule:
    entries = raw(post, number)
    for x in entries["when"] + entries["then"]:
        if re.fullmatch(r"\d{1,3}[.,]\d{3}", x["value"]):
            raise ValueError(f"{x['value']} can be read in two ways. Please write thousands without a separator, such as {re.sub('[.,]', '', x['value'])}, or the decimal number without the last zeros")
    try:
        return Rule(**entries)
    except ValidationError as e:
        raise ValueError("\n".join(_form_error(x, entries) for x in e.errors())) from e


def _form_error(x, entries) -> str:
    """Says which row is meant instead of when.0.quantity."""
    loc, text = x["loc"], x["msg"].removeprefix("Value error, ").removeprefix(f"{entries['id']}: ")
    if loc and loc[0] in ("when", "then") and len(loc) > 1:
        row = entries[loc[0]][loc[1]]
        if loc[-1] == "quantity":
            text = f"{row['quantity']} is not a name of a quantity. Please choose one from the list" if row["quantity"] else f"The quantity for {row['value']} is missing"
        return text
    if loc and loc[0] == "hide":
        return "“Is not shown” needs the name of a field from the list"
    return "The name needs 3 to 80 characters" if loc == ("name",) else text


# ---------------------------------------------------------------- Try a rule out before saving it
SAMPLES = 300


def random_settings(k, spec, n):
    """n sets of entries as a user of the configurator could make them, the same ones every time."""
    rng, fields = random.Random(1), [f for g in configurator.view(k, spec) for f in g["fields"]]
    start = {p["name"]: p["value"] for p in spec["parameter"]}
    for _ in range(n):
        yield start | {f["name"]: rng.choice(f["selection"]) if f["selection"] else rng.randint(int(f["min"]), int(f["max"])) if f["integer"] else rng.uniform(f["min"], f["max"]) for f in fields}


def trial(project, new: Rule) -> list[dict]:
    """What the rule would do in the configurators of the project: with the current settings, with the presets and with random entries. Nothing is built or saved."""
    out = []
    for b in project.designs.all():
        v = b.built
        if not v or new.design not in ("", b.title):
            continue
        spec, before = with_wish(v), [r for r in for_(b) if r["id"] != new.id]
        k, r = configurator.load(b, spec), new.model_dump()
        parameter = spec["parameter"]
        known = {p["name"] for p in parameter}
        metrics = v.data("measurement.json")["metrics"]
        unknown = sorted(n for n in quantities(r) if n not in known and n not in metrics)
        row = {"design": b, "unknown": unknown, "measured": sorted(n for n in quantities(r) if n in metrics and n not in known), "not_parameter": sorted(set(r.get("hide", ())) - known)}
        out.append(row)
        if unknown or row["not_parameter"]:
            continue
        selection = configurator.selections(k, spec)

        def run(rules, wish, parameter=parameter, selection=selection):
            try:
                return *core.solve(rules, wish, parameter, selection), ""
            except core.Contradiction as e:
                return None, [], str(e)

        def compare(wish, before=before, run=run, r=r):
            """applies, changed parameters, message if it is no longer possible. None if it was not possible before either."""
            old = run(before, wish)[0]
            if old is None:
                return None
            values, active, message = run([*before, r], wish)
            return any(x["id"] == r["id"] for x in active), {n: (old[n], values[n]) for n in old if old[n] != values[n]} if values else {}, message
        start, param = {p["name"]: p["value"] for p in parameter}, {p["name"]: p for p in parameter}
        labels = {f.parameter: f.label for g in k.groups for f in g.fields}
        row["now"] = [{"name": name, "applies": x[0], "changes": [{"label": labels.get(n, n), "start": a, "onto": w, "start_text": amount(param[n], a), "onto_text": amount(param[n], w)} for n, (a, w) in x[1].items()], "message": x[2]}
                      for name, wish in [("", start), *((p.name, start | {n: w for n, w in p.values.items() if n in start}) for p in k.presets)] if (x := compare(wish)) and (x[0] or x[2])]
        results = []
        for wish in random_settings(k, spec, SAMPLES):
            if x := compare(wish):
                results.append(x)
        share = lambda test, results=results: round(100 * sum(map(test, results)) / len(results)) if results else 0  # noqa: E731
        row |= {"applies": share(lambda x: bool(x[0] or x[2] and r.get("forbid"))), "changes": share(lambda x: bool(x[1])), "blocked": share(lambda x: bool(x[2])),
                "conflict": "" if r.get("forbid") else next((x[2] for x in results if x[2]), "")}
    return out


# ---------------------------------------------------------------- A sentence becomes a rule
class SuggestedRow(BaseModel):
    quantity: str = Field(description="name of the parameter or metric, exactly as in the list")
    op: Literal[">", ">=", "<", "<=", "=="] = Field(description="in consequences only >=, <= and ==")
    value: str = Field(description="number, or a formula with quantities, + - * /, round_up, round_down, min, max, abs, sqrt")


class RuleSuggestion(BaseModel):
    """Form of the rulebook as the language model fills it in."""
    possible: bool = Field(description="true if one rule with the listed quantities expresses the whole sentence")
    understood: str = Field(description="one or two sentences to the user in their language: what you entered and what you assumed, or what is missing in the model")
    name: str = Field(description="short name of the rule, at most 80 characters")
    text: str = Field(description="the rule in one sentence that a customer understands, in the language of the user")
    when: list[SuggestedRow] = Field(description="all must apply, empty means always")
    then: list[SuggestedRow] = Field(description="limits for parameters or measured metrics")
    forbid: bool = Field(description="true if the combination under when is not to be offered. Then `then` and `hide` stay empty")
    hide: list[str] = Field(description="parameters whose fields make no sense while the conditions apply")
    reason: str = Field(description="reason or source as far as the user gave one, otherwise empty")
    limit_assumed: bool = Field(description="true if you chose a number yourself")

    def entry(self, number, design="") -> dict:
        r = {"id": number, "name": self.name[:80], "text": self.text[:1000], "design": design, "when": [x.model_dump() for x in self.when], "then": [x.model_dump() for x in self.then], "forbid": self.forbid,
             "hide": self.hide, "reason": self.reason[:1000], "assumption": self.limit_assumed, "active": True}
        try:
            return Rule(**r).model_dump()
        except ValidationError as e:
            raise ValueError(error_text(e).replace("Value error, ", "")) from e
