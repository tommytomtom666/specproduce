"""Short extracts from specification, analysis and code. Every subassembly starts with a fresh conversation and only gets what concerns it."""
import ast
import json
import re

from . import execution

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
    records = {r["id"]: r for r in _rules(version)} | {x.get("id") or x.get("name"): x for input_field in ("requirements", "components", "subassemblies", "parameter") for x in spec.get(input_field) or []}
    for n in names:
        hits = [code[n]] if n in code else []
        hits += [json.dumps(records[n], **COMPACT)] if n in records else []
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


def identifier(spec, group) -> str:
    """Everything that defines a subassembly. Same fingerprint means the code of the previous version still fits."""
    g = next((b for b in spec.get("subassemblies") or [] if b["id"] == group["id"]), None)
    if not g:
        return ""
    ks = set(g["components"])
    return json.dumps([g, [k for k in spec["components"] if k["id"] in ks], [a for a in spec["requirements"] if a.get("reference") in {g["id"], *ks}]], sort_keys=True)


def difference(old, new) -> str:
    """What has changed in the specification, one entry per line. Empty if nothing."""
    z = []
    for input_field, name in (("parameter", "Parameter"), ("subassemblies", "Subassembly"), ("components", "Component"), ("requirements", "Requirement")):
        a, b = ({x.get("id") or x["name"]: x for x in s.get(input_field) or []} for s in (old, new))
        z += [f"- {name} {k} dropped" for k in a if k not in b]
        z += [f"- {name} {k} new: {json.dumps(b[k], **COMPACT)}" for k in b if k not in a]
        for k in b:
            if k in a and a[k] != b[k]:
                fields = [f for f in b[k] if a[k].get(f) != b[k][f]]
                z.append(f"- {name} {k} changed: " + "; ".join(f"{f} {json.dumps(a[k].get(f), ensure_ascii=False)} → {json.dumps(b[k][f], ensure_ascii=False)}" for f in fields))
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
            + json.dumps(_spec_short(version.data("spec.json")), **COMPACT) + "\n\n## analysis.md\n" + version.text("analysis.md") + rule_part(version))


def for_group(version, group, state, measurement=None) -> str:
    """Extract for one subassembly: its requirements, parts and functions, for the others only task and interface."""
    spec, code = version.data("spec.json"), version.text("model.py")
    ks = set(group["components"])
    own = [a for a in spec["requirements"] if a.get("reference") in {group["id"], *ks}]
    system = [f"{a['id']} {a['text']}" for a in spec["requirements"] if a.get("level", "System") == "System"]
    identifiers = {group["id"], *ks, *(a["id"] for a in own)}
    z = ["\n\n# Extract for this step. It contains what concerns the subassembly. If something is missing, use look_up instead of reading whole files.",
         "## Requirements of this subassembly\n" + json.dumps(own, **COMPACT),
         "## Its components\n" + json.dumps([k for k in spec["components"] if k["id"] in ks], **COMPACT),
         "## All subassemblies and interfaces\n" + "\n".join(
             f"- {b['id']} {b['name']}: {b['task']} Interfaces: {b['interfaces']} Parts: "
             + ", ".join(f"{k['id']} {k['name']}" for k in spec["components"] if k["id"] in b["components"]) for b in spec["subassemblies"]),
         "## System requirements that still have to be met\n" + "\n".join(f"- {x}" for x in system),
         "## Parameters\n" + "\n".join(f"- {p['name']} = {p['value']:g} ({p['min']:g} to {p['max']:g} {p.get('unit', 'mm')}): {p['description']}" for p in spec["parameter"]),
         "## From the analysis\n" + analysis_for(version.text("analysis.md"), identifiers)]
    return "\n\n".join(z) + rule_part(version) + _code_and_state(code, ks, state, measurement, group)


def for_whole(version, state, measurement=None, components=()) -> str:
    """Extract for final assembly, changes and rework."""
    spec, code = version.data("spec.json"), version.text("model.py")
    ks = set(components)
    z = ["\n\n# Extract for this step. If something is missing, use look_up instead of reading whole files.",
         "## Subassemblies\n" + "\n".join(f"- {b['id']} {b['name']}: {b['task']} Parts: "
                                       + ", ".join(f"{k['id']} {k['name']}" for k in spec["components"] if k["id"] in b["components"]) for b in spec.get("subassemblies") or []),
         "## Requirements\n" + "\n".join(f"- {a['id']} {a.get('reference') or 'System'}: {a['text']}" for a in spec["requirements"]),
         "## Parameters\n" + ", ".join(f"{p['name']} = {p['value']:g}" for p in spec["parameter"])]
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
