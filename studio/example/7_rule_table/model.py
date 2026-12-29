"""Rope cross table with rulebook: like the rope cross table, plus centre supports and a splittable top for long tables, assembly.

Origin: floor below the table centre. X = length, Y = width (+Y is the back), Z = height.
All cuts are straight and start at the panel edge, there is no drilling and no cut-out within the surface.
When centre supports and splitting are needed is not defined here but in the rulebook of the project. The model can do every combination.
Assumptions: rope shown as closed loops, knots and rope ends are missing in the model and are only included in the rope length.
"""
import math
from itertools import permutations, product

from build123d import Align, Axis, Box, Circle, Line, Plane, Polyline, Pos, ThreePointArc, Vector, Wire, extrude, make_face, sweep

BOTTOM = (Align.CENTER, Align.CENTER, Align.MIN)
AIR = 0.5            # mm between rope and panel so that the bodies in the model do not touch
ROPE_CLEARANCE = 3         # mm by which a rope notch is wider than the rope
NOTCH_MARGIN = 12       # mm of wood from the panel edge to the outermost turn
FOOT = 120            # mm of standing surface at each end of a side
FOOT_NOTCH = 60        # mm height of the V-notch between the feet
NODE_SET = 1000         # mm of rope per piece for knots and tensioning loop
TONGUE = 30            # mm of wood between a rope notch and the next cut
BASE = 50            # mm of wood below the lowest notch
STRUT_B = 100        # mm width of the strut lying flat
STRUT_FINISH = 50      # mm by which the strut protrudes beyond the side
ROPE_EA = 80 * 9.81 / 0.10   # N, axial stiffness: 10 % stretch at 80 kg, the maximum for single ropes
JOINT = 1              # mm gap between the halves of the top
CENTRE_AIR = 5        # mm between centre support and strut or cross rope
CENTRE_FOOT = 70       # mm of standing surface at each end of a centre support
JOINT_DISTANCE = 60     # mm from the table centre to the axis of each of two centre supports, the panel joint lies in between
KERF = 3        # mm saw kerf per cut
DENSITY = 650e-9       # kg/mm³, as in the specification
CHIPBOARD = ((13, 1800, 11), (20, 1600, 11), (25, 1500, 10.5), (32, 1350, 9.5))   # P2: up to thickness mm, modulus of elasticity MPa, bending strength MPa
GROUND = 9.81           # N per kg


def lower_edge(p):
    """Underside of the table top, also the height of the sides."""
    return p["height"] - p["thickness"]


def cheek_centre(p):
    return p["length"] / 2 - p["overhang"] - p["thickness"] / 2


def centre_positions(p):
    """x of the centre supports. Two stand to the left and right of the panel joint so that each half has its own support."""
    return {0: (), 1: (0,), 2: (-JOINT_DISTANCE, JOINT_DISTANCE)}[p["centre_supports"]]


def centre_width(p):
    """At the bottom centre supports are narrower so that strut and rope cross can pass. At the top they carry the panel over its full width."""
    return p["width"] - 2 * (strut_position(p)[1] + STRUT_B + CENTRE_AIR)


def arm_height(p):
    """Lower edge of the wide part of a centre support, just above the cross ropes."""
    _, u1, _, o1 = cross_notches(p)      # the upper of the two strands
    lead = (o1 - u1) / (2 * (cheek_centre(p) - p["thickness"] / 2 - p["rope_d"] / 2))
    x = max(centre_positions(p), default=0) + p["thickness"] / 2
    return (o1 + u1 + notch_width(p)) / 2 + x * lead + p["rope_d"] / 2 * math.hypot(1, lead) + CENTRE_AIR


def web_length(p):
    return p["length"] - 2 * p["overhang"] + 2 * p["web_end"]


def notch_depth(p):
    """Room for all turns one behind the other, plus wood to the edge."""
    return NOTCH_MARGIN + p["turns"] * (p["rope_d"] + 1) + 1


def notch_width(p):
    return p["rope_d"] + ROPE_CLEARANCE


# Cross rope: each rope end wraps around the side between two notches. At the bottom the strut lies in between.
def pair_distance(p):
    """From one notch of the pair to the other. Room for two wooden tongues and the slot of the strut."""
    return 2 * TONGUE + p["thickness"] + p["slot_clearance"] + notch_width(p)


def cross_depth(p):
    """Both diagonals lie one behind the other so that they do not touch in the middle."""
    return NOTCH_MARGIN + 2 * (p["rope_d"] + 1) + 1


def notch_top(p):
    """Notch for the top lashing. On low tables it moves up so that there is room for the cross notches below."""
    cross = BASE + 2 * pair_distance(p) + 3 * notch_width(p) + 2 * TONGUE
    return max(lower_edge(p) - p["rope_deep"], cross)


def cross_notches(p):
    """Lower edges of the four notches at the rear edge of the side: (bottom, bottom, top, top)."""
    top = notch_top(p) - 2 * notch_width(p) - TONGUE
    return BASE, BASE + pair_distance(p), top - pair_distance(p), top


def cross_sides(p):
    """+1 is the back. A cross leaves room for the legs at the front."""
    return (1, -1)[:p["crosses"]]


def strut_position(p):
    """(z bottom, y outside as distance from the table edge). The ropes run past the outside of the strut and lock it in."""
    return BASE + notch_width(p) + TONGUE + p["slot_clearance"] / 2, cross_depth(p) + 1


def table_top(p):
    """Rectangle with eight rope notches in the long edges, two next to each side end. Split into two equal halves on request."""
    plate = Pos(0, 0, lower_edge(p)) * Box(p["length"], p["width"], p["thickness"], align=BOTTOM)
    deep = notch_depth(p)
    for sx, sy, side in product((-1, 1), (-1, 1), (-1, 1)):
        x = sx * cheek_centre(p) + side * p["spread"] / 2
        notch = Box(notch_width(p), 2 * deep, 3 * p["thickness"])
        plate -= Pos(x, sy * p["width"] / 2, lower_edge(p)) * notch
    if p["panel_parts"] == 1:
        return [plate]
    half = Box(p["length"], 2 * p["width"], 4 * p["thickness"])
    return [plate & Pos(sx * (p["length"] + JOINT) / 2, 0, lower_edge(p)) * half for sx in (-1, 1)]


def cheek(sx, p):
    """Side panel: slot from above, one rope notch in each vertical edge, V-notch between the feet."""
    h, b, t = lower_edge(p), p["width"], p["thickness"]
    solid = Box(t, b, h, align=BOTTOM)
    slot = Box(3 * t, t + p["slot_clearance"], p["web_height"], align=BOTTOM)
    solid -= Pos(0, 0, h - p["web_height"] / 2) * slot
    kb = notch_width(p)
    for sy in (-1, 1):
        solid -= Pos(0, sy * b / 2, notch_top(p) - kb) * Box(3 * t, 2 * notch_depth(p), kb, align=BOTTOM)
    z_strut, margin = strut_position(p)
    for sy in cross_sides(p):
        for z in cross_notches(p):
            solid -= Pos(0, sy * b / 2, z) * Box(3 * t, 2 * cross_depth(p), kb, align=BOTTOM)
        solid -= Pos(0, sy * b / 2, z_strut - p["slot_clearance"] / 2) * Box(3 * t, 2 * (margin + STRUT_B / 2), t + p["slot_clearance"], align=BOTTOM)
    # V-notch from two straight cuts, extended below the floor
    half = b / 2 - FOOT
    bottom = FOOT_NOTCH
    v = make_face(Plane.YZ * Polyline((-2 * half, -bottom), (0, bottom), (2 * half, -bottom), close=True))
    solid -= extrude(v, amount=2 * t, both=True)
    return Pos(sx * cheek_centre(p), 0, 0) * solid


def centre_support(x, p):
    """Support in the table centre: as wide as the top at the top, narrower at the bottom, slot from above and V-notch as on the side."""
    h, b, t = lower_edge(p), centre_width(p), p["thickness"]
    solid = Box(t, b, h, align=BOTTOM) + Pos(0, 0, arm_height(p)) * Box(t, p["width"], h - arm_height(p), align=BOTTOM)
    solid -= Pos(0, 0, h - p["web_height"] / 2) * Box(3 * t, t + p["slot_clearance"], p["web_height"], align=BOTTOM)
    half = b / 2 - CENTRE_FOOT
    v = make_face(Plane.YZ * Polyline((-2 * half, -FOOT_NOTCH), (0, FOOT_NOTCH), (2 * half, -FOOT_NOTCH), close=True))
    return Pos(x, 0, 0) * (solid - extrude(v, amount=2 * t, both=True))


def web(p):
    """Longitudinal board under the top: slots from below, ends protrude beyond the sides."""
    h, t = p["web_height"], p["thickness"]
    z = lower_edge(p) - h
    solid = Pos(0, 0, z) * Box(web_length(p), t, h, align=BOTTOM)
    for x in (-cheek_centre(p), *centre_positions(p), cheek_centre(p)):
        solid -= Pos(x, 0, z - h / 2) * Box(t + p["slot_clearance"], 3 * t, h, align=BOTTOM)
    return solid


def struts(p):
    """Flat board per rope cross, pushed into the slots of both sides from outside. Holds the feet apart against the rope tension."""
    z, margin = strut_position(p)
    shapes = []
    for sy in cross_sides(p):
        y = sy * (p["width"] / 2 - margin - STRUT_B / 2)
        solid = Pos(0, y, z) * Box(strut_length(p), STRUT_B, p["thickness"], align=BOTTOM)
        for sx in (-1, 1):
            solid -= Pos(sx * cheek_centre(p), y - sy * STRUT_B / 2, z) * Box(p["thickness"] + p["slot_clearance"], STRUT_B, 3 * p["thickness"])
        shapes.append(solid)
    return shapes


def strut_length(p):
    return 2 * cheek_centre(p) + p["thickness"] + 2 * STRUT_FINISH


def cross_rope(sy, direction, p):
    """Closed loop from the top of one side to the bottom of the other, two parallel strands."""
    r, a, centre = p["rope_d"] / 2, p["rope_d"] / 2 + AIR, notch_width(p) / 2
    u2, u1, o2, o1 = (z + centre for z in cross_notches(p))
    outer, inner = cheek_centre(p) + p["thickness"] / 2 + a, cheek_centre(p) - p["thickness"] / 2 - r
    points = [(-outer, o2), (-outer, o1), (-inner, o1), (inner, u1), (outer, u1), (outer, u2), (inner, u2), (-inner, o2)]
    depth = NOTCH_MARGIN + r + (0 if direction > 0 else p["rope_d"] + 1)
    level = Plane((0, sy * (p["width"] / 2 - depth), 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    travel = level * rounder_travel([(direction * x, z) for x, z in points], a)
    return sweep(Plane(travel @ 0, z_dir=travel % 0) * Circle(r), path=travel)


def rounder_travel(points, radius):
    """Closed polyline with rounded corners. Starts in the middle of the first stretch, where the rope begins."""
    corners = [Vector(*q) for q in points]
    arcs = []
    for before, e, to in zip(corners[-1:] + corners[:-1], corners, corners[1:] + corners[:1]):
        a, b = (before - e).normalized(), (to - e).normalized()
        half = math.acos(max(-1, min(1, a.dot(b)))) / 2
        centre = e + (a + b).normalized() * (radius / math.sin(half))
        margin = radius / math.tan(half)
        arcs.append((e + a * margin, centre + (e - centre).normalized() * radius, e + b * margin))
    start = (arcs[0][2] + arcs[1][0]) / 2
    edges, site = [], start
    for beginning, apex, finish in arcs[1:] + arcs[:1]:
        edges += [Line(site, beginning), ThreePointArc(beginning, apex, finish)]
        site = finish
    return Wire([*edges, Line(site, start)])


def rope_loop(sx, y, p):
    """One turn: over the top, through both top notches, diagonally to the side, through its notch."""
    r, a = p["rope_d"] / 2, p["rope_d"] / 2 + AIR
    top, buckling = p["height"] + a, lower_edge(p) - r
    bottom = notch_top(p) - a
    outer, inner = p["spread"] / 2, p["thickness"] / 2 + a
    points = [(-outer, top), (outer, top), (outer, buckling), (inner, bottom), (-inner, bottom), (-outer, buckling)]
    level = Plane((sx * cheek_centre(p), y, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    travel = level * rounder_travel(points, a)
    start = Plane(travel @ 0, z_dir=travel % 0)
    return sweep(start * Circle(r), path=travel)


def ropes(p):
    shapes = []
    for sx, sy in product((-1, 1), (-1, 1)):
        for i in range(p["turns"]):
            y = p["width"] / 2 - NOTCH_MARGIN - p["rope_d"] / 2 - i * (p["rope_d"] + 1)
            shapes.append(rope_loop(sx, sy * y, p))
    return shapes


def build(p):
    return {"K01": table_top(p), "K02": [cheek(-1, p), cheek(1, p)], "K03": web(p), "K04": struts(p), "K05": ropes(p),
            "K06": [cross_rope(sy, direction, p) for sy in cross_sides(p) for direction in (1, -1)],
            "K07": [centre_support(x, p) for x in centre_positions(p)]}   # dropped without a centre support


# ---------------------------------------------------------------- Blank layout
def rows(sequence, plate_l, plate_b):
    """Places the parts one after another in continuous strips. Returns (number of panels, [position]) or None."""
    positions, nr, x, y, strips = [], 1, 0, 0, 0
    for name, l, b in sequence:
        if l > plate_l or b > plate_b:
            return None
        if x + l > plate_l:                       # new strip
            x, y, strips = 0, y + strips + KERF, 0
        if y + b > plate_b:                       # new panel
            nr, x, y, strips = nr + 1, 0, 0, 0
        positions.append({"part": name, "plate": nr, "x": x, "y": y, "l": l, "b": b})
        x, strips = x + l + KERF, max(strips, b)
    return nr, positions


def blank(p):
    """Best layout: few panels, then a large offcut in one piece. Identical parts lie next to each other and in the same orientation."""
    mass = [("K01", p["length"], p["width"], 1)] if p["panel_parts"] == 1 else [("K01", (p["length"] - JOINT) / 2, p["width"], 2)]
    mass += [("K02", p["width"], lower_edge(p), 2), ("K03", web_length(p), p["web_height"], 1), ("K04", strut_length(p), STRUT_B, p["crosses"])]
    if p["centre_supports"]:
        mass.append(("K07", p["width"], lower_edge(p), p["centre_supports"]))
    best, choice = None, None
    for sequence in permutations(mass):
        for rotation in product((False, True), repeat=len(sequence)):
            r = rows([part for (n, l, b, qty), d in zip(sequence, rotation) for part in [(n, b, l) if d else (n, l, b)] * qty], p["plate_l"], p["plate_b"])
            if not r:
                continue
            note = (r[0], sum(max(t["y"] + t["b"] for t in r[1] if t["plate"] == i) for i in range(1, r[0] + 1)), sum(rotation))
            if best is None or note < best:
                best, choice = note, r
    return choice


def cutting_plan(p):
    """For the cutting plan sheet. Empty if a part is larger than the raw panel."""
    w = blank(p)
    return {"plate": [p["plate_l"], p["plate_b"]], "gap": KERF, "parts": w[1] if w else []}


# ---------------------------------------------------------------- Measuring
def side_travel(p, length):
    """mm displacement of the top at 100 N lengthwise if only the tensioned crosses hold and the slotted joints are loose.

    Both diagonals act as long as none goes slack. Two strands per loop: k = 4 EA cos² / loop length.
    """
    _, u1, _, o1 = cross_notches(p)
    high, far = o1 - u1, 2 * cheek_centre(p) - p["thickness"] - p["rope_d"]
    k = 4 * ROPE_EA * far ** 2 / (far ** 2 + high ** 2) / length
    return 100 * p["height"] ** 2 / (2 * p["crosses"] * k * high ** 2)


def metrics(p, parts):
    plates, cheeks, web_, struts_ = parts["K01"], parts["K02"], parts["K03"][0], parts["K04"]
    wood = (*plates, *cheeks, web_, *struts_, *parts.get("K07", []))
    boxes, w = [t.bounding_box() for t in plates], [t.bounding_box() for t in cheeks]
    right, rear, top = max(x.max.X for x in boxes), max(x.max.Y for x in boxes), max(x.max.Z for x in boxes)
    props = sorted([*w, *(t.bounding_box() for t in parts.get("K07", []))], key=lambda x: x.min.X)
    fields = [b.min.X - a.max.X for a, b in zip(props, props[1:])]     # free span between neighbouring supports
    outer = max(x.max.X for x in w)                        # Tipping edge: outside of the side
    mass = sum(s.volume for t in wood for s in t.solids()) * DENSITY
    # Rope length from the volume of the loops plus an allowance for every knot
    rope, cross = (sum(s.volume for t in parts[k] for s in t.solids()) / (math.pi * p["rope_d"] ** 2 / 4) for k in ("K05", "K06"))
    z = blank(p)
    # Underside faces of the side: the highest one is the upper edge of the notch for the top lashing
    notch = max(f.center().Z for f in cheeks[0].faces().filter_by(Axis.Z) if f.normal_at().Z < 0)
    return {"top_underside": min(x.min.Z for x in boxes), "side_height": min(x.max.Z for x in w), "lashing_notch": notch,
            "side_clear_width": max(x.min.X for x in w) - min(x.max.X for x in w),
            "calc_tipping_load_kg": mass * outer / (right - outer),
            "legroom_width_mm": min(fields[0], fields[-1]),
            "legroom_depth_mm": rear - web_.bounding_box().max.Y,
            "rope_over_plate_mm": max(t.bounding_box().max.Z for t in parts["K05"]) - top,
            "rope_length_m": (rope + cross + (4 + len(parts["K06"])) * NODE_SET) / 1000,
            "calc_rope_cross_travel_mm": side_travel(p, cross / len(parts["K06"])),
            "heaviest_part_kg": max(sum(s.volume for s in t.solids()) for t in wood) * DENSITY,
            "slot_play_deg": math.degrees(math.atan(2 * p["slot_clearance"] / p["web_height"])),
            "bores": sum(len(f.inner_wires()) for t in wood for f in t.faces()),
            "parts_too_large": 0 if z else 1, "plates_count": z[0] if z else 0}


# ---------------------------------------------------------------- Drawings
def drawing_dims(p):
    H, t, B, L = p["height"], p["thickness"], p["width"], p["length"]
    u, xw, s, kb, kt = lower_edge(p), cheek_centre(p), p["spread"] / 2, notch_width(p), notch_depth(p)
    zk, z0, ls = notch_top(p), lower_edge(p) - p["web_height"], web_length(p)
    sp, hs = p["slot_clearance"], p["web_height"]
    notches, (zs, rs), l4 = cross_notches(p), strut_position(p), strut_length(p)
    zs, rs, y4 = zs - sp / 2, rs + STRUT_B / 2, B / 2 - rs - STRUT_B
    top = lambda a, b, r, d: {"view": "top", "start": [*a, u], "end": [*b, u], "direction": r, "distance": d}  # noqa: E731
    side = lambda a, b, r, d: {"view": "left", "start": [-xw, *a], "end": [-xw, *b], "direction": r, "distance": d}  # noqa: E731
    front = lambda a, b, r, d: {"view": "in_front", "start": [a[0], 0, a[1]], "end": [b[0], 0, b[1]], "direction": r, "distance": d}  # noqa: E731
    mb = centre_width(p)
    centre = lambda a, b, r, d: {"view": "left", "start": [0, *a], "end": [0, *b], "direction": r, "distance": d}  # noqa: E731
    x1 = min(centre_positions(p), default=xw)        # next slot of the web after the left one
    return {
        "K07": [centre((mb / 2, 0), (mb / 2, arm_height(p)), "v", 12), centre((mb / 2, 0), (mb / 2 - CENTRE_FOOT, 0), "h", -8), centre((-mb / 2, 0), (0, FOOT_NOTCH), "v", 8),
                centre(((t + sp) / 2, u - hs / 2), (-(t + sp) / 2, u - hs / 2), "h", -9), centre((-(t + sp) / 2, u - hs / 2), (-(t + sp) / 2, u), "v", 10)],
        "": [front((-xw - t / 2, 0), (xw + t / 2, 0), "h", -10), front((-L / 2, 0), (-xw - t / 2, 0), "h", -10),
             front((L / 2, 0), (L / 2, H), "v", 8)],
        "K01": [top((-L / 2, B / 2), (-xw - s - kb / 2, B / 2), "h", 6),
                top((-xw - s - kb / 2, B / 2), (-xw + s - kb / 2, B / 2), "h", 6),
                *([top((xw - s + kb / 2, B / 2), (xw + s + kb / 2, B / 2), "h", 6), top((xw + s + kb / 2, B / 2), (L / 2, B / 2), "h", 6)] if p["panel_parts"] == 1 else []),
                top((-xw - s - kb / 2, -B / 2 + kt), (-xw - s + kb / 2, -B / 2 + kt), "h", 7),
                top((-L / 2, -B / 2), (-xw - s, -B / 2 + kt), "v", -12)],
        # Side view from the left: -y is on the right of the picture
        "K02": [side((B / 2, zk - kb), (B / 2 - kt, zk), "v", 12),
                *(side((B / 2, z1), (B / 2, z2), "v", -9) for z1, z2 in zip((0, *notches), notches)),
                side((B / 2 - rs, zs), (B / 2 - rs, zs + t + sp), "v", 9),
                side((B / 2, notches[1] + kb), (B / 2 - rs, zs), "h", 5),
                side((-B / 2, zk), (-B / 2, u), "v", 8),
                side(((t + sp) / 2, u - hs / 2), (-(t + sp) / 2, u - hs / 2), "h", -9),
                side((-(t + sp) / 2, u - hs / 2), (-(t + sp) / 2, u), "v", 10),
                side((B / 2, notches[2]), (B / 2 - cross_depth(p), notches[2]), "h", -8),
                side((-B / 2, 0), (0, FOOT_NOTCH), "v", 8),
                side((B / 2, 0), (B / 2 - FOOT, 0), "h", -8)],
        "K03": [front((-ls / 2, z0), (-xw - (t + sp) / 2, z0), "h", -8),
                front((-xw - (t + sp) / 2, z0 + hs / 2), (-xw + (t + sp) / 2, z0 + hs / 2), "h", 7),
                front((-xw + (t + sp) / 2, z0), (x1 - (t + sp) / 2, z0), "h", -8),
                front((-xw + (t + sp) / 2, z0), (-xw + (t + sp) / 2, z0 + hs / 2), "v", 8)],
        "K04": [top((-l4 / 2, y4), (-xw - (t + sp) / 2, y4), "h", -8),
                top((-xw - (t + sp) / 2, y4 + STRUT_B / 2), (-xw + (t + sp) / 2, y4 + STRUT_B / 2), "h", 8),
                top((-xw + (t + sp) / 2, y4), (xw - (t + sp) / 2, y4), "h", -8),
                top((-xw + (t + sp) / 2, y4), (-xw + (t + sp) / 2, y4 + STRUT_B / 2), "v", 8)],
    }


def detail_section(p):
    """Horizontally through the table top at a corner: rope notches and turns."""
    x, s, kb, kt = cheek_centre(p), p["spread"] / 2, notch_width(p), notch_depth(p)
    in_front = -p["width"] / 2
    return {"z": p["height"] - p["thickness"] / 2, "pane": [x - s - 40, p["length"] / 2, in_front, in_front + kt + 40], "mass": [
        {"start": [x - s - kb / 2, in_front + kt], "end": [x - s + kb / 2, in_front + kt], "direction": "h", "distance": 6},
        {"start": [x - s + kb / 2, in_front + kt], "end": [x + s - kb / 2, in_front + kt], "direction": "h", "distance": 6},
        {"start": [x + s + kb / 2, in_front + kt], "end": [p["length"] / 2, in_front + kt], "direction": "h", "distance": 6},
        {"start": [x + s + kb / 2, in_front], "end": [x + s + kb / 2, in_front + kt], "direction": "v", "distance": 6}]}


# ---------------------------------------------------------------- Strength
def fem(p, parts):
    """50 kg on the long edge in the middle of a bay between two supports. A small load plate introduces the force."""
    e, fracture = next((e, f) for end, e, f in CHIPBOARD if p["thickness"] <= end)
    wood = {"e": e, "nu": 0.3, "yield_strength": fracture}
    b, h, input_field = p["width"], p["height"], 100
    centre = -b / 2 + input_field / 2
    margin = max(centre_positions(p), default=-cheek_centre(p))       # left support of the right bay
    shapes = [*parts["K01"], *parts["K02"], parts["K03"][0], *parts["K04"], *parts.get("K07", [])]
    assumption = ("Top, sides, centre supports, web and strut count as firmly connected, the ropes are missing. In reality the loosely resting top gives way a little more. "
               "Instead of the yield strength, the bending strength of P2 chipboard counts.")

    def fall(name, title, x):
        far = p["length"]
        last = Pos(x, centre, h) * Box(input_field, input_field, 10, align=BOTTOM)
        return {"name": name, "title": title, "solid": [wood | {"form": f} for f in [*shapes, last]], "mesh": 24,
                "fixed": [{"box": [-far, -far, 0, far, far, 0]}],
                "last": [{"box": [x - input_field / 2, centre - input_field / 2, h + 10, x + input_field / 2, centre + input_field / 2, h + 10], "force": [0, 0, -50 * GROUND]}], "assumption": assumption}

    cases = [fall("edge", "50 kg on the long edge in the middle of a bay", (margin + cheek_centre(p)) / 2)]
    if p["panel_parts"] == 2:
        cases.append(fall("panel_joint", "50 kg on the corner at the panel joint", JOINT / 2 + input_field / 2))
    return cases
