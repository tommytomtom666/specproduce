"""Do the projects of a combination fit together, and with which dimensions? No model is built here.

Values only travel through connections: one side gives a quantity, a parameter of the other side follows it, and then the rulebook of that project applies as if
somebody had typed the value in. So there are no rules across projects. What is measured, such as the weight, is known once the project that gives it has been built.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np

from ..cad import rules as core
from ..spec import configurator, rulebook
from . import contracts


class DoesNotFit(ValueError):
    """Message for the user. member is the project whose dimensions cannot follow."""
    def __init__(self, text, member=None):
        super().__init__(text)
        self.member = member


@dataclass
class Fitted:
    member: object
    spec: dict                                        # with the values after connections and rulebook
    result: object                                    # rulebook.Result
    taken: dict = field(default_factory=dict)     # parameter -> {"value": float | None, "from": Member, "quantity": label}
    entries: dict = field(default_factory=dict)   # what the configurator was given: typed in, fixed and taken values
    metrics: dict | None = None                       # of the model with exactly this spec

    @property
    def key(self):
        return key(self.spec)

    @property
    def values(self):
        p = {x["name"]: x["value"] for x in self.spec["parameter"]}
        return (self.metrics or {}) | core.main_dimensions(self.spec, p) | p

    @property
    def pending(self):
        return [n for n, t in self.taken.items() if t["value"] is None]


def key(spec) -> str:
    return json.dumps([[p["name"], p["value"]] for p in spec["parameter"]])


def connections(m) -> dict[str, contracts.Connection]:
    return {c["name"]: contracts.Connection.model_validate(c) for c in m.frozen["connections"]}


def links(members):
    """[(parent, its connection, child, its connection, type)]"""
    known, by, out = contracts.types(), {m.pk: m for m in members}, []
    for m in members:
        if m.parent_id:
            a, b = connections(by[m.parent_id]).get(m.onto), connections(m).get(m.own)
            if not a or not b or not known.get(a.type):
                raise DoesNotFit(f"{m.title}: the connection it was attached with no longer exists. Please remove it and attach it again", m)
            out.append((by[m.parent_id], a, m, b, known[a.type]))
    return out


def fit(members, measured=lambda m, spec: None) -> dict[int, Fitted]:
    """{pk of the member: Fitted}. measured(member, spec) returns the metrics if the model with these values has already been built."""
    joined, state = links(members), {}
    for m in members:
        state[m.pk] = _solve(m, {}, {})
    for _ in range(2 * len(members) + 3):
        for f in state.values():
            f.metrics = measured(f.member, f.spec)
        new = {}
        for m in members:
            force, taken, by = {}, {}, {}
            for one, c1, two, c2, t in joined:
                for (me, mine), (them, theirs) in (((one, c1), (two, c2)), ((two, c2), (one, c1))):
                    if me.pk != m.pk:
                        continue
                    for n, w in mine.sets.items():
                        _agree(m, by, n, w, them)
                    force |= mine.sets
                    given = {q.name: contracts.evaluate(theirs.states[q.name], state[them.pk].values) for q in t.quantities if q.given_by == theirs.side and q.name in theirs.states}
                    for n, formula in mine.follows.items():
                        names = core.names(formula) if isinstance(formula, str) else ()
                        if any(x not in given for x in names):   # optional quantity that the other side does not state
                            continue
                        asked = contracts.evaluate(formula, {k: w for k, w in given.items() if w is not None})
                        _agree(m, by, n, asked, them)
                        taken[n] = {"value": asked, "from": them, "quantity": ", ".join(q.label for q in t.quantities if q.name in names)}
            new[m.pk] = _solve(m, force, taken)
            new[m.pk].metrics = measured(m, new[m.pk].spec)
        settled = all(new[k].key == state[k].key and new[k].metrics == state[k].metrics for k in new)
        state = new
        if settled:
            return state
    raise DoesNotFit("The projects keep changing each other's dimensions and never settle. Let only one side give each quantity")


def _agree(m, by, name, value, them):
    """Two connections may decide the same parameter only if both want the same value."""
    if value is None:
        return
    if name in by and abs(by[name][0] - value) > 1e-6:
        p = next(p for p in m.version.data("spec.json")["parameter"] if p["name"] == name)
        raise DoesNotFit(f"{m.title} cannot follow both {by[name][1].title} and {them.title}: {p['description']} would have to be {core.num(by[name][0])} and {core.num(value)}", m)
    by[name] = (value, them)


def _solve(m, force, taken) -> Fitted:
    spec, k = m.version.data("spec.json"), configurator.Configurator.model_validate(m.frozen["config"])
    param, rules = {p["name"]: p for p in spec["parameter"]}, {f.parameter: f for g in k.groups for f in g.fields}
    entries = {n: w for n, w in m.values.items() if n in param} | force
    for n, t in taken.items():
        if t["value"] is None:
            continue
        p = param[n]
        low, high = configurator.limits(rules[n], p) if n in rules else (p["min"], p["max"])
        if not low - 1e-6 <= t["value"] <= high + 1e-6:
            raise DoesNotFit(f"{m.title} does not fit: {t['from'].title} needs {p['description']} {core.num(t['value'])} {p.get('unit', 'mm')}, possible are {core.num(low)} to {core.num(high)}", m)
        entries[n] = min(max(t["value"], low), high)
    try:
        res = rulebook.new_dimensions(m.version, entries, False, k, m.frozen["rules"])
    except ValueError as e:
        raise DoesNotFit(f"{m.title}: {e}", m) from e
    return Fitted(m, res.spec, res, taken, entries)


def checks(members, state) -> list[dict]:
    """One row per quantity of every connection: what one side gives and what the other one states."""
    rows = []
    for one, c1, two, c2, t in links(members):
        for q in t.quantities:
            (giver, g), (other, o) = ((one, c1), (two, c2)) if q.given_by == c1.side else ((two, c2), (one, c1))
            if q.name not in g.states or q.name not in o.states:   # only possible for optional quantities
                continue
            given, stated = contracts.evaluate(g.states[q.name], state[giver.pk].values), contracts.evaluate(o.states[q.name], state[other.pk].values)
            waiting = given is None or stated is None or bool(state[other.pk].pending)
            rows.append({"type": t.name, "label": q.label, "unit": q.unit, "op": contracts.SYMBOL[q.op], "giver": giver.title, "other": other.title, "given": given, "stated": None if state[other.pk].pending and waiting and q.op != "==" else stated,
                         "status": "pending" if waiting else "met" if contracts.compare(q, given, stated) else "violated"})
    return rows


# ---------------------------------------------------------------- Where everything stands
def _frame(c, values) -> np.ndarray:
    """4 x 4 matrix of the connection in the coordinates of its model."""
    numbers = [contracts.evaluate(x, values) for x in (*c.at, *c.turn)]
    if any(x is None for x in numbers):
        raise DoesNotFit(f"{c.label}: its place depends on a value that is only known after the build. Use parameters and main dimensions for it")
    out, (a, b, g) = np.eye(4), np.radians(numbers[3:])
    rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    rz = np.array([[np.cos(g), -np.sin(g), 0], [np.sin(g), np.cos(g), 0], [0, 0, 1]])
    out[:3, :3], out[:3, 3] = (rz @ ry @ rx).round(12), numbers[:3]
    return out


def places(members, state) -> dict[int, np.ndarray]:
    """{pk of the member: matrix}. The first project stays where it is, both frames of a connection coincide."""
    out, joined = {m.pk: np.eye(4) for m in members if not m.parent_id}, links(members)
    while len(out) < len(members):
        for one, c1, two, c2, _ in joined:
            if one.pk in out and two.pk not in out:
                out[two.pk] = out[one.pk] @ _frame(c1, state[one.pk].values) @ np.linalg.inv(_frame(c2, state[two.pk].values))
    return out
