"""Building blocks of a design: parts, holes and options as small Python functions on top of model.py, see cad/blocks.py for what stands in them.

A version keeps the blocks it was built with under blocks/. What is being worked on lies as a draft in blocks_draft/ of the design folder and changes nothing until it has been
built as a version and accepted. The specification of a block follows from its code: switch and fields, components, a subassembly and a requirement whose scenarios build the
block at its smallest and largest dimensions. No language model is needed for that.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
from pathlib import Path

import numpy as np

from . import changes, rulebook, specification
from .cad import blocks
from .cad.blocks import OWN, BlockError
from .cad.code_check import check

BASE = "model.py"
DELETED = "deleted.json"
KINDS = {"hole": "Hole", "cutout": "Cut-out", "plate": "Plate with screws"}
LABELS = {"part": "On part", "side": "Side", "from_left": "Distance to the left", "from_right": "Distance to the right", "from_front": "Distance to the front", "from_rear": "Distance to the rear",
          "from_bottom": "Distance to the bottom", "from_top": "Distance to the top", "centre_x": "Offset from the centre", "centre_y": "Offset from the centre", "centre_z": "Offset from the centre",
          "depth_from": "Depth of the wall", "instance": "Instance", "width": "Width", "height": "Height", "thickness": "Thickness", "corner": "Corner radius", "material": "Material", "density": "Density",
          "d": "Diameter", "count": "Number", "spacing": "Spacing", "along": "Direction", "through": "Depth", "name": "Name", "at": "Place", "shape": "Shape"}
ROWS = {"place": "Place", "plate": "Plate", "add": "Part", "drill": "Holes", "cutout": "Cut-outs"}
QUIET = ("at", "depth_from", "side")   # not worth a line of their own on the card


# ---------------------------------------------------------------- Files
def draft(design) -> Path:
    return design.folder / "blocks_draft"


def stored(v) -> dict[str, str]:
    """{name: code} of the blocks this version was built with, in the order in which they are built."""
    return {n: v.text(f"blocks/{n}.py") for n in blocks.names(v.data("spec.json") or {}) if v.has(f"blocks/{n}.py")}


def _deleted(design) -> list[str]:
    d = draft(design) / DELETED
    return json.loads(d.read_text(encoding="utf-8")) if d.exists() else []


def working(design, v) -> dict[str, str]:
    """The blocks as they are being worked on: those of the version, with the drafts on top."""
    gone, out = _deleted(design), stored(v)
    for d in sorted(draft(design).glob("*.py"), key=lambda d: d.stat().st_ctime) if draft(design).exists() else []:
        if d.name != BASE:
            out[d.stem] = d.read_text(encoding="utf-8")
    return {n: c for n, c in out.items() if n not in gone}


def base_code(design, v) -> str:
    d = draft(design) / BASE
    return d.read_text(encoding="utf-8") if d.exists() else v.text(BASE)


def tidy(code: str) -> str:
    return code.replace("\r\n", "\n").rstrip() + "\n"


def save(design, v, name: str, code: str):
    """Keeps the draft, also a faulty one. What equals the version in force is no draft."""
    if name != BASE and not blocks.NAME.fullmatch(name):
        raise BlockError("The name may only contain lowercase letters, digits and _ and must start with a letter")
    code, folder = tidy(code), draft(design)
    file, now = folder / (BASE if name == BASE else f"{name}.py"), v.text(BASE) if name == BASE else stored(v).get(name)
    if now is not None and tidy(now) == code:
        file.unlink(missing_ok=True)
    else:
        folder.mkdir(parents=True, exist_ok=True)
        file.write_text(code, encoding="utf-8")
    _mark(design, [n for n in _deleted(design) if n != name])


def _mark(design, names):
    d = draft(design) / DELETED
    if names:
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_text(json.dumps(names), encoding="utf-8")
    else:
        d.unlink(missing_ok=True)


def delete(design, v, name):
    (draft(design) / f"{name}.py").unlink(missing_ok=True)
    if name in stored(v):
        _mark(design, sorted({*_deleted(design), name}))


def reset(design, name):
    """Back to the state in force."""
    (draft(design) / (BASE if name == BASE else f"{name}.py")).unlink(missing_ok=True)
    _mark(design, [n for n in _deleted(design) if n != name])


def listing(design, v) -> list[dict]:
    """Everything that can be edited, for the left column."""
    now, out = stored(v), []
    for n, code in working(design, v).items():
        try:
            b, error = blocks.read(n, code), ""
        except BlockError as e:
            b, error = None, str(e)
        out.append({"name": n, "label": b.label if b else n, "b": b, "error": error, "state": "new" if n not in now else "changed" if tidy(now[n]) != tidy(code) else ""})
    return out


def changed(design, v) -> bool:
    return any(x["state"] for x in listing(design, v)) or bool(set(_deleted(design)) & set(stored(v))) or tidy(base_code(design, v)) != tidy(v.text(BASE))


# ---------------------------------------------------------------- Specification
def without(spec: dict) -> dict:
    """The specification of the base model alone."""
    own = set(blocks.names(spec))
    groups = [g for g in spec.get("subassemblies") or [] if g["interfaces"].startswith(OWN)]
    parts = {k for g in groups for k in g["components"]}
    return spec | {"parameter": [p for p in spec["parameter"] if blocks.owner(spec, p["name"]) not in own],
                   "requirements": [a for a in spec["requirements"] if not a["source"].startswith(OWN)],
                   "components": [k for k in spec.get("components") or [] if k["id"] not in parts],
                   "subassemblies": [g for g in spec.get("subassemblies") or [] if g not in groups]}


def _free(taken, prefix, digits):
    nr = max([int(x[1:]) for x in taken if x[1:].isdecimal()] or [0]) + 1
    return f"{prefix}{nr:0{digits}d}"


def derive(spec: dict, codes: dict[str, str], collision=0.0, rules=()) -> dict:
    """spec.json with exactly these blocks. BlockError names the file and the line."""
    out, ids = without(spec), {k["name"]: k["id"] for k in spec.get("components") or []}
    read = {}
    for n, code in codes.items():
        try:
            read[n] = blocks.read(n, code)
        except BlockError as e:
            raise _where(e, n) from None
    taken = {p["name"] for p in out["parameter"]} | {d["name"] for d in out.get("main_dimensions") or []}
    names, first = {k["name"] for k in out["components"]}, not out["components"]
    for n, b in read.items():
        if other := next((o for o in read if o != n and (o.startswith(n + "_") or b.name == o)), None):
            raise _where(BlockError(f"The names {n} and {other} are too similar, the fields would be mixed up. Please choose another name"), n)
        if double := sorted(taken & set(b.parameters)):
            raise _where(BlockError(f"{', '.join(double)} already exists in the base model. Please choose another name"), n)
        if b.parts and first:
            raise _where(BlockError("This design is a single part. A building block can drill it, but not add parts to it", b.parts[0]["line"]), n)
        if double := [x for x in b.parts if x["name"] in names]:
            raise _where(BlockError(f"There already is a part called {double[0]['name']}", double[0]["line"]), n)
        if unknown := [k for k in b.controls if k not in {c["id"] for c in out["components"]}]:
            raise _where(BlockError(f"There is no part {', '.join(unknown)} in the base model"), n)
        out["components"] = [c | {"optional": True} if c["id"] in b.controls else c for c in out["components"]]
        parts = []
        for x in b.parts:
            names.add(x["name"])
            used = {k["id"] for k in out["components"]}
            k = ids.get(x["name"]) if ids.get(x["name"]) not in used else None
            parts.append({"id": k or _free(used | set(ids.values()), "K", 2), "name": x["name"], "material": x["material"], "density_kg_m3": x["density"], "kind": "Made part", "colour": "#d2541b", "optional": True})
        out["components"] = [*out["components"], *parts]
        group = _free({g["id"] for g in out["subassemblies"]}, "B", 1) if parts else None
        if parts:
            out["subassemblies"] = [*out["subassemblies"], {"id": group, "name": b.label, "task": b.purpose[:400], "interfaces": OWN + n, "components": [k["id"] for k in parts]}]
        out["parameter"] = [*out["parameter"], {"name": n, "value": float(b.default), "min": 0, "max": 1, "unit": "", "description": b.label, "integer": True},
                            *({"name": f"{n}_{m}", "value": f.value, "min": f.min, "max": f.max, "unit": "" if f.integer else "mm", "description": f.label, "integer": f.integer} for m, f in b.fields.items())]
        out["requirements"] = [*out["requirements"], _requirement(b, [o for o in read if o != n], collision, rules, out["parameter"], group)]
    return out


def _where(e, name):
    e = BlockError(f"blocks/{name}.py" + (f", line {e.line}" if e.line else "") + f": {e}", e.line)
    e.file = name
    return e


def _requirement(b, others, collision, rules, parameter, group) -> dict:
    """Switched on, it has to fit at its smallest and largest dimensions and together with the other blocks. The app builds and measures all of that."""
    then = [{"metric": "collision_mm3", "op": "<=", "limit": max(1.0, float(np.ceil(collision)))}]
    cases = [(f"{b.label}: as set", {b.name: 1})]
    if any(f.min < f.max for f in b.fields.values()):
        cases += [(f"{b.label}: {what} dimensions", {b.name: 1} | {f"{b.name}_{n}": getattr(f, end) for n, f in b.fields.items()}) for what, end in (("smallest", "min"), ("largest", "max"))]
    if others:
        cases.append((f"{b.label}: with all other building blocks", {b.name: 1} | dict.fromkeys(others, 1)))
    if b.default:
        cases.append((f"{b.label}: switched off", {b.name: 0}))
    known = {p["name"]: p["value"] for p in parameter}
    fits = lambda w: not any(r.get("forbid") and rulebook.core.applies(r, known | w) for r in rules if all(q["quantity"] in known | w for q in r["when"]))  # noqa: E731
    return {"id": f"BB-{b.name}", "text": f"{b.label} can be switched on and off and fits at all its dimensions", "kind": "F", "source": OWN + b.name, "level": "Subassembly" if group else "System", "reference": group,
            "test": {"method": "scenario", "description": "The app builds the design with the building block at its smallest and largest dimensions and measures collisions", "why_not_virtual": None},
            "check_spec": None, "scenarios": [{"name": n[:90], "when": w, "then": then} for n, w in cases if fits(w)] or [{"name": cases[0][0], "when": cases[0][1], "then": then}]}


def specification_of(design, v, codes=None) -> dict:
    m = v.data("measurement.json") or {}
    return derive(v.data("spec.json"), working(design, v) if codes is None else codes, (m.get("metrics") or {}).get("collision_mm3") or 0, rulebook.for_(design))


# ---------------------------------------------------------------- Build
def propose(design, v):
    """All drafts as a new version. It is built and checked in full and counts once it is accepted."""
    if not changed(design, v):
        raise ValueError("Nothing has been changed yet.")
    codes, code = working(design, v), base_code(design, v)
    if error := check(code) + [f"blocks/{n}.py: {x}" for n, c in codes.items() for x in check(c, probe=True)]:
        raise ValueError("The code is rejected:\n" + "\n".join(error))
    spec = specification_of(design, v, codes)
    specification.load(json.dumps(spec))
    now, was = stored(v), []
    labels = {x["name"]: x["label"] for x in listing(design, v)}
    was += [f"{labels[n]} added" if n not in now else f"{labels[n]} changed" for n in codes if tidy(now.get(n, "")) != tidy(codes[n])] + [f"{n} removed" for n in now if n not in codes]
    if tidy(code) != tidy(v.text(BASE)):
        was.append("base model changed")
    n = changes.propose(design, v, "Building blocks: " + ", ".join(was), only_parameter=True)
    write(n.folder, codes)
    (n.folder / BASE).write_text(code, encoding="utf-8")
    (n.folder / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    rulebook.pass_along(n)
    return n


def write(folder: Path, codes: dict[str, str]):
    shutil.rmtree(folder / "blocks", ignore_errors=True)
    if codes:
        (folder / "blocks").mkdir(parents=True)
        for n, c in codes.items():
            (folder / "blocks" / f"{n}.py").write_text(c, encoding="utf-8")


def renew(v, force):
    """The base model was specified or written anew: its blocks go on top again. Returns a message if they do not fit."""
    codes, spec = stored(force) if force else {}, v.data("spec.json")
    if not codes or not spec or force.design_id != v.design_id or set(codes) <= set(blocks.names(spec)) and v.has("blocks"):
        return ""
    try:
        new = derive(spec, codes)
    except BlockError as e:
        shutil.rmtree(v.folder / "blocks", ignore_errors=True)
        return f"The building blocks do not fit the new specification and were left out. {e}"
    write(v.folder, codes)
    (v.folder / "spec.json").write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
    return ""


# ---------------------------------------------------------------- Editing the code from the card
def _splice(code, n, text):
    """Replaces the source of a node, everything around it stays as it was, comments too."""
    lines = code.encode().split(b"\n")
    start, end = lines[n.lineno - 1][:n.col_offset], lines[n.end_lineno - 1][n.end_col_offset:]
    return b"\n".join([*lines[:n.lineno - 1], start + text.encode() + end, *lines[n.end_lineno:]]).decode()


def _call(code, line):
    """The call at the top level of the function that starts in this line."""
    f = blocks.function(ast.parse(code))[0]
    for s in f.body:
        c = s.value if isinstance(s, (ast.Expr, ast.Assign)) else None
        if isinstance(c, ast.Call) and c.lineno == line and blocks._method(c) in blocks.CALLS:
            return f, s, c
    raise BlockError("This line can only be changed in the editor", line)


def number(text) -> float | int:
    try:
        x = float(str(text).replace(",", "."))
    except ValueError:
        raise BlockError(f"{text} is not a number") from None
    if not np.isfinite(x):
        raise BlockError(f"{text} is not a number")
    return int(x) if x == int(x) else x


def set_argument(name, code, line, argument, text) -> str:
    """A number or text on the card. If the argument takes a field of the configurator, its standard value is changed there."""
    f, _, c = _call(code, line)
    n = dict(blocks.arguments(c)).get(argument)
    b = blocks.read(name, code)
    if n is None:
        raise BlockError("This line can only be changed in the editor", line)
    if isinstance(n, ast.Name) and n.id in b.fields:
        call = dict(zip([a.arg for a in f.args.args[1:]], f.args.defaults))[n.id]
        n = dict(zip(("label", "value", "min", "max"), call.args)) | {k.arg: k.value for k in call.keywords}
        n, old = n["value"], 0.0
    else:
        try:
            old = ast.literal_eval(n)
        except ValueError:
            raise BlockError("This value is calculated. It can only be changed in the editor", line) from None
    new = _splice(code, n, repr(number(text)) if isinstance(old, (int, float)) else json.dumps(str(text).strip(), ensure_ascii=False))
    blocks.read(name, new)
    return new


def make_adjustable(name, code, line, argument, label, low, high) -> str:
    """A fixed number becomes a field of the configurator: an argument of the function with its limits."""
    f, _, c = _call(code, line)
    n = dict(blocks.arguments(c)).get(argument)
    if not isinstance(n, ast.Constant) or not isinstance(n.value, (int, float)):
        raise BlockError("Only a number that is written out can become a field", line)
    used = {a.arg for a in f.args.args} | {x.id for x in ast.walk(f) if isinstance(x, ast.Name)}
    kind, basis = blocks._method(c), {"d": "diameter"}.get(argument, argument)
    new = next(x for x in (basis, f"{kind}_{basis}", *(f"{basis}_{i}" for i in range(2, 99))) if x not in used)
    text = f'{new}={"count" if argument == "count" else "mm"}({json.dumps(str(label).strip(), ensure_ascii=False)}, {n.value!r}, {number(low)!r}, {number(high)!r})'
    out = _splice(code, n, new)
    last = blocks.function(ast.parse(out))[0].args
    end = last.defaults[-1] if last.defaults else last.args[-1]
    lines = out.encode().split(b"\n")
    row = lines[end.end_lineno - 1]
    indent = b"\n" + b" " * (blocks.function(ast.parse(out))[0].col_offset + len(f"def {f.name}(")) if len(row) + len(text) > 110 else b" "
    lines[end.end_lineno - 1] = row[:end.end_col_offset] + b"," + indent + text.encode() + row[end.end_col_offset:]
    out = b"\n".join(lines).decode()
    blocks.read(name, out)
    return out


def remove_row(name, code, line) -> str:
    f, s, c = _call(code, line)
    if isinstance(s, ast.Assign):
        used = [x.lineno for x in ast.walk(f) if isinstance(x, ast.Name) and x.id == s.targets[0].id and x.lineno > line]
        if used:
            raise BlockError(f"The place is still used in line {used[0]}. Please remove that one first", line)
    if len(f.body) - bool(ast.get_docstring(f)) == 1:
        raise BlockError("This is the last line. Please delete the whole building block", line)
    lines = code.split("\n")
    out = "\n".join(lines[:s.lineno - 1] + lines[s.end_lineno:])
    blocks.read(name, out)
    return out


def short_name(label) -> str:
    text = label.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")[:28].strip("_")
    return text if blocks.NAME.fullmatch(text) else f"block_{text}"[:28].strip("_")


NEW = '''from blocks import block, count, mm


@block({label})
def {name}(a):
'''


def add_row(design, v, into, code, spot, kind, form) -> tuple[str, str]:
    """A click on a flat face: writes the lines into the open block or into a new one. Returns (name, code)."""
    label = (form.get("label") or "").strip()
    if into:
        name, body = into, tidy(code)
    else:
        if len(label) < 2:
            raise BlockError("The building block needs a name")
        name = short_name(label)
        if name in working(design, v):
            raise BlockError(f"There already is a building block {name}")
        body = NEW.format(label=json.dumps(label[:40], ensure_ascii=False), name=name)
    known = {x.id for x in ast.walk(ast.parse(body)) if isinstance(x, ast.Name)} if into else set()
    at = next(x for x in ("at", *(f"at{i}" for i in range(2, 99))) if x not in known)
    q = lambda x: json.dumps(x, ensure_ascii=False)  # noqa: E731
    z = lambda key: repr(number(form.get(key, "")))  # noqa: E731
    place = "".join(f", {n}={number(w)!r}" for n, w in spot["distances"].items())
    rows = [f'{at} = a.place({q(spot["part"])}, side={q(spot["side"])}{place}' + (f', depth_from={spot["depth_from"]:g}' if spot["depth_from"] else "") + (f', instance={spot["instance"]}' if spot["instance"] > 1 else "") + ")"]
    if kind == "plate":
        rows.append(f'a.plate({q((form.get("part_name") or label or "Plate").strip()[:40])}, {at}, width={z("width")}, height={z("height")}, thickness={z("thickness")}, material={q(form.get("material", "").strip() or "Aluminium")}, density={z("density")})')
        if (count := int(number(form.get("count") or 0))) > 0:
            rows.append(f'a.drill({at}, d={z("d")}, count={count}, spacing={z("spacing")})' if count > 1 else f'a.drill({at}, d={z("d")})')
    elif kind == "cutout":
        rows.append(f'a.cutout({at}, width={z("width")}, height={z("height")})')
    elif kind == "hole":
        rows.append(f'a.drill({at}, d={z("d")})')
    else:
        raise BlockError("Please choose what is to be added")
    code = body.rstrip("\n") + "\n" + "".join(f"    {x}\n" for x in rows)
    blocks.read(name, code)
    return name, code


def add_option(design, v, part, label) -> str:
    """A part of the base model becomes a switch. The block only declares it, leaving out the part with its holes is up to model.py."""
    name = short_name(label)
    if name in working(design, v):
        raise BlockError(f"There already is a building block {name}")
    code = f'''from blocks import block


@block({json.dumps(label.strip()[:40], ensure_ascii=False)}, default=True, controls=["{part}"])
def {name}(a):
    """The part comes from model.py, which leaves it out if p["{name}"] is 0."""
'''
    blocks.read(name, code)
    save(design, v, name, code)
    return name


# ---------------------------------------------------------------- What was clicked
def spot(data: dict) -> dict | None:
    """The clicked point on a flat face, as distances to the nearer edges. None on an inclined or curved face."""
    n, p, low, high = (np.array(data[k], float) for k in ("n", "p", "min", "max"))
    if not all(len(x) == 3 and np.isfinite(x).all() for x in (n, p, low, high)) or np.abs(n).max() < 0.999:
        return None
    axis = int(np.abs(n).argmax())
    plus, distances = n[axis] > 0, {}
    for i in {0: (1, 2), 1: (0, 2), 2: (0, 1)}[axis]:
        a, b = p[i] - low[i], high[i] - p[i]
        names = blocks.AXES["xyz"[i]]
        distances[f"from_{names[0] if a <= b else names[1]}"] = round(2 * min(a, b)) / 2
    return {"part": data["part"], "instance": int(data["instance"]), "side": ("+" if plus else "-") + "xyz"[axis], "depth_from": round(float(high[axis] - p[axis] if plus else p[axis] - low[axis]), 2), "distances": distances}


def origin(marks: dict, data: dict) -> dict | None:
    """The block and line that a clicked hole or part comes from. None: from the base model."""
    p, n = (np.array(data[k], float) for k in ("p", "n"))
    for c in reversed((marks or {}).get("cuts", [])):
        if c["part"] != data["part"] or c["instance"] != int(data["instance"]) or abs(n[c["axis"]]) > 0.1:   # the wall of a hole stands across its axis
            continue
        u, w = (i for i in range(3) if i != c["axis"])
        du, dw = abs(p[u] - c["centre"][u]), abs(p[w] - c["centre"][w])
        if "d" in c and abs(np.hypot(du, dw) - c["d"] / 2) <= max(0.3, 0.06 * c["d"]) or "b" in c and (abs(du - c["b"] / 2) < 0.1 and dw <= c["h"] / 2 + 0.1 or abs(dw - c["h"] / 2) < 0.1 and du <= c["b"] / 2 + 0.1):
            return c | {"what": "hole"}
    part = (marks or {}).get("parts", {}).get(data["part"])
    return part | {"what": "part"} if part else None


def card(b: blocks.Block, line=None) -> list[dict]:
    """The rows of the card: every simple line of the block with its numbers. What is calculated is only shown."""
    out = []
    for r in b.rows:
        fields = []
        for a in r.arguments:
            if a.name in QUIET:
                continue
            f = b.fields.get(a.field) if a.field else None
            text = isinstance(a.value, str)
            fields.append({"name": a.name, "label": LABELS.get(a.name, a.name), "code": a.code, "field": f, "value": f.value if f else a.value, "fixed": a.value is None and not f, "text": text,
                           "unit": "" if text or a.name in ("count", "instance") else "kg/m³" if a.name == "density" else "mm",
                           "can": not f and isinstance(a.value, (int, float)) and a.name not in ("density", "instance"), "suggest": _around(a.value) if not f and isinstance(a.value, (int, float)) else None})
        out.append({"line": r.line, "title": ROWS[r.kind], "kind": r.kind, "active": r.line == line, "fields": fields})
    return out


def _around(x):
    return {"min": max(1, round(x * 0.5)) if x > 0 else x - 10, "max": max(2, round(x * 1.5)) if x > 0 else x + 10}
