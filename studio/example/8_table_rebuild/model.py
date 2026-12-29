"""Rope cross table, parametric rebuild from STEP and DXF.

Origin: centre of the table on the floor. X = length, Y = width, Z upwards. The rope cross lies on the +y side.
Dimensions without the comment "from STEP" are in p. Relations that the original only knows as numbers are assumed here as formulas, each with the
original value behind it. The parts slot into each other: web from above, strut from the side into the sides, ropes hold top and cross.
Added compared with the original, both switched off there: a centre support for long tables and a second rope cross on the -y side.
"""
from build123d import Axis, Circle, FilletPolyline, Plane, Polygon, Pos, extrude, sweep

CLEARANCE = 1            # Slot wider than the panel (20 instead of 19)
NOTCH_AIR = 3       # Rope notch wider than the rope (13 instead of 10)
ROPE_AIR = 0.5      # Rope lies around the panels with 0.5 mm of clearance
ROPE_DISTANCE = 1     # between two ropes next to each other
WEB_PROTRUSION = 70   # Web protrudes from the side
STRUT_PROTRUSION = 50
STRUT_CENTRE = 103   # Height of the strut centre above the floor
LASHING_WIDTH = 40     # Notches of the table top left and right of the centre of the side
LASHING_DEPTH = 96.5    # Notch for the top lashing below the top edge of the side
CROSS_DEPTH = 186    # Centre of the upper cross notches below the top edge of the side
CROSS_HALF = 46.5    # half the distance between two cross notches
FOOT = 120           # Width of a foot
FOOT_ARC = 60       # Height of the cut-out between the feet


def mass(p):
    """Derived dimensions that several parts need."""
    t, d = p["panel_thickness"], p["rope_d"]
    outer = p["length"] / 2 - p["overhang"]             # 460
    depth = 2 * d + 15                                     # 35, two ropes next to each other and 12 mm of edge
    y1 = p["width"] / 2 - depth + 2 + d / 2               # 292
    return {"t": t, "d": d, "outer": outer, "cheek_x": outer - t / 2, "cheek_h": p["height"] - t, "slot": t + CLEARANCE, "notch": d + NOTCH_AIR,
            "notch_t": depth, "rope_y": (y1 + d + ROPE_DISTANCE, y1), "strut_y": p["width"] / 2 - depth - 1, "b": p["width"] / 2}


def rectangle(x1, x2, y1, y2):
    return Polygon((x1, y1), (x2, y1), (x2, y2), (x1, y2), align=None)


def table_top(p):
    m = mass(p)
    outline = rectangle(-p["length"] / 2, p["length"] / 2, -m["b"], m["b"])
    for s in (-1, 1):
        for v in (-1, 1):
            x = s * m["cheek_x"] + v * LASHING_WIDTH
            for y in ((-m["b"] - 1, -m["b"] + m["notch_t"]), (m["b"] - m["notch_t"], m["b"] + 1)):
                outline -= rectangle(x - m["notch"] / 2, x + m["notch"] / 2, *y)
    return Pos(0, 0, m["cheek_h"]) * extrude(outline, m["t"])


def cross_notches(p):
    """Heights of the four notches for the rope cross: 56.5 149.5 488.5 581.5."""
    top = mass(p)["cheek_h"] - CROSS_DEPTH
    return [STRUT_CENTRE - CROSS_HALF, STRUT_CENTRE + CROSS_HALF, top - CROSS_HALF, top + CROSS_HALF]


def cheek(p, side):
    """Outline in y and z, then turned on its side."""
    m = mass(p)
    b, h, k = m["b"], m["cheek_h"], m["notch"] / 2
    outline = Polygon((-b, 0), (-b + FOOT, 0), (0, FOOT_ARC), (b - FOOT, 0), (b, 0), (b, h), (-b, h), align=None)
    outline -= rectangle(-m["slot"] / 2, m["slot"] / 2, h - p["web_height"] / 2, h + 1)
    outline -= rectangle(m["strut_y"] - p["strut_depth"] / 2, b + 1, STRUT_CENTRE - m["slot"] / 2, STRUT_CENTRE + m["slot"] / 2)
    for z in cross_notches(p):
        outline -= rectangle(b - m["notch_t"], b + 1, z - k, z + k)
        if p["rope_crosses"] == 2:
            outline -= rectangle(-b - 1, -b + m["notch_t"], z - k, z + k)
    for y in ((-b - 1, -b + m["notch_t"]), (b - m["notch_t"], b + 1)):
        outline -= rectangle(*y, h - LASHING_DEPTH - k, h - LASHING_DEPTH + k)
    return Pos(side * m["cheek_x"] - m["t"] / 2, 0, 0) * extrude(Plane.YZ * outline, m["t"])


def centre_support(p):
    """Support in the table centre, set back far enough for the ropes to pass freely."""
    m = mass(p)
    b, h = m["b"] - m["notch_t"], m["cheek_h"]
    outline = Polygon((-b, 0), (-b + FOOT, 0), (0, FOOT_ARC), (b - FOOT, 0), (b, 0), (b, h), (-b, h), align=None)
    outline -= rectangle(-m["slot"] / 2, m["slot"] / 2, h - p["web_height"] / 2, h + 1)
    outline -= rectangle(m["strut_y"] - p["strut_depth"] / 2, b + 1, STRUT_CENTRE - m["slot"] / 2, STRUT_CENTRE + m["slot"] / 2)
    return Pos(-m["t"] / 2, 0, 0) * extrude(Plane.YZ * outline, m["t"])


def slot_positions(p):
    """Centres of the slots in web and strut, one per side."""
    x = mass(p)["cheek_x"]
    return [-x, x] + ([0] if p["centre_supports"] else [])


def web(p):
    m = mass(p)
    bottom, top, l = m["cheek_h"] - p["web_height"], m["cheek_h"], m["outer"] + WEB_PROTRUSION
    outline = rectangle(-l, l, bottom, top)
    for x in slot_positions(p):
        outline -= rectangle(x - m["slot"] / 2, x + m["slot"] / 2, bottom - 1, bottom + p["web_height"] / 2)
    return Pos(0, m["t"] / 2, 0) * extrude(Plane.XZ * outline, m["t"])


def strut(p):
    m = mass(p)
    y2, l = m["strut_y"], m["outer"] + STRUT_PROTRUSION
    y1 = y2 - p["strut_depth"]
    outline = rectangle(-l, l, y1, y2)
    for x in slot_positions(p):
        outline -= rectangle(x - m["slot"] / 2, x + m["slot"] / 2, y1 - 1, y1 + p["strut_depth"] / 2)
    return Pos(0, 0, STRUT_CENTRE - m["t"] / 2) * extrude(outline, m["t"])


def rope_ring(points, y, d):
    """Closed rope in the plane y = const. points are (x, z) of the corners, rounded with the smallest radius the rope allows."""
    travel = FilletPolyline(*[(x, y, z) for x, z in points], radius=d / 2 + ROPE_AIR, close=True)
    return sweep(Plane(origin=travel @ 0, z_dir=travel % 0) * Circle(d / 2), path=travel)


def top_lashing(p):
    """Two turns per side end over the top and through the notch of the side."""
    m = mass(p)
    air, h = m["d"] / 2 + ROPE_AIR, m["cheek_h"]
    bottom, half = h - LASHING_DEPTH + 1, m["t"] / 2 + air
    out = []
    for s in (-1, 1):
        x = s * m["cheek_x"]
        points = [(x - LASHING_WIDTH, p["height"] + air), (x + LASHING_WIDTH, p["height"] + air), (x + LASHING_WIDTH, h - 5), (x + half, bottom),
                  (x - half, bottom), (x - LASHING_WIDTH, h - 5)]
        out += [rope_ring(points, v * y, m["d"]) for v in (-1, 1) for y in m["rope_y"]]
    return out


def cross_rope(p, direction, y):
    """Ring from the upper notches of one side to the lower notches of the other."""
    m = mass(p)
    a, i = m["outer"] + m["d"] / 2 + ROPE_AIR, m["outer"] - m["t"] - m["d"] / 2      # 465.5 and 436
    u1, u2, o1, o2 = cross_notches(p)
    points = [(-a, o1), (-a, o2), (-i, o2), (i, u2), (a, u2), (a, u1), (i, u1), (-i, o1)]
    return rope_ring([(direction * x, z) for x, z in points], y, m["d"])


def build(p):
    y = mass(p)["rope_y"]
    sides = (1, -1)[:p["rope_crosses"]]
    return {"K01": table_top(p), "K02": [cheek(p, -1), cheek(p, 1)], "K03": web(p), "K04": strut(p),
            "K05": top_lashing(p), "K06": [cross_rope(p, r, s * v) for s in sides for r, v in ((1, y[0]), (-1, y[1]))],
            "K07": [centre_support(p)] if p["centre_supports"] else []}


def metrics(p, part):
    """Everything measured on the finished model."""
    plate, (w1, w2), s = part["K01"][0].bounding_box(), [w.bounding_box() for w in part["K02"]], part["K03"][0].bounding_box()
    # Underside faces of the side: the highest one is the upper edge of the notch for the top lashing
    notch = max(f.center().Z for f in part["K02"][0].faces().filter_by(Axis.Z) if f.normal_at().Z < 0)
    return {"side_clear_width": w2.min.X - w1.max.X, "side_height": min(w1.max.Z, w2.max.Z), "lashing_notch": notch,
            "table_height_mm": plate.max.Z, "legroom_mm": s.min.Z, "cheek_distance_mm": w2.min.X - w1.max.X,
            "rope_length_m": sum(k.volume for n in ("K05", "K06") for k in part[n]) / (3.14159265 * p["rope_d"] ** 2 / 4) / 1000}


def drawing_dims(p):
    m = mass(p)
    return [{"view": "in_front", "start": [-p["length"] / 2, 0, m["cheek_h"]], "end": [-m["outer"], 0, m["cheek_h"]], "direction": "h", "distance": -10}]
