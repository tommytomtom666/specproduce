"""Short extracts from specification, analysis and code. Every subassembly starts with a fresh conversation and only gets what concerns it."""
import ast
import json
import re

from ..engine import execution, toolbox
from ..spec import specification
from ..cad import rules

CODE_MAX = 26_000   # Characters of code per extract, the rest is in the outline and can be looked up
COMPACT = {"ensure_ascii": False, "separators": (",", ":")}


def _blocks(code):
    """[(name, node, source text)] of the top level."""
    item_rows, out = code.splitlines(keepends=True), []
    for n in ast.parse(code).body:
        names = [n.name] if hasattr(n, "name") else [t.id for t in getattr(n, "targets", []) if isinstance(t, ast.Name)]
        if names:
            start = min([n.lineno, *[d.lineno for d in getattr(n, "decorator_list", [])]]) - 1
            out.append((names[0], n, "".join(item_rows[start:n.end_lineno])))
    return out


def _parts_in(node_set):
    return {w for x in ast.walk(node_set) if isinstance(x, ast.Constant) and isinstance(x.value, str) for w in re.findall(r"\bK\d\d\b", x.value)}


def outline_(code) -> str:
    """One line per function or constant: name, arguments, lines, components, first sentence."""
    out = []
    for name, n, text in _blocks(code):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            head = f"{name}({ast.unparse(n.args)})" if isinstance(n, ast.FunctionDef) else f"class {name}"
            parts = sorted(_parts_in(n))
            out.append(f"- {head}, line {n.lineno} to {n.end_lineno}" + (f", {' '.join(parts[:6])}{' …' if len(parts) > 6 else ''}" if parts else "")
                       + (f": {ast.get_docstring(n).splitlines()[0][:80]}" if ast.get_docstring(n) else ""))
        else:
            out.append(f"- {text.strip().splitlines()[0][:110]}")
    return "\n".join(out)


def code_for(code, components) -> str:
    """Source text of build, mass and the functions in which the components occur, then their helper functions, until the space is used up."""
    all_items = {name: (n, text) for name, n, text in _blocks(code)}
    dest = set(components)
    direct = [x for x, (n, _) in all_items.items() if isinstance(n, ast.FunctionDef) and _parts_in(n) & dest]
    # Collecting functions such as metrics mention almost every part. They come last.
    direct.sort(key=lambda x: len(_parts_in(all_items[x][0]) - dest))
    helpers = [r.id for x in direct for r in ast.walk(all_items[x][0]) if isinstance(r, ast.Name) and r.id in all_items]
    out, length = {}, 0
    for x in dict.fromkeys(["mass", "build", *direct, *helpers]):
        if x in all_items and length + len(all_items[x][1]) <= CODE_MAX:
            out[x], length = all_items[x][1], length + len(all_items[x][1])
    return "\n\n".join(out[x] for x in all_items if x in out)


def look_up(version, names) -> str:
    """Source text of functions and entries of the specification (A-12, K03, B2, parameter name) and of the rulebook (RB-01)."""
    spec, out = version.data("spec.json") or {}, []
    try:
        code = {name: text for name, _, text in _blocks(version.text("model.py"))}
    except SyntaxError as e:
        code = {}
        out.append(f"model.py has a syntax error in line {e.lineno}: {e.msg}")
    records = {r["id"]: r for r in _rules(version)} | {x.get("id") or x.get("name"): x for input_field in ("requirements", "components", "subassemblies", "parameter", "main_dimensions") for x in spec.get(input_field) or []}
    records |= {x.get("id") or x["name"]: x for section, fields in (("electronics", ("rails", "devices", "signals")), ("software", ("functions", "settings"))) for f in fields for x in (spec.get(section) or {}).get(f) or []}
    for n in names:
        hits = [code[n]] if n in code else []
        hits += [json.dumps(records[n], **COMPACT)] if n in records else []
        hits += [t.code for t in toolbox.listing(version.folder) if n == f"tools.{t.name}"]
        out.append(f"### {n}\n" + ("\n".join(hits) or "does not exist"))
    text = "\n\n".join(out)
    return text if len(text) <= 40_000 else text[:40_000] + "\n… truncated, please request less at once"


def _sections(md):
    """[(level, heading, text)]"""
    out = []
    for block in re.split(r"(?m)^(?=#{2,3} )", md):
        if m := re.match(r"(#{2,3}) (.*)", block):
            out.append((len(m[1]), m[2].strip(), block.strip()))
    return out


def analysis_for(md, identifiers) -> str:
    """System design and the sections of the analysis that mention one of the identifiers."""
    out, rest = [], []
    for level, title, text in _sections(md):
        named = any(re.search(rf"\b{re.escape(k)}\b", text) for k in identifiers)
        if title.startswith("System design") or level == 3 and named:
            out.append(text)
        elif len(text.splitlines()) > 1:
            rest.append(title)
    return "\n\n".join(out)[:14_000] + (f"\n\nFurther sections in /analysis.md: {', '.join(rest)}." if rest else "")


def dimension_values(spec) -> dict:
    return rules.main_dimensions(spec, {p["name"]: p["value"] for p in spec["parameter"]})


def dimensions(spec, group=None) -> str:
    """The main dimensions of a subassembly with their current value and the neighbours that rely on them. Empty if there are none."""
    values = dimension_values(spec)
    return "\n".join(f"- {d['name']} = {values[d['name']]:g} {d.get('unit', 'mm')}" + (f" = {d['value']}" if isinstance(d["value"], str) else "") + f": {d['description']}. "
                     + ("Shared with " + ", ".join(b for b in d["used_by"] if b != group["id"]) if group and len(d["used_by"]) > 1 else "Used by " + ", ".join(d["used_by"]))
                     for d in spec.get("main_dimensions") or [] if not group or group["id"] in d["used_by"])


def affected(old, new) -> dict:
    """{subassembly: [main dimension, ...]}: whose shared dimensions have a different value or definition than in the previous version?"""
    a, b = ({d["name"]: d for d in s.get("main_dimensions") or []} for s in (old, new))
    va, vb, out = dimension_values(old), dimension_values(new), {}
    if not a:   # the previous version did not know main dimensions yet, so nothing can be said about changes
        return {}
    for name in [*b, *(n for n in a if n not in b)]:
        if name in a and name in b and abs(va[name] - vb[name]) < 1e-6 and a[name]["used_by"] == b[name]["used_by"]:
            continue
        for g in dict.fromkeys([*b.get(name, {}).get("used_by", []), *a.get(name, {}).get("used_by", [])]):
            out.setdefault(g, []).append(name)
    return out


def _comparable(old, new):
    """Older specifications know neither quantity nor bounding dimensions of the parts. Stating them later is not a change of the part."""
    known = {k["id"]: k for k in old.get("components") or []}
    travel = lambda k: {x: w for x, w in k.items() if x not in ("qty", "envelope_mm") or known.get(k["id"], {}).get(x) is not None or k["id"] not in known}  # noqa: E731
    return new | {"components": [travel(k) for k in new.get("components") or []]}


def unchanged(old, new, group) -> bool:
    """Does the code of the previous version still fit this subassembly? A main dimension that only got a different value through a parameter does not count:
    the code calculates with the parameter, and the app measures the result."""
    old, new = mechanical(old, new)
    if not old.get("main_dimensions"):
        new = {k: w for k, w in new.items() if k != "main_dimensions"}
    return identifier(_comparable(old, new), group) == identifier(old, group)


def identifier(spec, group) -> str:
    """Everything that defines a subassembly, including the dimensions at which it meets its neighbours. Same fingerprint means the code of the previous version still fits."""
    g = next((b for b in spec.get("subassemblies") or [] if b["id"] == group["id"]), None)
    if not g:
        return ""
    ks = set(g["components"])
    without_empty = lambda k: {x: w for x, w in k.items() if w is not None}  # noqa: E731
    return json.dumps([g, [without_empty(k) for k in spec["components"] if k["id"] in ks], [a for a in spec["requirements"] if a.get("reference") in {g["id"], *ks}],
                       *([d["name"], d["value"], d["used_by"], d.get("tolerance")] for d in spec.get("main_dimensions") or [] if g["id"] in d["used_by"])],
                      sort_keys=True)


def mechanical(old, new) -> tuple[dict, dict]:
    """Both specifications without the requirements that circuit or software meet, in the old or in the new one. They do not touch the model."""
    gone = {a["id"] for s in (old, new) for a in s["requirements"] if (a.get("test") or {}).get("method") in specification.CONTROL_METHODS}
    return tuple(s | {"requirements": [a for a in s["requirements"] if a["id"] not in gone]} for s in (old, new)) if gone else (old, new)


def difference(old, new) -> str:
    """What has changed in the specification for the model, one entry per line. Empty if nothing."""
    old, new = mechanical(old, new)
    z = []
    for input_field, name in (("parameter", "Parameter"), ("subassemblies", "Subassembly"), ("components", "Component"), ("main_dimensions", "Main dimension"), ("requirements", "Requirement")):
        a, b = ({x.get("id") or x["name"]: x for x in s.get(input_field) or []} for s in (old, new))
        z += [f"- {name} {k} dropped" for k in a if k not in b]
        z += [f"- {name} {k} new: {json.dumps(b[k], **COMPACT)}" for k in b if k not in a]
        for k in b:
            if k in a and a[k] != b[k]:
                fields = [f for f in b[k] if a[k].get(f) != b[k][f]]
                z.append(f"- {name} {k} changed: " + "; ".join(f"{f} {json.dumps(a[k].get(f), ensure_ascii=False)} → {json.dumps(b[k][f], ensure_ascii=False)}" for f in fields))
    if z and (hits := affected(old, new)):
        va, vb = dimension_values(old), dimension_values(new)
        z.append("Effect on shared main dimensions, the parts of every subassembly named here have to match again:")
        for name in dict.fromkeys(n for names in hits.values() for n in names):
            z.append(f"- {name}: {f'{va[name]:g}' if name in va else 'new'} → {f'{vb[name]:g}' if name in vb else 'dropped'}, affects {', '.join(g for g, names in hits.items() if name in names)}")
    return "\n".join(z)


def _spec_short(spec, *travel):
    return {k: v for k, v in spec.items() if k not in ("criteria", "variants", "chosen_variant", "reason", "sub_functions", *travel)}


def _rules(version):
    return (version.data("rules.json") or {}).get("rules") or [] if version else []


def rule_part(version) -> str:
    """The rulebook applies to the whole, so it is part of every extract. Empty if there are no rules."""
    if not (rules := _rules(version)):
        return ""
    return "\n\n## Rulebook, binding\n" + "\n".join(f"- {json.dumps({k: w for k, w in r.items() if w}, **COMPACT)}" for r in rules)


def rules_difference(old, new) -> str:
    """New, changed and dropped rules compared with the version whose code is carried over."""
    a, b = ({r["id"]: r for r in _rules(v)} for v in (old, new))
    return "\n".join([f"- Rule {k} dropped" for k in a if k not in b]
                     + [f"- Rule {k} {'changed' if k in a else 'new'}: {json.dumps(b[k], **COMPACT)}" for k in b if a.get(k) != b[k]])


def whole(version) -> str:
    """Everything for the first step, so that the agent does not have to read the files page by page."""
    return ("\n\n# Documents, complete. You do not need to open /spec.json and /analysis.md any more.\n\n## spec.json without variants and evaluation\n"
            + json.dumps(_spec_short(version.data("spec.json"), "electronics", "software"), **COMPACT) + "\n\n## analysis.md\n" + version.text("analysis.md") + rule_part(version))


def for_group(version, group, state, measurement=None, moved=()) -> str:
    """Extract for one subassembly: its requirements, parts and functions, for the others only task and interface."""
    spec, code = version.data("spec.json"), version.text("model.py")
    ks = set(group["components"])
    own = [a for a in spec["requirements"] if a.get("reference") in {group["id"], *ks}]
    system = [f"{a['id']} {a['text']}" for a in spec["requirements"] if a.get("level", "System") == "System"]
    identifiers = {group["id"], *ks, *(a["id"] for a in own)}
    z = ["\n\n# Extract for this step. It contains what concerns the subassembly. If something is missing, use look_up instead of reading whole files.",
         "## Requirements of this subassembly\n" + json.dumps(own, **COMPACT),
         "## Its components\n" + json.dumps([k for k in spec["components"] if k["id"] in ks], **COMPACT),
         *(["## Main dimensions, binding. Build them exactly, metrics() measures each one under its name\n" + own_dimensions] if (own_dimensions := dimensions(spec, group)) else []),
         *([f"## Changed since the previous version\nThe main dimensions {', '.join(moved)} are different. Check every part that touches them."] if moved else []),
         "## All subassemblies and interfaces\n" + "\n".join(
             f"- {b['id']} {b['name']}: {b['task']} Interfaces: {b['interfaces']} Parts: "
             + ", ".join(f"{k['id']} {k['name']}" for k in spec["components"] if k["id"] in b["components"]) for b in spec["subassemblies"]),
         "## System requirements that still have to be met\n" + "\n".join(f"- {x}" for x in system),
         "## Parameters\n" + "\n".join(f"- {p['name']} = {p['value']:g} ({p['min']:g} to {p['max']:g} {p.get('unit', 'mm')}): {p['description']}" for p in spec["parameter"]),
         "## From the analysis\n" + analysis_for(version.text("analysis.md"), identifiers)]
    return "\n\n".join(z) + rule_part(version) + _code_and_state(code, ks, state, measurement, group)


def for_controls(version, trade) -> str:
    """Extract for the electronics or the software agent: the shared section, its requirements and the places in the mechanical design."""
    spec, method = version.data("spec.json"), {"electronics": "circuit", "software": "software"}[trade]
    e, own = spec["electronics"], [a for a in spec["requirements"] if (a.get("test") or {}).get("method") == method]
    places = {d["component"] for d in e["devices"] if d.get("component")}
    identifiers = {*(d["id"] for d in e["devices"]), *(d["component"] for d in e["devices"] if d.get("component")), *(a["id"] for a in own)}
    z = ["\n\n# Extract for this step. If something is missing, use look_up instead of reading whole files.",
         "## The product\n" + f"{spec['designation']}: {spec['dest']}",
         f"## Requirements you have to meet\n{json.dumps(own, **COMPACT)}",
         "## Electronics, binding for circuit, software and mechanics\n" + json.dumps(e, **COMPACT),
         *(["## Software, binding\n" + json.dumps(spec["software"], **COMPACT)] if spec.get("software") else []),
         "## Where the devices sit, with the room they have\n" + json.dumps([k for k in spec.get("components") or [] if k["id"] in places], **COMPACT),
         "## Subassemblies\n" + "\n".join(f"- {b['id']} {b['name']}: {', '.join(b['components'])}. Interfaces: {b['interfaces']}" for b in spec.get("subassemblies") or []),
         "## All other requirements in short\n" + "\n".join(f"- {a['id']} {a['text']}" for a in spec["requirements"] if a not in own),
         "## Assumptions and notes\n" + "\n".join(f"- {x}" for x in [*spec["assumptions"], *(spec.get("notes") or [])]),
         "## From the analysis\n" + analysis_for(version.text("analysis.md"), identifiers)]
    if trade == "software" and version.has("circuit.json"):
        parts = (version.data("circuit.json") or {}).get("parts") or []
        z.append("## Parts of the circuit\n" + "\n".join(f"- {p['ref']} {p['name']} {p.get('value', '')} ({p['device']})" for p in parts))
    return "\n\n".join(z) + rule_part(version)


def for_whole(version, state, measurement=None, components=()) -> str:
    """Extract for final assembly, changes and rework."""
    spec, code = version.data("spec.json"), version.text("model.py")
    ks = set(components)
    z = ["\n\n# Extract for this step. If something is missing, use look_up instead of reading whole files.",
         "## Subassemblies\n" + "\n".join(f"- {b['id']} {b['name']}: {b['task']} Parts: "
                                       + ", ".join(f"{k['id']} {k['name']}" for k in spec["components"] if k["id"] in b["components"]) for b in spec.get("subassemblies") or []),
         "## Requirements\n" + "\n".join(f"- {a['id']} {a.get('reference') or 'System'}: {a['text']}" + "".join(f" [{specification.scenario_text(s)}]" for s in a.get("scenarios") or []) for a in spec["requirements"]),
         "## Parameters\n" + ", ".join(f"{p['name']} = {p['value']:g}" for p in spec["parameter"])]
    if all_dimensions := dimensions(spec):
        z.append("## Main dimensions, binding. metrics() measures each one under its name\n" + all_dimensions)
    if ks:
        z.append("## Affected components\n" + json.dumps([k for k in spec.get("components") or [] if k["id"] in ks], **COMPACT))
    return "\n\n".join(z) + rule_part(version) + _code_and_state(code, ks, state, measurement, None)


def _code_and_state(code, ks, state, measurement, group):
    t = "\n\n## Outline of model.py\n" + outline_(code) + "\n\n## Related code\n```python\n" + code_for(code, ks) + "\n```"
    if memos := state.get("memos"):
        t += "\n\n## What was created in the previous steps\n" + "\n".join(f"- {k}: {v}" for k, v in memos.items())
    if measurement:
        t += "\n\n## Last measurement\n" + execution.report(measurement, group)
    return t
