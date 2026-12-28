"""Mounting bracket 80 x 60 x 40, bent sheet, parametric.

Origin: outer bend edge, centre of the width. X = width, Y = depth of the base leg, Z upwards.
The base leg lies in XY, the wall leg stands in XZ with its outer face at y = 0.
Assumptions: inner bend radius equals sheet thickness, corners of the legs rounded.
"""
from build123d import Align, Axis, Box, Cylinder, GeomType, Pos, Rot, fillet


def angle_profile(p):
    b, depth, height, t = p["width"], p["depth"], p["height"], p["thickness"]
    bottom = Box(b, depth, t, align=(Align.CENTER, Align.MIN, Align.MIN))
    wall = Box(b, t, height, align=(Align.CENTER, Align.MIN, Align.MIN))
    angle = bottom + wall
    lengthwise = angle.edges().filter_by(Axis.X)
    inner = [e for e in lengthwise if abs(e.center().Y - t) < 1e-6 and abs(e.center().Z - t) < 1e-6]
    angle = fillet(inner, t)             # Inner radius = sheet thickness
    outer = [e for e in angle.edges().filter_by(Axis.X) if abs(e.center().Y) < 1e-6 and abs(e.center().Z) < 1e-6]
    return fillet(outer, 2 * t)          # Outer radius = inner radius + sheet thickness


def bores(p):
    """Two holes per leg with the same spacing, edge distance to the free end of the leg."""
    t, d, e, x = p["thickness"], p["bore_d"], p["edge_distance"], p["hole_spacing"] / 2
    tools = []
    for sx in (-x, x):
        tools.append(Pos(sx, p["depth"] - e, t / 2) * Cylinder(d / 2, 3 * t))
        tools.append(Pos(sx, t / 2, p["height"] - e) * Rot(90, 0, 0) * Cylinder(d / 2, 3 * t))
    return tools


def build(p):
    part = angle_profile(p)
    corners = [k for k in part.edges()
             if k.geom_type == GeomType.LINE and abs(k.length - p["thickness"]) < 1e-6
             and abs(abs(k.center().X) - p["width"] / 2) < 1e-6]
    part = fillet(corners, p["corner_radius"])
    for w in bores(p):
        part -= w
    return part


def metrics(p, part):
    """Holes are measured on the cylindrical faces of the finished part."""
    r = p["bore_d"] / 2
    holes = [f for f in part.faces().filter_by(GeomType.CYLINDER) if abs(f.radius - r) < 1e-4]
    xs = [f.center().X for f in holes]
    bb = part.bounding_box()
    base = [f for f in holes if f.center().Z < 2 * p["thickness"]]
    margin = min(min(bb.max.X - abs(f.center().X), bb.max.Y - f.center().Y) for f in base)
    return {"bores_count": len(holes), "hole_spacing_mm": max(xs) - min(xs),
            "edge_distance_ratio": margin / (2 * r)}


def drawing_dims(p):
    """Sheet thickness in the side view, at the free end of the base leg."""
    return [{"view": "left", "start": [0, p["depth"], 0], "end": [0, p["depth"], p["thickness"]], "direction": "v", "distance": -8}]
