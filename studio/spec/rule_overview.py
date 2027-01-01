"""Overview of a rulebook: the rules as a tree from the quantity that triggers them to what follows, and a check of the whole book.

Both only read rules and never change them. A rule is a dict as in rules.json. Rules of several projects can be handed over together, a rule may say under "project" where it comes from.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import configurator, rulebook
from ..cad import rules as core
from .specification import AUTO_PREFIXES

SAMPLES = 300


# ---------------------------------------------------------------- Tree
@dataclass
class Node:
    """A rule at its place in the tree."""
    rule: dict
    when: list[str]              # conditions in words. At the start of a branch without its quantity
    then: list[str]
    sets_off: list[Node] = field(default_factory=list)   # rules whose condition these consequences can make true
    again: bool = False          # already stands elsewhere in full
    now: bool = False            # applies with the current settings
    problems: list[str] = field(default_factory=list)


@dataclass
class Branch:
    """All rules that start with the same quantity. quantity is empty for rules without a condition."""
    quantity: str
    title: str
    rules: list[Node]


def triggers(consequence, condition) -> bool:
    """Can this consequence make the condition come true? With a formula on either side it is assumed."""
    if consequence["quantity"] != condition["quantity"]:
        return False
    a, b = consequence["value"], condition["value"]
    if isinstance(a, str) or isinstance(b, str):
        return True
    up, down = consequence["op"] in (">=", "=="), consequence["op"] in ("<=", "==")
    # a lower limit pushes a value up, so it can only set off what begins above
    return core.COMPARISON[condition["op"]](a, b) and (condition["op"] in (">", ">=", "==") and up or condition["op"] in ("<", "<=", "==") and down)


def tree(rules, meaning, applying=frozenset(), problems=None) -> list[Branch]:
    """applying: numbers of the rules that apply at the moment. problems: {number: [text]}, see check()."""
    problems, live = problems or {}, [r for r in rules if r.get("active", True)]
    key = lambda r: (r.get("project", ""), r["id"])  # noqa: E731
    set_off = lambda r, c: any(triggers(f, c) for q in live if key(q) != key(r) for f in q["then"])  # noqa: E731
    shown, branches = set(), {}

    def node(r, quantity, chain):
        words = [rulebook.limit(c, meaning) if c["quantity"] == quantity else rulebook.readable(c, meaning) for c in sorted(r["when"], key=lambda c: c["quantity"] != quantity)]
        n = Node(r, words, [], again=key(r) in shown or len(chain) > 1 and key(r) in roots, now=r["id"] in applying, problems=problems.get(r["id"], []))
        shown.add(key(r))
        n.then = rulebook.consequences(r, meaning)
        if not n.again and r.get("active", True):
            n.sets_off = [node(q, "", chain | {key(q)}) for q in live if key(q) not in chain and any(triggers(f, c) for f in r["then"] for c in q["when"])]
        return n

    def place(r):
        free = [c["quantity"] for c in r["when"] if not (r.get("active", True) and set_off(r, c))]
        q = (free or [c["quantity"] for c in r["when"]] or [""])[0]
        branches.setdefault(q, []).append(r)

    first = [r for r in rules if not r["when"] or not r.get("active", True) or not all(set_off(r, c) for c in r["when"])]
    for r in first:
        place(r)
    roots = set(map(key, first))
    reached, todo = set(map(key, first)), [r for r in first if r.get("active", True)]
    for r in rules:   # rules that only set each other off in a circle still need a place to start
        while todo:
            x = todo.pop()
            for q in live:
                if key(q) not in reached and any(triggers(f, c) for f in x["then"] for c in q["when"]):
                    reached.add(key(q))
                    todo.append(q)
        if key(r) not in reached:
            reached.add(key(r))
            place(r)
            todo.append(r)
    number = lambda r, q: next((c["value"] for c in r["when"] if c["quantity"] == q and not isinstance(c["value"], str)), float("inf"))  # noqa: E731
    return [Branch(q, rulebook.quantity_name(q, meaning) if q else "", [node(r, q, {key(r)}) for r in sorted(group, key=lambda r: number(r, q))])
            for q, group in sorted(branches.items(), key=lambda x: x[0] == "")]


# ---------------------------------------------------------------- Check
@dataclass
class Finding:
    """Something that is wrong with the book. rules are the numbers concerned, serious means that settings get lost or a rule does nothing."""
    text: str
    rules: list[str]
    serious: bool = True


@dataclass
class Report:
    findings: list[Finding]
    applying: set[str]           # rules that apply with the current settings of some design
    offered: int | None = None   # share of random settings in percent that the rules allow, the lowest of all designs

    def by_rule(self) -> dict[str, list[str]]:
        out = {}
        for f in self.findings:
            for r in f.rules:
                out.setdefault(r, []).append(f.text)
        return out


def _range(conditions, name, low, high):
    """Is there a value between low and high that meets all conditions with plain numbers?"""
    points = [c for c in conditions if c["quantity"] == name and not isinstance(c["value"], str)]
    marks = sorted({low, high, *(x for c in points for x in (c["value"] - 1e-3, c["value"], c["value"] + 1e-3) if low <= x <= high)})
    marks += [(a + b) / 2 for a, b in zip(marks, marks[1:])]
    return any(all(core.COMPARISON[c["op"]](x, c["value"]) for c in points) for x in marks)


def check(project, book: rulebook.Rulebook, meaning) -> Report:
    """Goes through all rules that are switched on. Nothing is built. meaning: see rulebook.sizes()."""
    rules = [r.model_dump() for r in book.rules if r.active]
    designs = [(b, v) for b in project.designs.all() if (v := b.built)]
    titles, out = {b.title for b in project.designs.all()}, Report([], set())
    add = lambda text, *ids, serious=True: out.findings.append(Finding(text, list(ids), serious))  # noqa: E731
    for r in rules:
        if r["design"] and r["design"] not in titles:
            add(f"{r['id']} applies to the design “{r['design']}”, which does not exist. The rule has no effect.", r["id"])
    for i, r in enumerate(rules):
        what = lambda x: (x["design"], sorted(map(str, x["when"])), sorted(map(str, x["then"])), x.get("forbid"), sorted(x.get("hide", ())))  # noqa: E731
        if twin := next((q for q in rules[:i] if what(q) == what(r) and (r["then"] or r.get("forbid") or r.get("hide"))), None):
            add(f"{r['id']} says the same as {twin['id']}.", r["id"], serious=False)
    known, usable, limits = {}, {}, {}
    for b, v in designs:
        parameter = v.data("spec.json")["parameter"]
        names = {p["name"] for p in parameter}
        known[b.pk] = names | set((v.data("measurement.json") or {}).get("metrics") or {})
        usable[b.pk] = names
        for p in parameter:
            low, high = limits.get(p["name"], (p["min"], p["max"]))
            limits[p["name"]] = min(low, p["min"]), max(high, p["max"])
    for r in rules:
        mine = [b for b, _ in designs if r["design"] in ("", b.title)]
        if not mine:
            continue
        only_sometimes = lambda n: n.startswith(("fem_", "mbs_", "calc_", *AUTO_PREFIXES))  # noqa: E731  measured only if the model has the part
        missing = min((sorted(n for n in rulebook.quantities(r) if n not in known[b.pk] and not only_sometimes(n)) for b in mine), key=len)
        if missing:
            whole = len(r["then"]) < 2 or any(n in rulebook.quantities(r | {"then": [], "hide": []}) for n in missing)
            add(f"{r['id']} uses {', '.join(missing)}, which no design knows. " + ("The rule has no effect." if whole else "This part of the rule has no effect."), r["id"])
            continue
        if fields := [n for n in r.get("hide", ()) if not any(n in usable[b.pk] for b in mine)]:
            add(f"{r['id']} hides {', '.join(fields)}, which is not a field of the configurator.", r["id"])
        if off := next((c["quantity"] for c in r["when"] if c["quantity"] in limits and not _range(r["when"], c["quantity"], *limits[c["quantity"]])), None):
            low, high = limits[off]
            add(f"{r['id']} never applies, {rulebook.quantity_name(off, meaning)} only goes from {core.num(low)} to {core.num(high)}.", r["id"])
    for b, v in designs:
        _sample(b, v, out, add)
    return out


def _sample(design, v, out, add):
    """Sets the configurator at random and looks at what the rules make of it."""
    rules = [r for r in rulebook.for_(design) if rulebook.quantities(r)]
    if not rules:
        return
    spec = rulebook.with_wish(v)
    k = configurator.load(design, spec)
    selection = {f.parameter: f.selection for g in k.groups for f in g.fields if f.selection}
    start = {p["name"]: p["value"] for p in spec["parameter"]}
    try:
        out.applying |= {r["id"] for r in core.solve(rules, start, spec["parameter"], selection)[1]}
    except core.Contradiction as e:
        add(f"{design.title}: the current settings are no longer possible. {e}", *_named(rules, e))
    wishes = list(rulebook.random_settings(k, spec, SAMPLES))
    lost, told = 0, set()
    for wish in wishes:
        try:
            core.solve(rules, wish, spec["parameter"], selection)
        except core.Contradiction as e:
            lost += 1
            ids = tuple(_named(rules, e))
            if not e.wanted and ids not in told:
                told.add(ids)
                add(f"{design.title}: some settings have no solution. {e}", *ids)
    share = round(100 * (1 - lost / len(wishes)))
    out.offered = share if out.offered is None else min(out.offered, share)


def _named(rules, e):
    return [r["id"] for r in rules if r["id"] in str(e)]
