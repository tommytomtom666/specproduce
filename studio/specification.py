"""Schema of the machine-readable specification (spec.json) that stage 1 hands over to stage 2."""
from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .cad import rules

AUTO_METRICS = {"mass_kg", "volume_mm3", "collision_mm3", "length_x_mm", "width_y_mm", "height_z_mm", "solid_count", "sheet_metal_rule_violations"}
AUTO_PREFIXES = ("fem_", "mbs_")   # the app calculates these from fem(p, part) and motion(p, part)


def is_option(p) -> bool:
    """Something that is either there or not, such as a roof. The configurator shows it as yes or no."""
    return bool(p.get("integer")) and p["min"] == 0 and p["max"] == 1


def _untested(spec) -> list[str]:
    cases = [s["when"] for a in spec["requirements"] for s in a.get("scenarios") or []]
    return [p["name"] for p in spec["parameter"] if is_option(p) and not any(w.get(p["name"], p["value"]) != p["value"] for w in cases)]


def untested_options(spec: dict, old: dict | None = None) -> list[str]:
    """Every option has to be switched over in at least one scenario, however it got into the specification. What an older one already lacked does not count."""
    known = set(_untested(old)) if old else set()
    missing = sorted(n for n in _untested(spec) if n not in known)
    return [f"No scenario ever switches {', '.join(missing)}. Every new option needs a requirement with the method scenario"] if missing else []


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CheckSpec(Strict):
    metric: str
    op: Literal["<=", ">=", "=="]
    limit: float
    tolerance: float = Field(default=0.01, ge=0, description="only for ==")


METHODS = {"measurement": "Measurement on the model", "calculation": "Calculation", "fem": "FEM", "mbs": "MuJoCo", "image": "Visual check", "scenario": "Configuration", "trial": "Physical test"}
VIRTUAL = ("measurement", "calculation", "fem", "mbs", "image", "scenario")


class Test(Strict):
    method: Literal[tuple(METHODS)]
    description: str = Field(description="What exactly is checked and when the test has passed, one or two sentences")
    why_not_virtual: str | None = Field(default=None, description="only for trial: why no virtual test is possible")


class Scenario(Strict):
    """One configuration that the app really builds: with these parameters, everything else as set, these checks have to pass."""
    name: str = Field(min_length=3, max_length=90, description="What is configured, such as: Weatherproof with intake on top")
    when: dict[str, float] = Field(min_length=1, description="parameter -> value")
    then: list[CheckSpec] = Field(min_length=1, description="Metrics measured on the model of this configuration, no fem_ or mbs_")


class Requirement(Strict):
    id: str
    text: str
    kind: Literal["F", "M", "W"]
    source: str
    level: Literal["System", "Subassembly", "Part"] = Field(default="System", description="Level in the V-model at which the requirement is tested")
    reference: str | None = Field(default=None, description="B1 for level Subassembly, K03 for level Part, otherwise null")
    test: Test | None = Field(default=None, description="Mandatory")
    check_spec: CheckSpec | None = Field(default=None, description="Mandatory for measurement, calculation, fem and mbs, otherwise null")
    scenarios: list[Scenario] = Field(default=[], description="Only for the method scenario, there mandatory: for what is optional or only exists at certain dimensions")


class SubFunction(Strict):
    id: str
    name: str
    solution: str


class Criterion(Strict):
    name: str
    weight: float = Field(gt=0, le=100)


class Variant(Strict):
    name: str
    description: str
    points: list[float] = Field(description="0 to 4, one per criterion in the same order")


class Parameter(Strict):
    name: str
    value: float
    min: float
    max: float
    unit: str = "mm"
    description: str
    integer: bool = False

    @model_validator(mode="after")
    def limits(self):
        if not re.fullmatch(r"[a-z][a-z0-9_]*", self.name):
            raise ValueError(f"Parameter name {self.name!r}: only lowercase letters, digits and _")
        if not self.min <= self.value <= self.max:
            raise ValueError(f"Parameter {self.name}: min <= value <= max violated")
        if self.integer and any(x != int(x) for x in (self.value, self.min, self.max)):
            raise ValueError(f"Parameter {self.name}: integer expected")
        return self


# Production processes used jointly by specification, machine park and process plan
PROCESS = {"laser_cutting": "Laser cutting", "water_jet_cutting": "Water jet cutting", "bending": "Bending", "sawing": "Sawing",
             "milling": "Milling", "drilling": "Drilling", "turning": "Turning", "welding": "Welding", "riveting": "Riveting", "gluing": "Gluing",
             "stamping_bending": "Stamping and bending", "injection_moulding": "Injection moulding", "printing_3d": "3D printing", "coating": "Coating",
             "provide": "Picking", "assembly": "Assembly", "checking": "Inspection"}


FORMULA = "A number or a formula of parameters and main dimensions with + - * / min max round_up round_down, such as \"height - thickness\""


class MainDimension(Strict):
    """A dimension that several subassemblies have to agree on. The app measures it on the model at every step."""
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", description="Also the name of the metric with which it is measured on the model. Not the name of a parameter")
    value: float | str = Field(description=FORMULA)
    unit: str = "mm"
    description: str = Field(description="From where to where, such as: centre to centre of the two guide shafts")
    used_by: list[str] = Field(min_length=1, description="All subassemblies that depend on it, such as [\"B1\", \"B3\"]. If it changes, exactly these are checked again")
    tolerance: float = Field(default=0.1, ge=0)


class Component(Strict):
    id: str = Field(pattern=r"^K\d{2}$")
    name: str = Field(max_length=40)
    material: str
    density_kg_m3: float = Field(gt=10, lt=25000)
    kind: Literal["Made part", "Purchased part"]
    colour: str | None = Field(default=None, pattern=r"^#[0-9a-f]{6}$", description="Colour in the 3D view, leave empty for automatic")
    transparent: bool = Field(default=False, description="true for glass, multiwall sheets or clear plastic, so that one can look inside in the 3D view")
    optional: bool = Field(default=False, description="true if the component is dropped at some dimensions, such as a centre support only needed above a certain length")
    article: str | None = Field(default=None, description="Article number from the parts library /parts/ if the component comes from there")
    qty: float | str | None = Field(default=None, description="Mandatory for new analyses. Number of pieces. " + FORMULA)
    envelope_mm: list[float | str] | None = Field(default=None, min_length=3, max_length=3, description="Mandatory for new analyses, except with article. Outer dimensions of one "
                                                  "piece in installed position [x, y, z], of the longest if they differ, each a number or formula as with qty")
    process: list[Literal[tuple(PROCESS)]] = Field(default=[], description="Process sequence, only if it does not follow from bent part, flat blank, "
                                                       "profile or turned part, otherwise empty")


class Subassembly(Strict):
    id: str = Field(pattern=r"^B\d{1,2}$")
    name: str = Field(max_length=40)
    task: str
    interfaces: str = Field(description="What it is connected to and on which dimensions, faces or axes")
    components: list[str] = Field(min_length=1, description="K01, K02, ...; every component belongs to exactly one subassembly")


class Specification(Strict):
    designation: str = Field(min_length=2, max_length=60)
    dest: str
    material: str
    density_kg_m3: float = Field(gt=10, lt=25000)
    production: str
    stock: str
    general_tolerance: str = "ISO 2768-mK"
    requirements: list[Requirement] = Field(min_length=3)
    sub_functions: list[SubFunction] = Field(min_length=1)
    scope: Literal["full", "short"] = Field(default="full", description="short only for a short analysis, then criteria and variants stay empty")
    criteria: list[Criterion] = Field(default=[], description="at least three for full")
    variants: list[Variant] = Field(default=[], max_length=3, description="exactly three for full")
    chosen_variant: str = ""
    reason: str
    parameter: list[Parameter] = Field(min_length=1)
    components: list[Component] = Field(default=[], description="only for assemblies, otherwise empty")
    subassemblies: list[Subassembly] = Field(default=[], description="Mandatory as soon as there are components. The order is the development order")
    main_dimensions: list[MainDimension] = Field(default=[], description="Mandatory with several subassemblies: the dimensions at which they meet")
    assumptions: list[str]
    notes: list[str] = []

    @model_validator(mode="after")
    def consistency(self):
        f = []
        if self.scope == "full" and (len(self.criteria) < 3 or len(self.variants) != 3):
            f.append("The full analysis needs at least three criteria and exactly three variants")
        if self.criteria and abs(sum(k.weight for k in self.criteria) - 100) > 0.01:
            f.append("The weights must add up to 100")
        for v in self.variants:
            if len(v.points) != len(self.criteria) or any(not 0 <= x <= 4 for x in v.points):
                f.append(f"Variant {v.name}: one score from 0 to 4 per criterion")
        if self.variants and self.chosen_variant not in [v.name for v in self.variants]:
            f.append("chosen_variant must match the name of a variant exactly")
        for was, names in (("Parameter", [p.name for p in self.parameter]), ("Requirement", [a.id for a in self.requirements]),
                           ("Component", [k.id for k in self.components]), ("Main dimension", [d.name for d in self.main_dimensions]), ("Subassembly", [b.id for b in self.subassemblies])):
            double = {n for n in names if names.count(n) > 1}
            if double:
                f.append(f"{was} duplicated: {', '.join(sorted(double))}")
        if not any(a.check_spec and a.kind in "FM" for a in self.requirements):
            f.append("At least one fixed requirement needs a measurable check")
        f += self._dimensions()
        if f:
            raise ValueError("; ".join(f))
        return self

    def values(self) -> dict[str, float]:
        """Parameters and main dimensions at the nominal size."""
        p = {x.name: x.value for x in self.parameter}
        return p | rules.main_dimensions({"main_dimensions": [d.model_dump() for d in self.main_dimensions]}, p)

    def _dimensions(self) -> list[str]:
        f, groups = [], {b.id for b in self.subassemblies}
        for d in self.main_dimensions:
            if d.name in {p.name for p in self.parameter} | AUTO_METRICS or d.name.startswith((*AUTO_PREFIXES, "calc_")):
                f.append(f"Main dimension {d.name}: the name is already taken by a parameter or a metric of the app")
            if foreign := sorted(set(d.used_by) - groups):
                f.append(f"Main dimension {d.name}: unknown subassembly {', '.join(foreign)}")
        try:
            known = self.values()
        except (ValueError, LookupError) as e:
            return [*f, str(e)]
        for k in self.components:
            for x in [k.qty, *(k.envelope_mm or [])]:
                try:
                    if x is not None and rules.calculate(x, known) < 0:
                        f.append(f"{k.id}: {x!r} is negative")
                except rules.Unknown as e:
                    f.append(f"{k.id}: {x!r} refers to {e}, which is neither a parameter nor a main dimension")
                except ValueError as e:
                    f.append(f"{k.id}: {e}")
        return f

    def interfaces(self) -> list[str]:
        """What a new analysis has to state so that subassemblies fit together and changes can be traced. Older specifications work without."""
        f = []
        if len(self.subassemblies) > 1:
            shared = {b for d in self.main_dimensions if len(set(d.used_by)) > 1 for b in d.used_by}
            if without := [b.id for b in self.subassemblies if b.id not in shared]:
                f.append(f"Subassemblies without a main dimension that they share with another one: {', '.join(without)}. Enter it under main_dimensions")
        if without := [k.id for k in self.components if k.qty is None or not k.envelope_mm and not k.article]:
            f.append(f"Components without qty or envelope_mm: {', '.join(without)}")
        return f

    def utility_values(self) -> list[tuple[str, float]]:
        """Utility value in percent of the ideal variant. Always calculated, never taken from the model."""
        pairs = [(v.name, round(sum(k.weight * x for k, x in zip(self.criteria, v.points)) / 4, 1)) for v in self.variants]
        return sorted(pairs, key=lambda x: -x[1])

    def v_model(self) -> tuple[list[str], list[str]]:
        """(errors, notes) on levels and tests. Older specifications can still be loaded, new analyses have to pass this."""
        f, h = [], []
        groups, parts = {b.id for b in self.subassemblies}, {k.id for k in self.components}
        distributed = [k for b in self.subassemblies for k in b.components]
        if parts:
            if missing := sorted(parts - set(distributed)):
                f.append(f"Components without subassembly: {', '.join(missing)}")
            if double := sorted({k for k in distributed if distributed.count(k) > 1}):
                f.append(f"Components in several subassemblies: {', '.join(double)}")
        if foreign := sorted(set(distributed) - parts):
            f.append(f"Subassemblies name unknown components: {', '.join(foreign)}")
        for a in self.requirements:
            allowed = {"System": {None, ""}, "Subassembly": groups, "Part": parts}[a.level]
            if a.reference not in allowed:
                f.append(f"{a.id}: reference {a.reference!r} does not match the level {a.level}")
            if not a.test:
                f.append(f"{a.id}: test missing")
                continue
            m, k = a.test.method, a.check_spec.metric if a.check_spec else ""
            if m == "scenario":
                f += self._scenarios(a)
                continue
            if a.scenarios:
                f.append(f"{a.id}: scenarios belong to the method scenario, but {m} is given")
            if m in ("image", "trial"):
                if a.check_spec:
                    f.append(f"{a.id}: with {m} there is no metric, so check_spec must be null or the method is wrong")
                if m == "trial" and not (a.test.why_not_virtual or "").strip():
                    f.append(f"{a.id}: a trial needs why_not_virtual")
                continue
            if not k:
                f.append(f"{a.id}: {m} needs a check_spec with metric and limit")
                continue
            actual = k[:3] if k.startswith(AUTO_PREFIXES) else "calculation" if k.startswith("calc_") else "measurement"
            if actual != m:
                f.append(f"{a.id}: metric {k} belongs to the method {actual}, but {m} is given")
        without = [b.id for b in self.subassemblies if not any(a.reference == b.id or a.reference in b.components for a in self.requirements)]
        if without:
            f.append(f"Subassemblies without a requirement of their own: {', '.join(without)}")
        if not any(a.level == "System" for a in self.requirements):
            f.append("There is no requirement at system level")
        with_ = [a for a in self.requirements if a.test]
        real = [a.id for a in with_ if a.test.method == "trial"]
        h.append(f"{len(with_) - len(real)} of {len(self.requirements)} requirements are tested virtually" + (f", remaining as physical tests {', '.join(real)}" if real else ""))
        return f, h

    def _scenarios(self, a) -> list[str]:
        f, param = [], {p.name: p for p in self.parameter}
        if not a.scenarios or a.check_spec:
            f.append(f"{a.id}: the method scenario needs scenarios, and check_spec must be null")
        for s in a.scenarios:
            for n, w in s.when.items():
                if n not in param:
                    f.append(f"{a.id}, {s.name}: {n} is not a parameter")
                elif not param[n].min <= w <= param[n].max or param[n].integer and w != int(w):
                    f.append(f"{a.id}, {s.name}: {n} = {w:g} is outside {param[n].min:g} to {param[n].max:g} or not an integer")
            if bad := [t.metric for t in s.then if t.metric.startswith(AUTO_PREFIXES)]:
                f.append(f"{a.id}, {s.name}: {', '.join(bad)} is not calculated for configurations. Use a calc_ metric")
        return f

    def own_metrics(self) -> set[str]:
        return {a.check_spec.metric for a in self.requirements if a.check_spec and not a.check_spec.metric.startswith(AUTO_PREFIXES)} - AUTO_METRICS


def _tab(head, item_rows):
    cell = lambda x: str(x).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(cell, z)) + " |" for z in item_rows])


def check_text(c: dict) -> str:
    return f"{c['metric']} {c['op']} {c['limit']:g}"


def scenario_text(s: dict) -> str:
    return f"{s['name']} ({', '.join(f'{n} = {w:g}' for n, w in s['when'].items())}): {' and '.join(map(check_text, s['then']))}"


def dimension_rows(s: Specification) -> list[list]:
    values = s.values()
    return [[f"`{d.name}`", d.description, f"{values[d.name]:g} {d.unit}", d.value if isinstance(d.value, str) else "fixed", ", ".join(d.used_by)] for d in s.main_dimensions]


DIMENSION_HEAD = ["Main dimension", "Meaning", "Value", "Formula", "Used by"]


def tables(s: Specification) -> dict[str, str]:
    """Tables for analysis.md. The agent only writes the placeholder, so every detail exists exactly once in spec.json."""
    num = lambda x: f"{x:g}"  # noqa: E731
    nw = dict(s.utility_values())
    return {
        "requirements": _tab(["No.", "Requirement", "Type", "Level", "Test", "Passed if", "Source"], [
            [a.id, a.text, a.kind, " ".join(filter(None, (a.level, a.reference))), METHODS[a.test.method] if a.test else "–",
             f"{a.check_spec.metric} {a.check_spec.op} {num(a.check_spec.limit)}" if a.check_spec else "; ".join(scenario_text(x.model_dump()) for x in a.scenarios) if a.scenarios else a.test.description if a.test else "–", a.source] for a in s.requirements]),
        "evaluation": _tab(["Criterion", "Weight", *[v.name for v in s.variants]], [
            [k.name, num(k.weight), *[num(v.points[i]) for v in s.variants]] for i, k in enumerate(s.criteria)]
            + [["Utility value in %", "", *[num(nw[v.name]) for v in s.variants]]]) if s.variants else "Short analysis without comparison of variants.",
        "parameter": _tab(["Name", "Meaning", "Value", "start", "end", "Unit"], [
            [f"`{p.name}`", p.description, num(p.value), num(p.min), num(p.max), p.unit] for p in s.parameter]),
        "main_dimensions": _tab(DIMENSION_HEAD, dimension_rows(s)) if s.main_dimensions else "No main dimensions stated.",
        "subassemblies": _tab(["No.", "Subassembly", "Task", "Interfaces", "Parts"], [
            [b.id, b.name, b.task, b.interfaces, ", ".join(b.components)] for b in s.subassemblies]) if s.subassemblies else "Single part without subassemblies.",
    }


def tables_insert_into(text: str, s: Specification) -> str:
    for name, tab in tables(s).items():
        text = text.replace("{{" + name + "}}", tab)
    return text


HEADS = {"requirements": "| No. | Requirement |", "evaluation": "| Criterion | Weight |", "parameter": "| Name | Meaning |", "main_dimensions": "| Main dimension |", "subassemblies": "| No. | Subassembly |"}


def tables_remove(text: str) -> str:
    """Reversal for an analysis that serves as a template: the inserted tables become placeholders again."""
    for name, head in HEADS.items():
        text = re.sub(rf"(?m)^{re.escape(head)}.*(?:\n\|.*)*", "{{" + name + "}}", text, count=1)
    return text


def load(text: str) -> Specification:
    return Specification.model_validate(json.loads(text))


def error_text(e: Exception) -> str:
    if isinstance(e, ValidationError):
        return "\n".join(f"- {'.'.join(map(str, x['loc'])) or 'spec'}: {x['msg']}" for x in e.errors())
    return f"- {e}"
