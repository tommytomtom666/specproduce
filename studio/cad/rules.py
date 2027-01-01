"""Core of the rulebook: Python only, without Django, so that web server and CAD process interpret the same rules the same way.

A rule is a dict {"id", "name", "when": [comparison, ...], "then": [comparison, ...], ...}, a comparison is
{"quantity": "length", "op": ">", "value": 1400}. value may be a formula such as "round_up(length / 900)".
All conditions under when must apply, without a condition the rule always applies. A consequence on a parameter is set before the
build, a consequence on a metric is checked on the finished model. "forbid": true means that this combination is not offered at all,
"hide": [parameter, ...] that the configurator does not show these fields. Both keys are missing where they are not used.
"""
import ast
import functools
import json
import math
import operator

COMPARISON = {"<": lambda a, b: a < b - 1e-9, "<=": lambda a, b: a <= b + 1e-9, ">": lambda a, b: a > b + 1e-9, ">=": lambda a, b: a >= b - 1e-9,
             "==": lambda a, b: abs(a - b) <= 1e-9}
CALCULATING = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
FUNCTION_LIST = {"round_up": lambda x: math.ceil(x - 1e-9), "round_down": lambda x: math.floor(x + 1e-9), "min": min, "max": max, "abs": abs, "sqrt": math.sqrt}
SINGLE = {"round_up", "round_down", "abs", "sqrt"}
ROUNDS = 40
INVERSE = {"<": ">=", "<=": ">=", ">": "<=", ">=": "<="}   # for display: what would have been allowed


class Contradiction(ValueError):
    """The rules cannot be satisfied with these dimensions. wanted: somebody wrote a rule that rules out exactly this."""
    wanted = False


class Unknown(LookupError):
    """A quantity has no value because it does not exist here or is only known after the build."""


@functools.lru_cache(4096)
def tree(formula):
    try:
        return ast.parse(str(formula), mode="eval").body
    except SyntaxError as e:
        raise ValueError(f"The formula {formula!r} is not readable") from e


@functools.lru_cache(4096)
def names(formula):
    """Quantities that occur in a formula. Raises ValueError if it contains anything other than basic arithmetic."""
    def go(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return frozenset()
        if isinstance(n, ast.Name):
            return frozenset({n.id})
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return go(n.operand)
        if isinstance(n, ast.BinOp) and type(n.op) in CALCULATING:
            return go(n.left) | go(n.right)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCTION_LIST and n.args and not n.keywords:
            if len(n.args) != 1 and n.func.id in SINGLE:
                raise ValueError(f"{n.func.id} needs exactly one value")
            if len(n.args) == 1 and n.func.id in ("min", "max"):
                raise ValueError(f"{n.func.id} needs at least two values")
            return frozenset().union(*map(go, n.args))
        raise ValueError(f"The formula {formula!r} may contain only numbers, quantities, + - * / and {', '.join(FUNCTION_LIST)}")
    return go(tree(formula))


def calculate(formula, values):
    if isinstance(formula, (int, float)):
        return formula

    def go(n):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            return lookup(n.id, values)
        if isinstance(n, ast.UnaryOp):
            return -go(n.operand)
        if isinstance(n, ast.BinOp):
            return CALCULATING[type(n.op)](go(n.left), go(n.right))
        return FUNCTION_LIST[n.func.id](*map(go, n.args))
    names(formula)
    try:
        return go(tree(formula))
    except (ArithmeticError, ValueError) as e:
        raise Contradiction(f"The formula {formula!r} cannot be calculated with these dimensions") from e


def lookup(name, values):
    if not isinstance(values.get(name), (int, float)):
        raise Unknown(name)
    return values[name]


def matches_(v, values):
    return COMPARISON[v["op"]](lookup(v["quantity"], values), calculate(v["value"], values))


def applies(rule, values):
    """True, False, or None if a quantity in the condition has no value (yet)."""
    try:
        return all([matches_(b, values) for b in rule["when"]])
    except Unknown:
        return None


# ---------------------------------------------------------------- Before the build: set parameters
def solve(rules, wish, parameter, selection=None):
    """Sets the parameters so that every applicable rule is satisfied while staying as close as possible to the request.

    One rule may trigger the condition of another, so this is repeated until nothing changes any more.
    Returns ({name: value}, applicable rules). Raises Contradiction if there is no solution.
    """
    values, seen = dict(wish), []
    for _ in range(ROUNDS):
        active = [r for r in rules if applies(r, values)]
        new = _adjust(active, wish, values, {p["name"]: p for p in parameter}, selection or {})
        if new == values:
            if off := next((r for r in active if r.get("forbid")), None):
                e = Contradiction(f"This combination is not offered: {off.get('text') or off['name']}")
                e.wanted = True
                raise e
            return values, active
        if new in seen:
            break
        seen.append(values)
        values = new
    culprit = ", ".join(f"{r['id']} {r['name']}" for r in rules if any(f["quantity"] in wish for f in r["then"]))
    raise Contradiction(f"The rulebook finds no stable solution because rules trigger and cancel each other. Possibly involved: {culprit}. "
                      "Write a fixed limit without a condition instead of letting a rule change its own condition.")


def _adjust(active, wish, values, parameter, selection):
    new = dict(wish)
    for name, p in parameter.items():
        bottom, top = [], []
        for r in active:
            for f in r["then"]:
                if f["quantity"] != name:
                    continue
                try:
                    w = calculate(f["value"], values)
                except Unknown:   # depends on a metric, only checked on the model
                    continue
                if f["op"] in (">=", "=="):
                    bottom.append((w, r))
                if f["op"] in ("<=", "=="):
                    top.append((w, r))
        if not bottom and not top:
            continue
        title, unit = p.get("description", name), p.get("unit", "mm")
        u, ru = max(bottom, key=lambda x: x[0], default=(p["min"], None))
        o, ro = min(top, key=lambda x: x[0], default=(p["max"], None))
        for w, r, word in ((u, ru, "at least"), (o, ro, "at most")):
            if r and not p["min"] - 1e-9 <= w <= p["max"] + 1e-9 and (w > p["max"] if word == "at least" else w < p["min"]):
                raise Contradiction(f"{r['id']} {r['name']}: requires {title} {word} {num(w)} {unit}, this model can do {num(p['min'])} to {num(p['max'])}.".replace(" ,", ","))
        if u > o + 1e-9:
            raise Contradiction(f"{ru['id']} {ru['name']} and {ro['id']} {ro['name']} contradict each other: {title} at least {num(u)} and at most {num(o)} {unit}.".replace(" .", ".")
                              if ru and ro else f"For {title} no permitted value remains under the rulebook.")
        w = min(max(new[name], u), o)
        if w != new[name]:
            w = _next_one(w, u, o, p, selection.get(name))
            if w is None:
                raise Contradiction(f"{(ru or ro)['id']} {(ru or ro)['name']}: for {title} there is no value to choose from between {num(u)} and {num(o)} {unit}.")
            new[name] = w
    return new


def _next_one(w, u, o, p, selection):
    """Integers and fixed choices: the nearest one that still satisfies the rule."""
    if selection:
        return min((a for a in selection if u - 1e-9 <= a <= o + 1e-9), key=lambda a: abs(a - w), default=None)
    if p.get("integer"):
        return next((g for g in sorted((math.floor(w + 1e-9), math.ceil(w - 1e-9)), key=lambda g: abs(g - w)) if u - 1e-9 <= g <= o + 1e-9), None)
    return round(w, 6)


def possible(rules, wish, parameter, field, selection=None):
    """What can still be entered in a field while everything else stays as it is, without a rule changing or refusing the entry.

    field: {"name", "min", "max", "integer", "selection"}. None if the rules leave the whole range free, otherwise
    {"options": [...]} for a list of values or {"min", "max"} for the part of the range around the current value. An empty list if nothing fits.
    """
    name = field["name"]
    if not any(name == v["quantity"] or isinstance(v["value"], str) and name in names(v["value"]) for r in rules for v in r["when"] + r["then"]):
        return None

    @functools.lru_cache(None)
    def ok(x):
        try:
            return abs(solve(rules, wish | {name: x}, parameter, selection)[0][name] - x) < 1e-6
        except Contradiction:
            return False
    low, high = field["min"], field["max"]
    options = field.get("selection") or (list(range(math.ceil(low), math.floor(high) + 1)) if field.get("integer") and high - low <= 40 else None)
    if options:
        good = [x for x in options if ok(x)]
        return None if len(good) == len(options) else {"options": good}
    now = min(max(wish[name], low), high)
    grid = sorted({now, *(low + (high - low) * i / 32 for i in range(33))})
    if all(map(ok, grid)):
        return None
    start = min((x for x in grid if ok(x)), key=lambda x: abs(x - now), default=None)
    if start is None:
        return {"options": []}

    def edge(points, away):
        inside = start
        for x in points:
            if ok(x):
                inside = x
                continue
            for _ in range(24):
                m = (inside + x) / 2
                inside, x = (m, x) if ok(m) else (inside, m)
            tidy = round(inside, 1)
            return tidy if ok(tidy) else round(tidy - away * 0.1, 1) if ok(round(tidy - away * 0.1, 1)) else round(inside, 6)
        return inside
    return {"min": edge([x for x in reversed(grid) if x < start], -1), "max": edge([x for x in grid if x > start], 1)}


# ---------------------------------------------------------------- After the build: check on the model
def check(rules, p, metrics, preview=False):
    """One check row per consequence of every applicable rule, in the format of the requirements."""
    values, item_rows = {**metrics, **p}, []
    for r in rules:
        if not applies(r, values):
            continue
        for f in r["then"]:
            z = {"id": r["id"], "kind": "F", "text": f"Rulebook: {r['name']} ({f['quantity']})", "rule": True, "metric": f["quantity"], "op": f["op"], "target": None, "actual": values.get(f["quantity"])}
            try:
                z["target"] = round(calculate(f["value"], values), 4)
                z["status"] = "met" if COMPARISON[f["op"]](lookup(f["quantity"], values), z["target"]) else "violated"
            except Unknown as e:
                # If the rule applies to all designs of the project, not every design has to know the quantity
                z["status"] = "pending" if preview and str(e).startswith(("fem_", "mbs_", "sheet_metal_")) else "missing" if r.get("design") else "manual"
            item_rows.append(z)
        if r.get("forbid"):   # only reached with a condition on a metric, everything else was refused before the build
            b = next((b for b in r["when"] if b["quantity"] in metrics), r["when"][0])
            item_rows.append({"id": r["id"], "kind": "F", "text": f"Rulebook: {r['name']}", "rule": True, "metric": b["quantity"] if b["op"] in INVERSE else "", "op": INVERSE.get(b["op"], "=="), "target": round(calculate(b["value"], values), 4),
                              "actual": values.get(b["quantity"]), "status": "violated"})
    return item_rows


def lies(folder):
    """Rules that applied when this version was created."""
    d = folder / "rules.json"
    return json.loads(d.read_text(encoding="utf-8"))["rules"] if d.exists() else []


def num(x):
    return f"{x:.6g}"


# ---------------------------------------------------------------- Main dimensions of the specification
def main_dimensions(spec, values):
    """{name: value} of the main and interface dimensions for these parameters. They may refer to parameters and to each other.
    Raises ValueError for unknown quantities and circles."""
    defined, out = {d["name"]: d["value"] for d in spec.get("main_dimensions") or []}, dict(values)

    def go(name, chain):
        if name in chain:
            raise ValueError(f"The main dimensions {' → '.join([*chain, name])} refer to each other in a circle")
        for n in names(defined[name]) if isinstance(defined[name], str) else ():
            if n in defined and n not in out:
                go(n, [*chain, name])
            elif n not in out:
                raise ValueError(f"The main dimension {name} refers to {n}, which is neither a parameter nor a main dimension")
        out[name] = calculate(defined[name], out)
    for name in defined:
        if name not in out:
            go(name, [])
    return {n: round(float(out[n]), 6) for n in defined}


def dimension_tolerance(d):
    return d.get("tolerance", 0.1)


def check_dimensions(spec, p, values):
    """One row per main dimension: does the metric measured on the model match the specification? Counts for every subassembly that uses it."""
    target, res = main_dimensions(spec, p), []
    for d in spec.get("main_dimensions") or []:
        actual, t = values.get(d["name"]), target[d["name"]]
        ok = isinstance(actual, (int, float)) and abs(actual - t) <= dimension_tolerance(d) + 1e-6
        res.append({"id": f"D-{d['name']}", "text": d["description"], "kind": "F", "level": "Subassembly", "reference": ", ".join(d["used_by"]), "used_by": d["used_by"],
                    "method": "measurement", "test": "Main dimension from the specification, measured on the model", "metric": d["name"], "op": "==", "target": t,
                    "actual": actual if isinstance(actual, (int, float)) else None, "status": "met" if ok else "violated" if isinstance(actual, (int, float)) else "missing"})
    return res


def check_components(spec, p, sizes):
    """One row for all parts: quantity and bounding dimensions as specified? A wish, because details may still grow. sizes is {component: [[x, y, z], ...]}."""
    known, bad, any_ = p | main_dimensions(spec, p), [], False
    # a part of the base model switched off by a building block takes its screws along, so fewer pieces are right then
    fewer = any(str(a.get("source", "")).startswith("Building block ") and s["when"] == {n: 0} and p.get(n) == 0 for a in spec.get("requirements") or [] for s in a.get("scenarios") or [] for n in s["when"])
    for k in spec.get("components") or []:
        actual = sizes.get(k["id"], [])
        if k.get("qty") is not None:
            any_ = True
            if len(actual) != (n := round(calculate(k["qty"], known))) and not (fewer and len(actual) < n):
                bad.append(f"{k['id']} {len(actual)} pcs instead of {n}")
        if k.get("envelope_mm") and actual:
            any_ = True
            target = sorted(calculate(x, known) for x in k["envelope_mm"])
            largest = sorted(max(actual, key=lambda a: (max(a), sum(a))))   # pieces of one component may be cut to different lengths
            if any(abs(x - y) > max(1, 0.02 * y) for x, y in zip(largest, target)):
                bad.append(f"{k['id']} measures {' × '.join(num(round(x, 1)) for x in largest)} instead of {' × '.join(num(round(x, 1)) for x in target)} mm")
    if not any_:
        return []
    return [{"id": "D-parts", "kind": "W", "level": "System", "reference": None, "status": "violated" if bad else "met",
             "text": "Parts as specified (quantity, bounding dimensions)" + (": " + "; ".join(bad[:12]) + (f" and {len(bad) - 12} more" if len(bad) > 12 else "") if bad else "")}]
