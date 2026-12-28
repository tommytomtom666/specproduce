"""Derives from the geometry what production planning has to know about each made part: type of stock, blank, bends.

Result per component, all lengths in mm:
  sheet_metal   thickness, blank [a, b], cut_length, contours, bends [{side, length, height}]
  plate  thickness, blank [a, b], cut_length, contours             (flat, contour and holes only)
  profile  length, cross_section [b, h], stock, rework             (cut to length, rework = holes or notches)
  turned_part diameter, length
  free    envelope [a, b, c], chip_share                              (everything else)
"""
import math


def _r(x):
    return round(float(x), 1)


def _envelope(t):
    b = t.bounding_box()
    return {"X": b.size.X, "Y": b.size.Y, "Z": b.size.Z}


def sheet_metal(k):
    a = k.flat_pattern()
    u = a["outline"]
    long_ = sum(math.dist(p, q) for p, q in zip(u, u[1:] + u[:1]))
    long_ += sum(math.pi * d for *_, d in a["circles"]) + sum(2 * (b + h) for *_, b, h in a["rectangles"])
    return {"category": "sheet_metal", "thickness": k.thickness, "blank": [_r(x) for x in sorted(a["quantity"], reverse=True)], "cut_length": _r(long_),
            "contours": 1 + len(a["circles"]) + len(a["rectangles"]),
            "bends": [{"side": s, "length": _r(math.dist(p, q)), "height": _r(k.flanges[s])} for s, p, q in a["bend_lines"]]}


def profile(t, q):
    from build123d import Pos, Box
    h = _envelope(t)
    axis = q["axis"].upper()
    length = h.pop(axis)
    m = t.bounding_box().center()
    washer_disc = t & (Pos(*m) * Box(*(1 if c == axis else 1e4 for c in "XYZ")))
    area = sum(s.volume for f in (washer_disc if isinstance(washer_disc, (list, tuple)) else [washer_disc]) for s in f.solids())
    full = sum(s.volume for s in t.solids())
    return {"category": "profile", "length": _r(length), "cross_section": [_r(x) for x in h.values()], "stock": q.get("stock", "Profile"),
            "rework": abs(area * length - full) > 5e-4 * full}


def _plate(t, h, volume):
    """Flat blank: largest face times thickness equals the volume."""
    f = max(t.faces(), key=lambda x: x.area)
    if f.geom_type.name != "PLANE":
        return None
    n = f.normal_at()
    axis = next((c for c in "XYZ" if abs(getattr(n, c)) > 0.9999), None)
    if not axis or abs(f.area * h[axis] - volume) > 1e-3 * volume:
        return None
    a, b = sorted((h[c] for c in "XYZ" if c != axis), reverse=True)
    if h[axis] > 0.3 * a:
        return None
    return {"category": "plate", "thickness": _r(h[axis]), "blank": [_r(a), _r(b)], "cut_length": _r(sum(e.length for e in f.edges())),
            "contours": 1 + len(f.inner_wires())}


def _turned_part(t, h):
    circular = [f for f in t.faces() if f.geom_type.name in ("CYLINDER", "CONE", "TORUS")]
    for axis in "XYZ":
        a, b = (h[c] for c in "XYZ" if c != axis)
        if not circular or abs(a - b) > 0.01 * a:
            continue
        centre = t.bounding_box().center()
        def fits(f):
            if f.geom_type.name == "PLANE":
                return abs(getattr(f.normal_at(), axis)) > 0.9999
            x = f.axis_of_rotation
            return x is not None and abs(getattr(x.direction, axis)) > 0.9999 and all(
                abs(getattr(x.position, c) - getattr(centre, c)) < 0.05 for c in "XYZ" if c != axis)
        if all(fits(f) for f in t.faces()):
            return {"category": "turned_part", "diameter": _r(a), "length": _r(h[axis])}
    return None


def derive(spec, parts, metal_sheets, profiles):
    res = {}
    for k, v in parts.items():
        z = next((x for x in spec.get("components") or [] if x["id"] == k), {"kind": "Made part"})
        if z["kind"] != "Made part":
            continue
        t, h = v[0], _envelope(v[0])
        vol = sum(s.volume for s in t.solids())
        if k in metal_sheets:
            res[k] = sheet_metal(metal_sheets[k])
        elif k in profiles:
            res[k] = profile(t, profiles[k])
        else:
            cuboid = h["X"] * h["Y"] * h["Z"]
            res[k] = _turned_part(t, h) or _plate(t, h, vol) or {"category": "free", "envelope": sorted((_r(x) for x in h.values()), reverse=True),
                                                               "chip_share": round(1 - vol / cuboid, 3)}
    return res


def laser_dxf(t, file):
    """Contour of a flat blank at scale 1:1, one layer "section"."""
    import ezdxf
    from build123d import Plane
    f = max(t.faces(), key=lambda x: x.area)
    level = Plane(f)
    u = level.to_local_coords(f)
    m = u.bounding_box().min
    doc = ezdxf.new("R2010")
    doc.units = 4
    doc.layers.add("section", color=7)
    msp, attr = doc.modelspace(), {"layer": "section"}
    p2 = lambda p: (p.X - m.X, p.Y - m.Y)  # noqa: E731
    for e in u.edges():
        kind = e.geom_type.name
        if kind == "LINE":
            msp.add_line(p2(e @ 0), p2(e @ 1), dxfattribs=attr)
        elif kind == "CIRCLE" and e.is_closed:
            msp.add_circle(p2(e.arc_center), e.radius, dxfattribs=attr)
        elif kind == "CIRCLE":
            c = p2(e.arc_center)
            w = [math.degrees(math.atan2(y - c[1], x - c[0])) for x, y in (p2(e @ 0), p2(e @ 0.5), p2(e @ 1))]
            left = (w[1] - w[0]) % 360 < (w[2] - w[0]) % 360   # DXF arcs run anticlockwise
            msp.add_arc(c, e.radius, w[0] if left else w[2], w[2] if left else w[0], dxfattribs=attr)
        else:
            msp.add_lwpolyline([p2(e @ (i / 48)) for i in range(49)], dxfattribs=attr)
    doc.saveas(file)
