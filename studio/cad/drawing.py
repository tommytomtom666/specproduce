"""2D drawing (DXF with native dimensions, plus PDF and PNG).

Taken from make_drawing.py of the AutoDesignWork plugin (stage 5).
Views according to ISO 5456-2 method 1, scale according to ISO 5455, title block based on ISO 7200.
Limits: no sections, no geometrical tolerances, no surface specifications.
"""
from __future__ import annotations

import math
import os
import tempfile


PAGES = {"A4": (297.0, 210.0), "A3": (420.0, 297.0), "A2": (594.0, 420.0), "A1": (841.0, 594.0)}
SCALES = [10, 5, 2, 1, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01]
MARGIN_L, MARGIN = 20.0, 10.0
SF_B, SF_H = 180.0, 40.0          # Title block
M = 16.0                          # Dimension margin around every view (paper mm)
TXT = 3.5
VIEWS = {
    "in_front": {"dir": (0, -1, 0), "up": (0, 0, 1), "map": lambda x, y, z: (x, z), "name": "Front view"},
    "top": {"dir": (0, 0, 1), "up": (0, 1, 0), "map": lambda x, y, z: (x, y), "name": "Top view"},
    "left": {"dir": (-1, 0, 0), "up": (0, 0, 1), "map": lambda x, y, z: (-y, z), "name": "Side view (left)"},
}


def scale_txt(s):
    return f"{s:g}:1" if s >= 1 else f"1:{1 / s:g}"


# ------------------------------------------------------------------ Projection
def only_visible(shape, look, top):
    """For large assemblies, leaves out the bodies that are completely hidden from this direction.

    Exact hidden line removal would otherwise take minutes.
    """
    from build123d import Compound
    solid = shape.solids()
    if len(solid) < 60:
        return shape
    return Compound(children=[k for k, (m, _) in zip(solid, depth_image(solid, look, top)) if m >= 3])


def depth_image(solid, look, top):
    """Rough depth picture from the triangle mesh. Returns per body (number of pixels in front, one visible point or None)."""
    import numpy as np
    z = np.array(look, float) / np.linalg.norm(look)
    x = np.cross(top, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    triangles, whom = [], []
    for i, k in enumerate(solid):
        p, t = k.tessellate(0.5, 0.5)
        p = np.array([(q.X, q.Y, q.Z) for q in p]) @ np.array([x, y, z]).T
        triangles.append(p[np.array(t)])
        whom.append(np.full(len(t), i))
    d, whom = np.concatenate(triangles), np.concatenate(whom)
    u0, span = d[..., :2].min(axis=(0, 1)), np.ptp(d[..., :2], axis=(0, 1)).max()
    n = 600
    d[..., :2] = (d[..., :2] - u0) / span * (n - 2)
    # Point grid per triangle: along the longest edge and across it, finer than one pixel
    edges = np.linalg.norm(d[:, [1, 2, 0], :2] - d[:, :, :2], axis=2)
    long_ = edges.argmax(axis=1)
    item_row = np.arange(len(d))
    A, B, C = (d[item_row, (long_ + i) % 3] for i in range(3))
    l_max = edges.max(axis=1)
    area = np.abs((B - A)[:, 0] * (C - A)[:, 1] - (B - A)[:, 1] * (C - A)[:, 0])
    na = np.ceil(l_max * 1.3).astype(int) + 1
    nb = np.ceil(area / np.maximum(l_max, 1e-9) * 1.3).astype(int) + 1
    blocks = np.split(item_row, np.flatnonzero(np.diff(np.cumsum(na * nb) // 3_000_000)) + 1)

    def points(block):
        m = na[block] * nb[block]
        i = np.repeat(block, m)
        local = np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m)
        t = ((local % na[i]) / np.maximum(na[i] - 1, 1))[:, None]
        q = ((local // na[i]) / np.maximum(nb[i] - 1, 1))[:, None]
        pnt = (1 - q) * (A[i] + t * (B[i] - A[i])) + q * C[i]
        return np.rint(pnt[:, 1]).astype(np.int64) * n + np.rint(pnt[:, 0]).astype(np.int64), pnt[:, 2], whom[i]

    front, image = np.full(n * n, -np.inf), np.full(n * n, -1)
    for block in blocks:
        px, depth, _ = points(block)
        np.maximum.at(front, px, depth)
    for block in blocks:
        px, depth, who = points(block)
        hits = depth >= front[px] - 0.05
        image[px[hits]] = who[hits]
    res = []
    for i in range(len(solid)):
        pix = np.flatnonzero(image == i)
        if not len(pix):
            res.append((0, None))
            continue
        # The visible pixel closest to the centre of the visible area
        zs = np.stack([pix % n, pix // n], axis=1)
        k = np.abs(zs - zs.mean(axis=0)).sum(axis=1).argmin()
        uv = zs[k] / (n - 2) * span + u0
        res.append((len(pix), tuple(uv[0] * x + uv[1] * y + front[pix[k]] * z)))
    return res


LARGE = 60   # from this many bodies on, the projection uses the triangle mesh


def project_to_mesh(shape, look, top):
    """Visible edges from the triangle mesh. For assemblies with many coincident edges the exact projection takes
    many minutes, the mesh less than a second. Arcs become short lines, not visible at print scale."""
    from build123d import Compound, Edge, Vector
    from nanocct.BRepMesh import BRepMesh_IncrementalMesh
    from nanocct.HLRAlgo import HLRAlgo_Projector
    from nanocct.HLRBRep import HLRBRep_PolyAlgo, HLRBRep_PolyHLRToShape
    from nanocct.gp import gp_Ax2, gp_Dir, gp_Pnt
    z = Vector(*look).normalized()
    x = Vector(*top).cross(z).normalized()
    BRepMesh_IncrementalMesh(shape.wrapped, 0.3, False, 0.3, True)
    algo = HLRBRep_PolyAlgo()
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*z), gp_Dir(*x))))
    algo.Load(shape.wrapped)
    algo.Update()
    shapes = HLRBRep_PolyHLRToShape()
    shapes.Update(algo)
    strokes = {}   # every line once, even if two parts touch along it
    for c in (shapes.VCompound(), shapes.OutLineVCompound()):
        if c is None or c.IsNull():
            continue
        for e in Compound(c).edges():
            ends = sorted((round(q.X, 2), round(q.Y, 2)) for q in (e @ 0, e @ 1))
            if ends[0] != ends[1]:
                strokes[tuple(ends)] = None
    return [Edge.make_line((*a, 0), (*b, 0)) for a, b in strokes]


def project_to(shape, view, with_occluded=True):
    if not with_occluded:
        shape = only_visible(shape, VIEWS[view]["dir"], VIEWS[view]["up"])
        if len(shape.solids()) >= LARGE:
            return project_to_mesh(shape, VIEWS[view]["dir"], VIEWS[view]["up"]), []
    bb = shape.bounding_box()
    large = 10 * max(bb.size.X, bb.size.Y, bb.size.Z, 1)
    v = VIEWS[view]
    org = tuple(large * c for c in v["dir"])
    vis, hid = shape.project_to_viewport(org, v["up"], (0, 0, 0))
    return vis, (hid if with_occluded else [])


def project_to_iso(shape):
    # Large assemblies seen a little more from the front, where they show more
    large = len(shape.solids()) >= LARGE
    x, y, z = (1, -1.6, 0.8) if large else (1, -1, 1)
    shape = only_visible(shape, (x, y, z), (0, 0, 1))
    if large:
        return project_to_mesh(shape, (x, y, z), (0, 0, 1))
    bb = shape.bounding_box()
    g = 10 * max(bb.size.X, bb.size.Y, bb.size.Z, 1)
    vis, _ = shape.project_to_viewport((g * x, g * y, g * z), (0, 0, 1), (0, 0, 0))
    return vis


def edges_bbox(edges):
    from build123d import Compound
    if not edges:
        return 0, 0, 0, 0
    b = Compound(children=list(edges)).bounding_box()
    return b.min.X, b.min.Y, b.max.X, b.max.Y


# ------------------------------------------------------------------ Layout
def layout(sizes, page, s, extra_rects, top_extra=0.0):
    """sizes: dict view -> (w, h) in model mm. Returns dict view -> (x0, y0) on paper or None."""
    W, H = page
    fl, fr, fb, ft = MARGIN_L, W - MARGIN, MARGIN, H - MARGIN
    wF, hF = sizes["in_front"][0] * s, sizes["in_front"][1] * s
    wL = sizes["left"][0] * s
    hT = sizes["top"][1] * s
    x0 = fl + M + 6
    y_top = ft - M - 6 - top_extra
    pos = {"in_front": (x0, y_top - hF), "left": (x0 + wF + 2 * M, y_top - hF), "top": (x0, y_top - hF - 2 * M - hT)}
    rects = {
        "in_front": (pos["in_front"][0] - M - 6, pos["in_front"][1] - M, pos["in_front"][0] + wF + M, pos["in_front"][1] + hF + M + 6 + top_extra),
        "left": (pos["left"][0] - M, pos["left"][1] - M, pos["left"][0] + wL + M, pos["left"][1] + hF + M + 6 + top_extra),
        "top": (pos["top"][0] - M - 6, pos["top"][1] - M, pos["top"][0] + wF + M, pos["top"][1] + hT + M),
    }
    for r in rects.values():
        if r[0] < fl or r[1] < fb or r[2] > fr or r[3] > ft:
            return None
        for e in extra_rects:
            if r[0] < e[2] and e[0] < r[2] and r[1] < e[3] and e[1] < r[3]:
                return None
    return pos, rects


def choose_sheet_page(sizes, extra_h=0.0, top_extra=0.0, columns=1):
    best = None
    for name, page in PAGES.items():
        if best and name in ("A2", "A1") and best[1] >= (0.1 if extra_h else 0.05):
            break   # larger sheets only if it gets too small on A3
        sf = (page[0] - MARGIN - SF_B * columns, MARGIN, page[0] - MARGIN, MARGIN + SF_H + extra_h)
        if sf[3] > page[1] - MARGIN:
            continue   # The bill of materials is taller than the sheet
        for s in SCALES:
            if layout(sizes, page, s, [sf], top_extra):
                if best is None or s > best[1]:
                    best = (name, s)
                break
    if best is None:
        raise RuntimeError("Part does not fit on any sheet – extend the list of scales")
    return best


# ------------------------------------------------------------------ DXF structure
def new_doc_document(geom_layers, tmp):
    """Writes projection edges via build123d.ExportDXF and opens the result with ezdxf."""
    import ezdxf
    from build123d import ExportDXF, LineType
    from ezdxf.tools import standards
    dx = ExportDXF(line_weight=0.5)
    dx.add_layer("visible", line_weight=0.5)
    dx.add_layer("occluded", line_weight=0.25, line_type=LineType.ISO_DASH)
    for layer, shapes in geom_layers.items():
        for sh in shapes:
            dx.add_shape(sh, layer=layer)
    dx.write(tmp)
    doc = ezdxf.readfile(tmp)
    standards.setup_linetypes(doc)
    standards.setup_dimstyles(doc)
    doc.header["$LTSCALE"] = 0.3      # Dash lengths matching 0.25 mm lines (ISO 128-2), also for short edges
    doc.header["$PSLTSCALE"] = 0
    for name, lw, lt in (("centre_lines", 18, "CENTER"), ("dimensioning", 18, "Continuous"), ("text", 25, "Continuous"),
                         ("frame", 50, "Continuous"), ("title_block", 35, "Continuous"), ("item_list", 25, "Continuous")):
        if name not in doc.layers:
            doc.layers.add(name, lineweight=lw, linetype=lt if lt in doc.linetypes else "Continuous")
    return doc


def dimstyle_override(s):
    import ezdxf
    return {"dimlfac": 1 / s, "dimtxt": TXT, "dimasz": 2.5, "dimexe": 1.5, "dimexo": 1.0, "dimgap": 1.0,
            "dimdec": 1, "dimzin": 8, "dimdsep": ord("."), "dimscale": 1, "dimtad": 1, "dimblk": ezdxf.ARROWS.closed_filled}


def text(msp, t, x, y, h=TXT, layer="text", align="BOTTOM_LEFT"):
    from ezdxf.enums import TextEntityAlignment
    e = msp.add_text(str(t), height=h, dxfattribs={"layer": layer})
    e.set_placement((x, y), align=getattr(TextEntityAlignment, align))
    return e


def stroke(msp, a, b, layer="title_block"):
    msp.add_line(a, b, dxfattribs={"layer": layer})


def frame(msp, page):
    W, H = page
    msp.add_lwpolyline([(MARGIN_L, MARGIN), (W - MARGIN, MARGIN), (W - MARGIN, H - MARGIN), (MARGIN_L, H - MARGIN)], close=True,
                       dxfattribs={"layer": "frame"})
    for x, y, x2, y2 in ((W / 2, H - MARGIN, W / 2, H - MARGIN + 5), (W / 2, MARGIN, W / 2, MARGIN - 5),
                         (MARGIN_L, H / 2, MARGIN_L - 5, H / 2), (W - MARGIN, H / 2, W - MARGIN + 5, H / 2)):
        stroke(msp, (x, y), (x2, y2), "frame")   # Centring marks ISO 5457


def fitted(value, h, width):
    """(text, height) so that a long text stays inside its field: smaller letters first, then cut off."""
    value, smallest = str(value), 1.6
    h = min(h, max(smallest, width / (0.75 * max(len(value), 1))))
    at_most = int(width / (0.75 * h))
    return (value if len(value) <= at_most else value[:at_most - 1].rstrip() + "…"), h


def title_block(msp, page, f):
    W, _ = page
    x0, y0 = W - MARGIN - SF_B, MARGIN
    msp.add_lwpolyline([(x0, y0), (x0 + SF_B, y0), (x0 + SF_B, y0 + SF_H), (x0, y0 + SF_H)], close=True, dxfattribs={"layer": "frame"})
    item_rows = [y0 + 10, y0 + 20, y0 + 30]
    for y in item_rows:
        stroke(msp, (x0, y), (x0 + SF_B, y))
    raster = [
        (y0 + 30, [(0, 120, "Description", f["designation"], 5), (120, 180, "Drawing no.", f["number"], TXT)]),
        (y0 + 20, [(0, 60, "Material", f["material"], TXT), (60, 120, "Stock / standard", f["stock"], 2.5), (120, 150, "Mass", f["mass"], TXT), (150, 180, "Scale", f["plot_scale"], TXT)]),
        (y0 + 10, [(0, 60, "General tolerance", f["tolerance"], 2.5), (60, 120, "Projection", "ISO 5456-2 method 1", 2.5), (120, 150, "Sheet", f["sheet_size"], TXT), (150, 180, "Version", f["version"], TXT)]),
        (y0, [(0, 45, "Created", f["created"], 2.5), (45, 90, "Checked", f["checked"], 2.5), (90, 125, "Status", f["status"], 2.5), (125, 180, "Project", f["project"], 2.5)]),
    ]
    for y, fields in raster:
        for a, b, label, value, h in fields:
            if a > 0:
                stroke(msp, (x0 + a, y), (x0 + a, y + 10))
            text(msp, label, x0 + a + 1, y + 7.3, h=1.8)
            value, h = fitted(value, min(h, 4.2), b - a - 3)
            text(msp, value, x0 + a + 1.5, y + 1.6, h=h)


def dimensioning_overall(msp, s, xo, yo, umin, vmin, umax, vmax, top=True, left=True):
    ov = dimstyle_override(s)
    P = lambda u, v: (xo + (u - umin) * s, yo + (v - vmin) * s)  # noqa: E731
    n = 0
    if top:
        a, b = P(umin, vmax), P(umax, vmax)
        msp.add_linear_dim(base=(a[0], a[1] + 10), p1=a, p2=b, dimstyle="EZDXF", override=ov,
                           dxfattribs={"layer": "dimensioning"}).render()
        n += 1
    if left:
        a, b = P(umin, vmin), P(umin, vmax)
        msp.add_linear_dim(base=(a[0] - 10, a[1]), p1=a, p2=b, angle=90, dimstyle="EZDXF", override=ov,
                           dxfattribs={"layer": "dimensioning"}).render()
        n += 1
    return n


def annotate_circles(msp, s, xo, yo, umin, vmin, umax, vmax, edges, already):
    """Holes: centre lines, diameter (once per Ø), hole pattern dimensions. Returns the number of dimensions."""
    from build123d import GeomType
    ov = dimstyle_override(s)
    P = lambda u, v: (xo + (u - umin) * s, yo + (v - vmin) * s)  # noqa: E731
    circles = []
    for e in edges:
        if e.geom_type == GeomType.CIRCLE and e.is_closed:
            c = e.arc_center
            circles.append((round(c.X, 3), round(c.Y, 3), round(e.radius, 3)))
    circles = sorted(set(circles))
    n = 0
    for cu, cv, r in circles:
        pc = P(cu, cv)
        ext = r * s + 2.5
        stroke(msp, (pc[0] - ext, pc[1]), (pc[0] + ext, pc[1]), "centre_lines")
        stroke(msp, (pc[0], pc[1] - ext), (pc[0], pc[1] + ext), "centre_lines")
    to_d = {}
    for cu, cv, r in circles:
        to_d.setdefault(r, []).append((cu, cv))
    for r, pts in to_d.items():
        if r in already:
            continue
        already.add(r)
        cu, cv = max(pts, key=lambda p: (p[1], p[0]))
        pc = P(cu, cv)
        txt = f"{len(pts)}× <>" if len(pts) > 1 else "<>"
        msp.add_diameter_dim(center=pc, radius=r * s, angle=45, text=txt, dimstyle="EZDXF",
                             override=ov | {"dimtad": 0}, dxfattribs={"layer": "dimensioning"}).render()
        n += 1
    # Hole position: chain from the nearer edge to the first hole, then hole spacing
    if circles:
        kw = {"dimstyle": "EZDXF", "override": ov, "dxfattribs": {"layer": "dimensioning"}}
        us, vs = sorted({k[0] for k in circles}), sorted({k[1] for k in circles})
        v_u = min(k[1] for k in circles)
        x_r = max(k[0] for k in circles)
        y_b, x_b = yo - 10, xo + (umax - umin) * s + 10
        for a, b in [(umin, us[0])] + ([(us[0], us[-1])] if len(us) > 1 else []):
            pa = P(a, vmin if a == umin else v_u)
            msp.add_linear_dim(base=(pa[0], y_b), p1=pa, p2=P(b, v_u), **kw).render()
            n += 1
        bottom = vs[0] - vmin <= vmax - vs[-1]
        margin = (vmin, vs[0]) if bottom else (vs[-1], vmax)
        for a, b in [margin] + ([(vs[0], vs[-1])] if len(vs) > 1 else []):
            pa, pb = (P(umax if q in (vmin, vmax) else x_r, q) for q in (a, b))
            msp.add_linear_dim(base=(x_b, pa[1]), p1=pa, p2=pb, angle=90, **kw).render()
            n += 1
    return n


def extra_mass(msp, s, views, records):
    """Functional dimensions from dimensioning.yaml: {view, start:[x,y,z], end:[x,y,z], direction: h|v|a, distance, text, tolerance}"""
    n = 0
    for e in records or []:
        av = views.get(e.get("view", "in_front"))
        if not av:
            continue
        xo, yo, umin, vmin = av
        mp = VIEWS[e.get("view", "in_front")]["map"]
        u1, v1 = mp(*e["start"])
        u2, v2 = mp(*e["end"])
        p1 = (xo + (u1 - umin) * s, yo + (v1 - vmin) * s)
        p2 = (xo + (u2 - umin) * s, yo + (v2 - vmin) * s)
        d = float(e.get("distance", 8))
        ov = dimstyle_override(s)
        tol = e.get("tolerance")
        if tol:
            ov |= {"dimtol": 1, "dimtp": abs(tol[0]), "dimtm": abs(tol[1]), "dimtfac": 0.7}
        direction = e.get("direction", "h")
        kw = {"dimstyle": "EZDXF", "override": ov, "dxfattribs": {"layer": "dimensioning"}}
        if e.get("text"):
            kw["text"] = e["text"]
        if direction == "h":
            msp.add_linear_dim(base=(p1[0], max(p1[1], p2[1]) + d), p1=p1, p2=p2, **kw).render()
        elif direction == "v":
            msp.add_linear_dim(base=(max(p1[0], p2[0]) + d, p1[1]), p1=p1, p2=p2, angle=90, **kw).render()
        else:
            msp.add_aligned_dim(p1=p1, p2=p2, distance=d, **kw).render()
        n += 1
    return n


def rendering(doc, page, path_pdf, path_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration, LinePolicy
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    W, H = page
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    cfg = Configuration(color_policy=ColorPolicy.BLACK, background_policy=BackgroundPolicy.WHITE, lineweight_scaling=1.6,
                        line_policy=LinePolicy.ACCURATE)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    fig.set_size_inches(W / 25.4, H / 25.4)   # draw_layout changes the sheet size
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    fig.savefig(path_pdf)
    fig.savefig(path_png, dpi=110 if W < 500 else 80)
    plt.close(fig)


# ------------------------------------------------------------------ Sheets
def sheet_page(part_shape, title, number, meta, out_base, dimensioning=None, occluded=True, item_list=None, bom=None):
    from build123d import Compound
    proj, sizes = {}, {}
    for v in VIEWS:
        vis, hid = project_to(part_shape, v, occluded)
        umin, vmin, umax, vmax = edges_bbox(vis + hid)
        proj[v] = (vis, hid, umin, vmin, umax, vmax)
        sizes[v] = (umax - umin, vmax - vmin)
    columns = 2 if len(bom or []) > 30 else 1   # long bills of materials in two columns
    item_rows = -(-len(bom or []) // columns)
    extra_h = (item_rows + 1) * 6.0 + 22 if bom else 0.0
    top_extra = 0.0
    if item_list:   # Item numbers in enough rows not to overlap at 1:10
        rows = max(1, math.ceil(len(item_list) * 10 / max(0.1 * max(sizes["in_front"][0], sizes["left"][0]), 60)))
        top_extra = 4.0 + 10.0 * rows
    pname, s = choose_sheet_page(sizes, extra_h, top_extra, columns)
    page = PAGES[pname]
    sf = (page[0] - MARGIN - SF_B * columns, MARGIN, page[0] - MARGIN, MARGIN + SF_H + extra_h)
    pos, rects = layout(sizes, page, s, [sf], top_extra)

    geom = {"visible": [], "occluded": []}
    views = {}
    for v, (vis, hid, umin, vmin, umax, vmax) in proj.items():
        xo, yo = pos[v]
        for layer, edges in (("visible", vis), ("occluded", hid)):
            if edges:
                c = Compound(children=list(edges)).scale(s).translate((xo - umin * s, yo - vmin * s, 0))
                geom[layer].append(c)
        views[v] = (xo, yo, umin, vmin)
    # Isometric view in a free area (top right beside the side view or above the title block)
    iso = project_to_iso(part_shape)
    iumin, ivmin, iumax, ivmax = edges_bbox(iso)
    free_x0 = rects["left"][2] + 4
    right = page[0] - MARGIN - 4
    candidates = [(max(free_x0, sf[0]), sf[3] + 24, right, page[1] - MARGIN - 4),              # beside the side view
                  (max(rects["top"][2] + 4, sf[0]), sf[3] + 24, right, rects["left"][1] - 2)]  # below the side view
    iso_s, free = None, None
    for k in candidates:
        for f in [x for x in SCALES if x <= s]:
            if (iumax - iumin) * f <= k[2] - k[0] and (ivmax - ivmin) * f <= k[3] - k[1]:
                if iso_s is None or f > iso_s:
                    iso_s, free = f, k
                break
    if iso_s:
        c = Compound(children=list(iso)).scale(iso_s).translate((free[2] - (iumax - iumin) * iso_s - iumin * iso_s,
                                                                  free[3] - (ivmax - ivmin) * iso_s - ivmin * iso_s, 0))
        geom["visible"].append(c)

    tmp = tempfile.mktemp(suffix=".dxf")
    doc = new_doc_document(geom, tmp)
    msp = doc.modelspace()
    frame(msp, page)
    meta = dict(meta, plot_scale=scale_txt(s), sheet_size=f"{pname}", number=number, designation=title)
    title_block(msp, page, meta)
    n_mass = 0
    for v, (vis, hid, umin, vmin, umax, vmax) in proj.items():
        xo, yo = pos[v]
        text(msp, VIEWS[v]["name"], xo, yo - M - 0.5, h=2.5)
    vis, hid, umin, vmin, umax, vmax = proj["in_front"]
    n_mass += dimensioning_overall(msp, s, *pos["in_front"], umin, vmin, umax, vmax, top=True, left=True)
    vis, hid, umin, vmin, umax, vmax = proj["left"]
    n_mass += dimensioning_overall(msp, s, *pos["left"], umin, vmin, umax, vmax, top=True, left=False)
    vis, hid, umin, vmin, umax, vmax = proj["top"]
    n_mass += dimensioning_overall(msp, s, *pos["top"], umin, vmin, umax, vmax, top=False, left=True)
    if item_list is None:
        already = set()
        for v in ("in_front", "top", "left"):
            vis, hid, umin, vmin, umax, vmax = proj[v]
            n_mass += annotate_circles(msp, s, *pos[v], umin, vmin, umax, vmax, vis, already)
    n_mass += extra_mass(msp, s, views, dimensioning)
    # Notes above the title block
    notes = ["All dimensions in mm", f"General tolerances {meta['tolerance']}", "Edges ISO 13715: -0.3",
                "GENERATED AUTOMATICALLY – check drawing before production"]
    for i, h in enumerate(notes):
        h, height = fitted(h, 2.5, SF_B)
        text(msp, h, page[0] - MARGIN - SF_B, MARGIN + SF_H + 2 + i * 4.2, h=height)
    if item_list:
        # Item numbers in the view with the largest area, row above the overall dimensions
        pv = max(("in_front", "left"), key=lambda v: sizes[v][0] * sizes[v][1])
        vis, hid, umin, vmin, umax, vmax = proj[pv]
        xo, yo = pos[pv]
        mp = VIEWS[pv]["map"]
        P = lambda u, v: (xo + (u - umin) * s, yo + (v - vmin) * s)  # noqa: E731
        item_list = [(nr, mp(*c3)) for nr, c3 in item_list]
        sorted_ = sorted(item_list, key=lambda p: p[1][0])
        width = (umax - umin) * s
        for i, (pos_no, (cu, cv)) in enumerate(sorted_):
            bx = xo + width * (i + 0.5) / len(sorted_)
            y_ball = yo + (vmax - vmin) * s + M + 10 + 10 * (i % rows)
            a = P(cu, cv)
            msp.add_circle((bx, y_ball), 4, dxfattribs={"layer": "item_list"})
            text(msp, pos_no, bx, y_ball, h=3.5, layer="item_list", align="MIDDLE_CENTER")
            dxv, dyv = a[0] - bx, a[1] - y_ball
            L = math.hypot(dxv, dyv) or 1
            stroke(msp, (bx + 4 * dxv / L, y_ball + 4 * dyv / L), a, "item_list")
            msp.add_circle(a, 0.6, dxfattribs={"layer": "item_list"})
    if bom:
        y0 = MARGIN + SF_H + 20
        cols = [(0, "Item"), (12, "Qty"), (26, "Description"), (84, "Part"), (100, "Material / standard"), (155, "Mass kg")]
        for column in range(columns):
            x0 = page[0] - MARGIN - SF_B * (column + 1)   # Item 1 is at the bottom right
            part = bom[column * item_rows:(column + 1) * item_rows]
            for i, row in enumerate([[c[1] for c in cols]] + part):
                y = y0 + i * 6
                stroke(msp, (x0, y), (x0 + SF_B, y))
                for (cx, _), val in zip(cols, row):
                    text(msp, str(val)[:32], x0 + cx + 1, y + 1.5, h=2.5)
            y_end = y0 + (len(part) + 1) * 6
            stroke(msp, (x0, y_end), (x0 + SF_B, y_end))
            for cx, _ in cols + [(SF_B, "")]:
                stroke(msp, (x0 + cx, y0), (x0 + cx, y_end))
    doc.saveas(out_base + ".dxf")
    rendering(doc, page, out_base + ".pdf", out_base + ".png")
    os.remove(tmp)
    return {"file": os.path.basename(out_base), "sheet_page": pname, "plot_scale": scale_txt(s), "mass_count": n_mass}
