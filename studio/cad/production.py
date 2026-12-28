"""Production sheets for sheet metal and profile parts: flat pattern with bend lines, and profile cross-section with length.

For the blank there is also a pure laser DXF at scale 1:1 (layers section, bend_part, without frame).
"""
from __future__ import annotations

import os
import tempfile

import ezdxf
from ezdxf.tools import standards
from drawing import (PAGES, MARGIN, MARGIN_L, SCALES, SF_B, SF_H, dimensioning_overall, dimstyle_override, edges_bbox,
                       annotate_circles, stroke, new_doc_document, project_to, project_to_iso, frame, rendering, scale_txt, title_block, text)


def _doc():
    doc = ezdxf.new("R2010")
    doc.units = 4
    standards.setup_linetypes(doc)
    standards.setup_dimstyles(doc)
    for name, lw, lt, f in (("section", 50, "Continuous", 7), ("bend_part", 25, "CENTER", 5), ("centre_lines", 18, "CENTER", 8),
                            ("dimensioning", 18, "Continuous", 7), ("text", 25, "Continuous", 7), ("frame", 50, "Continuous", 7),
                            ("title_block", 35, "Continuous", 7), ("hatching", 13, "Continuous", 8)):
        doc.layers.add(name, lineweight=lw, linetype=lt, color=f)
    doc.header["$LTSCALE"] = 0.4
    return doc


def _contour(msp, a, f):
    """f maps model points to drawing points, the scale follows from it."""
    m = abs(f(1, 0)[0] - f(0, 0)[0])
    msp.add_lwpolyline([f(*p) for p in a["outline"]], close=True, dxfattribs={"layer": "section"})
    for x, y, d in a["circles"]:
        msp.add_circle(f(x, y), d / 2 * m, dxfattribs={"layer": "section"})
    for x, y, b, h in a["rectangles"]:
        msp.add_lwpolyline([f(x, y), f(x + b, y), f(x + b, y + h), f(x, y + h)], close=True, dxfattribs={"layer": "section"})
    for _, p, q in a["bend_lines"]:
        msp.add_line(f(*p), f(*q), dxfattribs={"layer": "bend_part"})


def flat_pattern(k, form, title, number, meta, out_base):
    """Sheet with flat pattern, bend table, rule check and isometric view, plus <out_base>_laser.dxf."""
    a = k.flat_pattern()
    laser = _doc()
    _contour(laser.modelspace(), a, lambda x, y: (x, y))
    laser.saveas(out_base + "_laser.dxf")
    xs, ys = [p[0] for p in a["outline"]], [p[1] for p in a["outline"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    rules = k.rules()
    tab_h = 6 * (len(k.flanges) + 1) + 5 * len(rules) + 14
    for name, page in list(PAGES.items())[1:]:
        s = next((s for s in SCALES if s <= 2 and (x1 - x0) * s <= page[0] - MARGIN_L - MARGIN - SF_B - 44 and (y1 - y0) * s <= page[1] - 2 * MARGIN - 60), None)
        if s and (s >= 0.1 or name == "A1"):
            break
    if not s:
        raise RuntimeError("Flat pattern does not fit on any sheet")
    iso = project_to_iso(form)
    iu, iv, iu2, iv2 = edges_bbox(iso)
    station = page[1] - 2 * MARGIN - SF_H - tab_h - 26
    iso_s = next((f for f in SCALES if (iu2 - iu) * f <= SF_B - 20 and (iv2 - iv) * f <= station), None)
    geom = {}
    if iso_s:
        from build123d import Compound
        geom["visible"] = [Compound(children=list(iso)).scale(iso_s).translate((page[0] - MARGIN - SF_B / 2 - (iu + iu2) / 2 * iso_s, page[1] - MARGIN - 12 - iv2 * iso_s, 0))]
    tmp = tempfile.mktemp(suffix=".dxf")
    doc = new_doc_document(geom, tmp)
    os.remove(tmp)
    for l in ("section", "bend_part"):
        doc.layers.add(l, lineweight=50 if l == "section" else 25, linetype="Continuous" if l == "section" else "CENTER")
    msp = doc.modelspace()
    frame(msp, page)
    title_block(msp, page, dict(meta, plot_scale=scale_txt(s), sheet_size=f"{name}", number=number + "-Z", designation=title))
    wide_free = page[0] - MARGIN_L - MARGIN - SF_B
    xo = MARGIN_L + 24 + max(0, (wide_free - 44 - (x1 - x0) * s) / 2)
    yo = MARGIN + 30 + max(0, (page[1] - 2 * MARGIN - 60 - (y1 - y0) * s) / 2)
    f = lambda x, y: (xo + (x - x0) * s, yo + (y - y0) * s)  # noqa: E731
    _contour(msp, a, f)
    text(msp, f"Flat pattern, view of the inside of the base, t = {k.thickness:g} mm", MARGIN_L + 6, page[1] - MARGIN - 8, h=3.5)
    ov = dimstyle_override(s)
    kw = {"dimstyle": "EZDXF", "override": ov, "dxfattribs": {"layer": "dimensioning"}}
    dimensioning_overall(msp, s, xo, yo, x0, y0, x1, y1)
    # Bend lines from the edge of the blank
    ya, xa = f(0, y0)[1] - 8, f(x1, 0)[0] + 8
    counterbore = sorted(p[0] for n, p, q in a["bend_lines"] if n in ("left", "right"))
    horiz = sorted(p[1] for n, p, q in a["bend_lines"] if n in ("bottom", "top"))
    chain = [x0, *counterbore]
    for u, v in zip(chain, chain[1:]):
        msp.add_linear_dim(base=(0, ya), p1=f(u, y0), p2=f(v, y0), **kw).render()
    chain = [y0, *horiz]
    for u, v in zip(chain, chain[1:]):
        msp.add_linear_dim(base=(xa, 0), p1=f(x1, u), p2=f(x1, v), angle=90, **kw).render()
    # Hole positions as coordinates from the bottom left of the blank, one dimension per diameter
    je = {}
    for x, y, d in a["circles"]:
        je.setdefault(round(d, 3), []).append((x, y))
        cx, cy = f(x, y)
        e = d / 2 * s + 2
        stroke(msp, (cx - e, cy), (cx + e, cy), "centre_lines")
        stroke(msp, (cx, cy - e), (cx, cy + e), "centre_lines")
    for d, pnt in je.items():
        p = max(pnt, key=lambda q: (q[1], q[0]))
        msp.add_diameter_dim(center=f(*p), radius=d / 2 * s, angle=45, text=f"{len(pnt)}× <>" if len(pnt) > 1 else "<>", dimstyle="EZDXF",
                             override=ov | {"dimtad": 0}, dxfattribs={"layer": "dimensioning"}).render()
    num = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")  # noqa: E731
    foot = ["Hole centres x | y from bottom left corner of blank"] if je else []
    for d, pnt in list(je.items())[:4]:
        places = [f"{num(x - x0)} | {num(y - y0)}" for x, y in sorted(pnt)]
        foot.append(f"Ø{num(d)}:  " + ";  ".join(places[:6]) + (";  for more see laser DXF" if len(places) > 6 else ""))
    for i, r in enumerate(a["rectangles"][:3]):
        foot.append(f"Cut-out {i + 1}: {num(r[2])} × {num(r[3])}, bottom left corner at x = {num(r[0] - x0)}, y = {num(r[1] - y0)}")
    for i, t in enumerate(foot[:7]):
        text(msp, t, MARGIN_L + 6, MARGIN + 3 + 4.2 * (min(len(foot), 7) - 1 - i), h=2.5)
    # Bend table and rules above the title block
    tx, ty = page[0] - MARGIN - SF_B + 2, MARGIN + SF_H + 4
    item_rows = [f"{'ok' if ok else 'VIOLATED'}   {n}: actual {num(actual)}, target {num(target)}" for n, actual, target, ok in rules]
    for i, z in enumerate(reversed(item_rows)):
        text(msp, z, tx, ty + 5 * i, h=2.5)
    ty += 5 * len(item_rows) + 1
    text(msp, "Rule check with common guide values, to be agreed with the sheet metal supplier", tx, ty, h=2.5)
    ty += 8
    head = [("Bend", "Outside height", "Angle", "Inside radius", "Deduction")]
    verk = num(2 * k.zone - k.arc)
    rows = head + [(n, num(k.flanges[n]), "90° towards viewer", num(k.radius), verk) for n, _, _ in a["bend_lines"]]
    for i, z in enumerate(reversed(rows if k.flanges else [("No bend, flat blank",)])):
        for j, w in enumerate(z):
            text(msp, w, tx + (0, 28, 58, 92, 126)[j], ty + 6 * i, h=2.5)
        stroke(msp, (tx - 2, ty + 6 * i - 1.5), (tx + SF_B - 2, ty + 6 * i - 1.5))
    doc.saveas(out_base + ".dxf")
    rendering(doc, page, out_base + ".pdf", out_base + ".png")


def profile(form, q, title, number, meta, out_base):
    """Bar part: cross-section large and hatched, below it the view with length and holes.

    q: {"axis": "x"|"y"|"z", "position": mm (default centre), "mass": [{"start": [u, v], "end": [u, v], "direction": "h"|"v", "distance": paper mm}]}
    Cross-section coordinates u, v: axis x -> (y, z), axis y -> (x, z), axis z -> (x, y).
    """
    from build123d import Axis, Compound, Plane, Rectangle, extrude
    bb = form.bounding_box()
    axis = q["axis"].upper()
    position = q.get("position", (getattr(bb.min, axis) + getattr(bb.max, axis)) / 2)
    level = {"X": Plane.YZ, "Y": Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)), "Z": Plane.XY}[axis]
    level = level.offset(-position if axis == "Y" else position)
    # Cut a thin slice and place its end face in the drawing plane
    faces = []
    washer_disc = form & (extrude(level * Rectangle(9999, 9999), amount=-1))
    for solid in (washer_disc if isinstance(washer_disc, (list, tuple)) else [washer_disc]):
        for fl in solid.faces():
            c = level.to_local_coords(fl.center())
            if abs(c.Z) < 1e-6 and abs(fl.normal_at().dot(level.z_dir)) > 0.99:
                faces.append(level.to_local_coords(fl))
    if not faces:
        raise ValueError("Profile section hits no material")
    g = Compound(children=faces).bounding_box()
    page = PAGES["A3"]
    b, h = g.size.X, g.size.Y
    s = next(s for s in SCALES if b * s <= 180 and h * s <= 118)
    view = {"X": "in_front", "Y": "left", "Z": "in_front"}[axis]
    vis, _ = project_to(form, view, False)
    if axis == "Z":   # draw upright bars lying down
        vis = [Compound(children=list(vis)).rotate(Axis.Z, 90)]
        edges = list(vis[0].edges())
    else:
        edges = list(vis)
    u0, v0, u1, v1 = edges_bbox(edges)
    sl = next(s for s in SCALES if (u1 - u0) * s <= 345 and (v1 - v0) * s <= 55)
    xl, yl = MARGIN_L + 22, MARGIN + SF_H + 32
    xo, yo = MARGIN_L + 30, page[1] - MARGIN - 26 - h * s
    geom = {"visible": [Compound(children=edges).scale(sl).translate((xl - u0 * sl, yl - v0 * sl, 0))]}
    tmp = tempfile.mktemp(suffix=".dxf")
    doc = new_doc_document(geom, tmp)
    os.remove(tmp)
    doc.layers.add("hatching", lineweight=13)
    msp = doc.modelspace()
    frame(msp, page)
    title_block(msp, page, dict(meta, plot_scale=scale_txt(s), sheet_size="A3 landscape", number=number, designation=title))
    f = lambda u, v: (xo + (u - g.min.X) * s, yo + (v - g.min.Y) * s)  # noqa: E731
    for fl in faces:
        ha = msp.add_hatch(dxfattribs={"layer": "hatching"})
        ha.set_pattern_fill("ANSI31", scale=0.6)
        for w in [fl.outer_wire(), *fl.inner_wires()]:
            pnt = []
            for e in w.order_edges():
                n = 1 if e.geom_type.name == "LINE" else 16
                pnt += [f((e @ (i / n)).X, (e @ (i / n)).Y) for i in range(n)]
            msp.add_lwpolyline(pnt, close=True, dxfattribs={"layer": "visible"})
            ha.paths.add_polyline_path(pnt, is_closed=True)
    text(msp, f"Cross-section {scale_txt(s)}", MARGIN_L + 6, page[1] - MARGIN - 8, h=3.5)
    text(msp, f"View {scale_txt(sl)}", MARGIN_L + 6, yl + (v1 - v0) * sl + 16, h=3.5)
    dimensioning_overall(msp, s, xo, yo, g.min.X, g.min.Y, g.max.X, g.max.Y)
    ov = dimstyle_override(s)
    for m in q.get("mass", []):
        a, c = f(*m["start"]), f(*m["end"])
        d, horiz = m.get("distance", 8), m.get("direction", "h") == "h"
        msp.add_linear_dim(base=(a[0], (max if d > 0 else min)(a[1], c[1]) + d) if horiz else ((max if d > 0 else min)(a[0], c[0]) + d, a[1]),
                           p1=a, p2=c, angle=0 if horiz else 90, dimstyle="EZDXF", override=ov, dxfattribs={"layer": "dimensioning"}).render()
    dimensioning_overall(msp, sl, xl, yl, u0, v0, u1, v1, left=False)
    annotate_circles(msp, sl, xl, yl, u0, v0, u1, v1, edges, set())
    if q.get("note"):
        text(msp, q["note"], MARGIN_L + 6, yl - 14, h=3.5)
    for i, t in enumerate(["All dimensions in mm", f"General tolerances {meta['tolerance']}", "Edges ISO 13715: -0.3", "GENERATED AUTOMATICALLY – check drawing before production"]):
        text(msp, t, MARGIN_L + 4, MARGIN + 4 + 4.2 * (3 - i), h=2.5)
    doc.saveas(out_base + ".dxf")
    rendering(doc, page, out_base + ".pdf", out_base + ".png")
