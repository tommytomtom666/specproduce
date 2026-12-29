"""Findings on a finished model: what is in the STEP file, what is in the DXF, do the two match?

Usage: python -I findings.py <folder with original.step and any number of .dxf>
Writes findings.json (for the app), findings.md (for humans and agent) and the 3D mesh. Without a language model.
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

r2 = lambda x: round(x + 0.0, 2)  # noqa: E731
v3 = lambda v: [r2(v.X), r2(v.Y), r2(v.Z)]  # noqa: E731
AXES = "xyz"


def lies_step(file):
    """[(name from the STEP file, body)] in installed position."""
    from build123d import import_step
    root, out = import_step(str(file)), []

    def go(n, name):
        name = (getattr(n, "label", "") or "").strip() or name
        children = list(getattr(n, "children", ()) or ())
        if children:
            for k in children:
                go(k, name)
        else:
            out.extend((name, s) for s in n.solids())
    go(root, "")
    all_items = root.solids()
    if len(out) != len(all_items):   # Tree incomplete: rather without names than with missing bodies
        out = [("", s) for s in all_items]
    if not out:
        raise ValueError("The STEP file contains no solid body, only faces or lines")
    return out


def identifier(s):
    """Features of the shape, independent of location and rotation. Mirror images have the same ones."""
    from build123d import CenterOf
    m = s.center(CenterOf.MASS)
    return s.volume, s.area, sorted((f.center(CenterOf.MASS) - m).length for f in s.faces())


def equal(a, b):
    return len(a[2]) == len(b[2]) and abs(a[0] - b[0]) <= 1e-4 * a[0] and abs(a[1] - b[1]) <= 1e-4 * a[1] and all(abs(x - y) < 0.05 for x, y in zip(a[2], b[2]))


def group_items(solid):
    """[[(name, body), ...], ...] with identical parts in one group, in the order of the STEP file."""
    groups = []
    for name, s in solid:
        k = identifier(s)
        for head, g in groups:
            if equal(head, k):
                g.append((name, s))
                break
        else:
            groups.append((k, [(name, s)]))
    return [g for _, g in groups]


def axis(v):
    """'x' for a direction along a main axis, otherwise the vector."""
    for i, c in enumerate((v.X, v.Y, v.Z)):
        if abs(abs(c) - 1) < 1e-6:
            return AXES[i]
    return [round(v.X, 4), round(v.Y, 4), round(v.Z, 4)]


def bores(s):
    """Cylindrical faces with diameter, axis, position and length. Inside means hole, outside means pin or rounding, below 350 degrees it is a radius."""
    from build123d import GeomType
    out = []
    for f in s.faces():
        if f.geom_type != GeomType.CYLINDER:
            continue
        ax = f.axis_of_rotation
        m = f.center()
        position = ax.position + ax.direction * (m - ax.position).dot(ax.direction)
        length = max((abs((a.position_at(0) - b.position_at(0)).dot(ax.direction)) for a in f.edges() for b in f.edges()), default=0)
        point = f.position_at(0.5, 0.5)
        inner = f.normal_at(point).dot(point - (ax.position + ax.direction * (point - ax.position).dot(ax.direction))) < 0
        angle = f.area / (f.radius * length) if length > 1e-6 else 2 * math.pi
        out.append({"d": r2(2 * f.radius), "axis": axis(ax.direction), "centre": v3(position), "length": r2(length), "inner": bool(inner), "angle": round(math.degrees(angle))})
    return out


def plate(s):
    """Flat part of uniform thickness: {thickness, axis, outline, openings} or None. Machining that does not go through is listed under rest_mm3."""
    from build123d import GeomType
    levels = [f for f in s.faces() if f.geom_type == GeomType.PLANE]
    if not levels:
        return None
    large = max(levels, key=lambda f: f.area)
    n = large.normal_at()
    against = [f for f in levels if abs(f.normal_at().dot(n) + 1) < 1e-6]
    if not against:
        return None
    t = max(abs((f.center() - large.center()).dot(n)) for f in against)
    rest = large.area * t - s.volume
    if t < 1e-3 or abs(rest) > 0.03 * s.volume or t > 0.5 * math.sqrt(large.area):
        return None
    a = axis(n)
    return {"thickness": r2(t), "normal": a, "outline": contours(large.outer_wire(), a), "openings": [contours(w, a) for w in large.inner_wires()],
            "rest_mm3": round(rest)}


def contours(w, normal):
    """Contour as text, in the two coordinates of the plate plane if it lies on a main plane."""
    from build123d import GeomType
    travel = AXES.index(normal) if isinstance(normal, str) else None
    p = lambda q: "(" + ", ".join(f"{c:g}" for i, c in enumerate(v3(q)) if i != travel) + ")"  # noqa: E731
    edges = list(w.order_edges() if hasattr(w, "order_edges") else w.edges())
    if len(edges) == 1 and edges[0].geom_type == GeomType.CIRCLE:
        return f"circle Ø{2 * edges[0].radius:g} around {p(edges[0].arc_center)}"
    parts = []
    for e in edges[:80]:
        a, b = e @ 0, e @ 1
        if e.geom_type == GeomType.CIRCLE:
            parts.append(f"arc R{r2(e.radius):g} around {p(e.arc_center)} {p(a)}→{p(b)}")
        elif e.geom_type == GeomType.LINE:
            parts.append(f"{p(a)}→{p(b)}")
        else:
            parts.append(f"{e.geom_type.name} {p(a)}→{p(b)}")
    return "; ".join(parts) + (f"; … {len(edges) - 80} more" if len(edges) > 80 else "")


def faces(s, at_most=60):
    """All faces of a part that is not a plate: type, position, bounding box."""
    out = []
    for f in sorted(s.faces(), key=lambda f: -f.area)[:at_most]:
        b = f.bounding_box()
        z = {"kind": f.geom_type.name, "start": v3(b.min), "end": v3(b.max)}
        if f.geom_type.name == "TORUS":
            try:
                z["radii"] = [r2(f.radii[0]), r2(f.radii[1])]
            except Exception:
                pass
        out.append(z)
    return out


def parts(groups):
    out = []
    for nr, group in enumerate(groups, 1):
        name, s = group[0]
        if len(group) > 1:   # "Side 1", "Side 2": common name without the running number
            name = re.sub(r"[\s:_-]*\d+$", "", name) or name
        b = s.bounding_box()
        z = {"nr": f"T{nr:02d}", "name": name, "qty": len(group), "volume_mm3": round(s.volume, 1), "envelope": v3(b.size),
             "positions": [{"min": v3(x.bounding_box().min), "max": v3(x.bounding_box().max)} for _, x in group][:60], "cylinder": bores(s)[:80]}
        if pl := plate(s):
            z |= {"form": "plate", "plate": pl}
        else:
            z |= {"form": "misc", "faces": faces(s)}
        out.append(z)
    return out


# ---------------------------------------------------------------- Drawing
def lies_dxf(file):
    """Dimensions, texts and drawing frame of a DXF. Everything in the units the drafter used."""
    import ezdxf
    from ezdxf import recover
    try:
        doc = ezdxf.readfile(file)
    except ezdxf.DXFStructureError:
        doc, _ = recover.readfile(file)
    mass, texts = [], []
    for space in doc.layouts:
        for e in space:
            t = e.dxftype()
            if t == "DIMENSION":
                m = e.get_measurement()
                # Drawings in paper units carry the scale in the dimension style
                value = abs(m) * (1 if e.dimtype in (2, 5) else abs(e.override().get("dimlfac", 1) or 1)) if isinstance(m, (int, float)) else None
                own = without_formats(e.dxf.get("text", ""))
                # Text entered by hand takes precedence over the measured value, the drafter set it deliberately
                if own and own not in ("<>", ""):
                    num = re.search(r"\d+(?:[.,]\d+)?", own.replace("<>", ""))
                    if "<>" not in own and num:
                        value = float(num[0].replace(",", "."))
                if value is not None:
                    kind = {0: "linear", 1: "linear", 2: "angle", 3: "diameter", 4: "radius", 5: "angle"}.get(e.dimtype, "misc")
                    mass.append({"value": r2(value), "kind": kind, "text": own if own != "<>" else ""})
            elif t in ("TEXT", "MTEXT", "ATTRIB"):
                s = (e.plain_text() if hasattr(e, "plain_text") else e.dxf.text).strip()
                if s:
                    texts.append(" ".join(s.split()))
            elif t == "INSERT":
                texts += [a.dxf.text.strip() for a in e.attribs if a.dxf.text.strip()]
    return {"file": Path(file).name, "mass": mass, "texts": list(dict.fromkeys(texts))[:250], "unit": {1: "inch", 4: "mm", 5: "cm", 6: "m"}.get(doc.header.get("$INSUNITS", 0), "not specified")}


def without_formats(text):
    return re.sub(r"\\[A-Za-z][^;\\]*;|[{}]", "", text or "").replace("%%c", "Ø").strip()


def model_mass(solid):
    """All distances that occur on the model: distances between corners, circle centres and bounding boxes per axis over the whole, plus diameters and radii."""
    from build123d import GeomType
    positions, round_no = [set(), set(), set()], set()
    for _, s in solid:
        b = s.bounding_box()
        for q in [b.min, b.max, (b.min + b.max) / 2, *[v.center() for v in s.vertices()]]:
            for i, c in enumerate((q.X, q.Y, q.Z)):
                positions[i].add(round(c, 2))
        for e in s.edges():
            if e.geom_type == GeomType.CIRCLE:
                round_no |= {round(e.radius, 2), round(2 * e.radius, 2)}
                for i, c in enumerate((e.arc_center.X, e.arc_center.Y, e.arc_center.Z)):
                    positions[i].add(round(c, 2))
            elif e.geom_type == GeomType.LINE:
                round_no.add(round(e.length, 2))
        round_no |= {round(x, 2) for f in s.faces() if f.geom_type == GeomType.CYLINDER for x in (f.radius, 2 * f.radius)}
    return [sorted(x)[:3000] for x in positions], round_no


def sync(dxf, solid, clearance=0.06):
    """Which dimensions of the drawing do not exist on the model? Round numbers in the drawing may be rounded."""
    positions, round_no = model_mass(solid)
    segments = {round(b - a, 1) for x in positions for i, a in enumerate(x) for b in x[i:]} | {round(x, 1) for x in round_no}
    without = []
    for d in dxf:
        for m in d["mass"]:
            if m["kind"] == "angle":
                continue
            w, tol = m["value"], 0.5 if m["value"] == int(m["value"]) and m["text"] else clearance
            near = [round(w + k / 10, 1) for k in range(-6, 7)]
            if not any(x in segments and abs(x - w) <= tol + 0.05 for x in near):
                without.append({"file": d["file"], "value": w, "kind": m["kind"]})
    return without


# ---------------------------------------------------------------- Report
def as_md(b):
    num = lambda x: f"{x:g}"  # noqa: E731
    times = lambda h: " × ".join(num(x) for x in h)  # noqa: E731
    z = [f"# Findings: {b['name']}", "", f"{b['solid']} bodies, {len(b['parts'])} different parts, bounding box {times(b['envelope'])} mm, "
         f"Position of {b['min']} to {b['max']}.", "", "Measured by the app on the uploaded files. Coordinates in mm as in the STEP file.", "", "## Parts", "",
         "| No. | Name in the STEP file | Qty | Bounding box | Shape |", "|---|---|---|---|---|"]
    for t in b["parts"]:
        form = f"Plate {num(t['plate']['thickness'])} mm" if t["form"] == "plate" else "free-form"
        z.append(f"| {t['nr']} | {t['name'] or '–'} | {t['qty']} | {times(t['envelope'])} | {form} |")
    for t in b["parts"]:
        z += ["", f"### {t['nr']} {t['name']}", "", f"Volume {num(t['volume_mm3'])} mm³. Positions (min to max): " + "; ".join(f"{x['min']} to {x['max']}" for x in t["positions"][:12])
              + (f"; … total {t['qty']}" if t["qty"] > 12 else "") + ". The details apply to the first instance."]
        if t["form"] == "plate":
            p = t["plate"]
            z += ["", f"- Thickness {num(p['thickness'])} mm, normal {p['normal']}", f"- Outline: {p['outline']}"]
            z += [f"- Cut-out: {x}" for x in p["openings"][:40]]
            if abs(p["rest_mm3"]) > 1:
                z.append(f"- Machining that does not go through, total {p['rest_mm3']} mm³ compared with the plain plate")
        else:
            z += [""] + [f"- {f['kind']} {f['start']} to {f['end']}" + (f", radii {f['radii']}" if "radii" in f else "") for f in t["faces"]]
        circular = Counter((x["d"], "Hole" if x["inner"] else "outside", x["angle"] >= 350, str(x["axis"])) for x in t["cylinder"])
        for (d, wo, full, a), n in sorted(circular.items(), key=str):
            places = [x for x in t["cylinder"] if (x["d"], "Hole" if x["inner"] else "outside", x["angle"] >= 350, str(x["axis"])) == (d, wo, full, a)]
            z.append(f"- {n}× " + (f"{wo} Ø{num(d)}" if full else f"Rounding R{num(d / 2)} ({'inner' if wo == 'Hole' else 'outside'})") + f", axis {a}, length {num(places[0]['length'])}: "
                     + ", ".join(str(x["centre"]) for x in places[:16]))
    for d in b["dxf"]:
        w = Counter((m["kind"], m["value"]) for m in d["mass"])
        z += ["", f"## Drawing {d['file']}", "", f"Unit according to the file: {d['unit']}. Dimensions: " + (", ".join((f"{n}× " if n > 1 else "") + {"diameter": "Ø", "radius": "R"}.get(a, "")
              + num(x) + ("°" if a == "angle" else "") for (a, x), n in sorted(w.items(), key=lambda i: -i[0][1])) or "none"), "", "Texts: " + (" | ".join(d["texts"][:120]) or "none")]
    if b["dxf"]:
        z += ["", "## Drawing versus model", "", "All dimensioned distances occur on the model." if not b["without_hits"] else
              "These dimensions of the drawing are not found on the model: " + ", ".join(f"{num(x['value'])} ({x['file']})" for x in b["without_hits"][:40]) + "."]
    return "\n".join(z) + "\n"


def make(folder: Path):
    import worker
    solid = lies_step(folder / "original.step")
    boxes = [s.bounding_box() for _, s in solid]
    lo = [min(getattr(b.min, c) for b in boxes) for c in "XYZ"]
    hi = [max(getattr(b.max, c) for b in boxes) for c in "XYZ"]
    groups = group_items(solid)
    listing = parts(groups)
    dxf = [lies_dxf(d) for d in sorted(folder.glob("*.dxf"))]
    name = (folder / "name.txt").read_text(encoding="utf-8").strip() if (folder / "name.txt").exists() else "Original"
    b = {"name": name, "solid": len(solid), "envelope": [r2(h - t) for t, h in zip(lo, hi)], "min": [r2(x) for x in lo], "max": [r2(x) for x in hi],
         "volume_mm3": round(sum(s.volume for _, s in solid), 1), "parts": listing, "dxf": dxf, "without_hits": sync(dxf, solid) if dxf else []}
    worker.write_scene(folder, {t["nr"]: [s for _, s in g] for t, g in zip(listing, groups)})
    (folder / "findings.md").write_text(as_md(b), encoding="utf-8")
    (folder / "findings.json").write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sandbox
    sandbox.lock_script(sys.argv[1])
    make(Path(sys.argv[1]).resolve())
