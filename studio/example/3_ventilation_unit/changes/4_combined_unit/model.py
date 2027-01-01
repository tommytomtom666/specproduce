"""Ventilation unit with filter, heat exchanger, fan and two doors, frame thermally broken.

Origin: lower front corner of the casing at the air inlet side.
X = air direction, Y = depth (y = 0 is the operating side with the doors), Z = height. The base frame lies below z = 0.
The frame consists of an outer and an inner aluminium profile, connected only by insulating strips of PA66 GF25.
Outer and inner sheet of the panels do not touch. No metal part reaches from inside to outside, except the
connecting pipes of the heat exchanger and the drain, which sit in plastic penetrations.
All purchased parts are placeholders in common sizes, not manufacturer models. Filter, motor, damper, latch and
panel clamp come from the parts library of the project.
With weatherproof = 1 the unit gets a flat roof on three rails. The panels below stay as they are.
With top_intake = 1 the air comes from above: an intake chamber of length intake_length is added in front of the filter, the ceiling
panel over it gets an opening, the end panel at the inlet is closed. On a weatherproof unit the opening continues through the roof.
With own_base_frame = 0 the unit comes without rails and cross members and stands on a separate base frame, flush with its outer profiles.
Filter, heat exchanger and fan can be chosen, see FILTER_DEPTH, the hx numbers below and the tools fans and heat_exchangers.
With combined = 1 a second casing for the extract air stands under the one for the supply air. Its internals are mirrored, because the extract air flows
against x. All posts stand on top of each other. A storage wheel in the opening between both, or two coils joined by pipes, recover the heat.
The supply unit is always built first and in its own coordinates, build() then lifts it on top. So the first parts in every list belong to it.
"""
import math

from sheet_metal import BentPart
from build123d import Align, Box, Cylinder, Plane, Polyline, Pos, Rot, extrude, make_face
from parts import load
from tools import fans, flat_roof as fr, heat_exchangers as he, roof_loads, roof_opening as ro

CORNER = (Align.MIN, Align.MIN, Align.MIN)

# ---- Frame profile: dimensions from the outer edge inwards
LEG, CHAMBER, WALL = 60, 10, 2          # Outer profile: L with a 10 mm thick hollow chamber
INNER1, INNER2 = 36, 56                     # Inner profile: hollow box from 36 to 56
LIP, LIP_D = 78, 3                      # Sealing lip on the inner profile, reaches to 78
WEB_D, WEB_POSITION = 2.5, 44.75              # Insulating strips between 10 and 36
PF_B, PF_IB, PF_LIP, PF_WEB = 30, 20, 48, 12   # Posts: half widths outside, inside, lip, strip position
# ---- Panel
PAN_D, JOINT, DOOR_GAP = 50, 2, 4
SHEET_METAL, BEND_DOWN, STRIP = 1.0, 20, 2           # Sheet thickness, edge flange, thickness of the edge strip
TIGHT_D, TIGHT_B = 3, 15
MARGIN = LEG + JOINT                      # Panel edge from the outer edge of the unit
INCH = INNER2 + 1                           # Internals start 1 mm behind the inner profile
# ---- Purchased parts
FILTER = (592, 592)                        # width and height, the depth follows from the type
FILTER_DEPTH = {1: 292, 2: 96}              # compact filter, panel filter
HEATING, COOLING, ELECTRIC, ROTOR, RUN_AROUND = 1, 2, 3, 4, 5     # values of heat_exchanger
FAN_BRACKET, FAN_EC, FAN_FOUR = 1, 2, 3     # values of fan_type
REG_B, REG_H = 580, 580                     # Fin block width, height
REG_DEPTH = {HEATING: 130, COOLING: 190, ELECTRIC: 130, RUN_AROUND: 190}
SEPARATOR = (20, 60)                       # Droplet separator: distance behind the coil, depth
TUBE_D, WORKFLOW_D = 33.7, 22
WHEEL_D, WHEEL_B, EYE = 355, 130, 236
MOTOR_D, MOTOR_L = 150, 170
MASS_IMPELLER, SPEED_HZ = 4.0, 40.0      # Assumptions for the unbalance
EC_MASS = {355: 16, 250: 7}              # Mass of an EC fan in kg, assumption
DAMPER_K, DAMPER_C = 22000.0, 90.0      # per element in N/m and N s/m, assumption
# ---- Combined unit
DECK_GAP, TAPE_B, POST_B, RING = 10, 35, 26, 5   # Bearing strip between the casings, its width at the edges and on the posts (clear of the clamps), wall of the ring in the opening
PLATE = (50, 3, 140)                        # Connector plate at the corners: width, thickness, height
# ---- Roof
GAP = 45                                  # Height of the rear rail, air between ceiling and roof
WIND, SUCTION = 0.8, 1.4                  # Peak velocity pressure in kN/m² and factor suction plus pressure from below, assumptions


def area(*points):
    return make_face(Polyline(*points, close=True))


def cuboid(x1, y1, z1, x2, y2, z2):
    return Pos(x1, y1, z1) * Box(x2 - x1, y2 - y1, z2 - z1, align=CORNER)


def chamber(p):
    """Length of the intake chamber in front of the filter, 0 without intake on top."""
    return p["intake_length"] if p["top_intake"] else 0


def mass(p):
    """Derived main dimensions."""
    a = chamber(p) + p["l_filter"]
    return a + p["l_register"] + p["l_fan"], p["cross_section"], p["cross_section"], (a, a + p["l_register"])


def hx(p):
    return int(p["heat_exchanger"])


def extract(p):
    """Parameters of the extract unit, in the direction of its own air. Its filter section lies under the fan section of the supply unit and the other way round."""
    if p["combined"] != (hx(p) in (ROTOR, RUN_AROUND)):
        raise ValueError("Heat recovery needs supply and extract air, and a combined unit needs heat recovery. Please choose the heat exchanger accordingly")
    return p | {"l_filter": p["l_fan"], "l_fan": chamber(p) + p["l_filter"], "top_intake": 0, "weatherproof": 0}


def lift(p):
    """Height of the supply unit above the lower edge, 0 if it stands alone."""
    return p["cross_section"] + DECK_GAP if p["combined"] else 0


def opening(p):
    """Intake opening (x1, y1, x2, y2) in ceiling and roof, clear of the panel clamps and of the filter frame."""
    return 110, MARGIN + 40, 100 + chamber(p), p["cross_section"] - MARGIN - 40


def ceiling_cutout(p):
    """The same opening as (x, y, w, h) on the ceiling panel, seen from outside."""
    x1, y1, x2, y2 = opening(p)
    return x1 - MARGIN, y1 - MARGIN, x2 - x1, y2 - y1


def fields(p):
    """Panel fields in X: (x1, x2) between corners and posts."""
    L, _, _, (a, b) = mass(p)
    r = PF_B + JOINT
    return (MARGIN, a - r), (a + r, b - r), (b + r, L - MARGIN)


# ---------------------------------------------------------------- Wall planes: local x, y in the wall, z inwards
def front(x2, z1):
    return Plane((x2, 0, z1), x_dir=(-1, 0, 0), z_dir=(0, 1, 0))


def rear(x1, z1, B):
    return Plane((x1, B, z1), x_dir=(1, 0, 0), z_dir=(0, -1, 0))


def top(x1, y2, z):
    return Plane((x1, y2, z), x_dir=(1, 0, 0), z_dir=(0, 0, -1))


def bottom(x1, y1, z=0):
    return Plane((x1, y1, z), x_dir=(1, 0, 0), z_dir=(0, 0, 1))


def end_face_in(y1, z1, x=0):
    return Plane((x, y1, z1), x_dir=(0, 1, 0), z_dir=(1, 0, 0))


def end_face_out(y2, z1, x):
    return Plane((x, y2, z1), x_dir=(0, -1, 0), z_dir=(-1, 0, 0))


# ---------------------------------------------------------------- Frame
def corner_profile_faces():
    """Cross-section of the corner profile: outside, inside without lips, lips, strips. Symmetrical to the bisector."""
    s, k, w = LEG, CHAMBER, WALL
    outer = area((0, 0), (s, 0), (s, k), (k, k), (k, s), (0, s))
    outer -= area((w, w), (s - w, w), (s - w, k - w), (k - w, k - w), (k - w, s - w), (w, s - w))
    a, b = INNER1, INNER2
    inner = area((a, a), (b, a), (b, b), (a, b)) - area((a + w, a + w), (b - w, a + w), (b - w, b - w), (a + w, b - w))
    l1, t = b - LIP_D, WEB_POSITION
    lip_h = area((b, l1), (LIP, l1), (LIP, b), (b, b))       # lies in the wall whose normal is the second axis
    lip_v = area((l1, b), (b, b), (b, LIP), (l1, LIP))
    webs = [area((t, k), (t + WEB_D, k), (t + WEB_D, a), (t, a)), area((k, t), (a, t), (a, t + WEB_D), (k, t + WEB_D))]
    return outer, inner, lip_h, lip_v, webs


def edge_profile(axis, length):
    """Corner profile at the edge through the origin, from corner node to corner node.

    Where lips meet in a wall plane, the x edge runs through, then z, then y. The other one is notched.
    """
    outer, inner, lh, lv, webs = corner_profile_faces()
    a, n, k = LEG, length - 2 * LEG, LIP - LEG
    # Local (u, v, w): w along the edge. x: (y, z), y: (z, x), z: (x, y)
    level = {"x": Plane.YZ, "y": Plane.ZX, "z": Plane.XY}[axis]
    short = {"x": (0, 0), "y": (k, k), "z": (k, 0)}[axis]   # Notch of lip_h and lip_v
    stab = lambda f, ab: extrude(level * Pos(0, 0, a + ab) * f, amount=n - 2 * ab)  # noqa: E731
    lips = stab(lh, short[0]) + stab(lv, short[1])
    return stab(outer, 0), stab(inner, 0) + lips, [stab(s, 0) for s in webs]


def four_edges(axis, k, L, B, H):
    """Distributes an edge part to the four parallel edges by mirroring."""
    m = {"x": (Plane.XZ.offset(-B / 2), Plane.XY.offset(H / 2)), "y": (Plane.YZ.offset(L / 2), Plane.XY.offset(H / 2)),
         "z": (Plane.YZ.offset(L / 2), Plane.XZ.offset(-B / 2))}[axis]
    k2 = k.mirror(m[0])
    return [k, k2, k.mirror(m[1]), k2.mirror(m[1])]


def upright_profile(length):
    """Post in a wall plane: local x across, y along, z inwards. The length is the unit dimension in y."""
    q = lambda x1, z1, x2, z2, y1, y2: cuboid(x1, y1, z1, x2, y2, z2)  # noqa: E731
    a, b, w = LEG, length - LEG, WALL
    outer = q(-PF_B, 0, PF_B, CHAMBER, a, b) - q(-PF_B + w, w, PF_B - w, CHAMBER - w, a - 1, b + 1)
    c, d = LIP, length - LIP
    inner = q(-PF_IB, INNER1, PF_IB, INNER2, c, d) + q(-PF_LIP, INNER2 - LIP_D, PF_LIP, INNER2, c, d)
    inner -= q(-PF_IB + w, INNER1 + w, PF_IB - w, INNER2 - w, c - 1, d + 1)
    webs = [q(s * PF_WEB - WEB_D / 2, CHAMBER, s * PF_WEB + WEB_D / 2, INNER1, c, d) for s in (-1, 1)]
    v = 0.5   # Clearance of the connector in the chamber
    connector = q(-PF_IB + w + v, INNER1 + w + v, PF_IB - w - v, INNER2 - LIP_D - v, INNER2, c + 40)
    return outer, inner, webs, [connector, connector.mirror(Plane.XZ.offset(-length / 2))]


def corner_node():
    """Corner node of PA6 GF30 with spigots in inner and outer profile."""
    s, l, v = LEG, 40, 0.3
    k = Box(s, s, s, align=CORNER)
    a, b = INNER1 + WALL + v, INNER2 - WALL - v
    k += cuboid(s, a, a, s + l, b, b) + cuboid(a, s, a, b, s + l, b) + cuboid(a, a, s, b, b, s + l)
    c, d, e, f = WALL + v, CHAMBER - WALL - v, CHAMBER + 4, LEG - WALL - v
    k += cuboid(s, e, c, s + l, f, d) + cuboid(c, s, e, d, s + l, f) + cuboid(e, c, s, f, d, s + l)
    return k


# ---------------------------------------------------------------- Panels
def panel_sheets(b, h, holes=(), cutout=None):
    """Outer and inner sheet as bent parts. Hole positions local, seen from outside, relative to the base of the outer sheet.
    cutout is (x, y, w, h), seen from outside like the holes."""
    circular = {s: BEND_DOWN for s in ("left", "right", "bottom", "top")}
    outer = BentPart(b, h, SHEET_METAL, circular, holes=list(holes), cutouts=[cutout] if cutout else [])
    inner = BentPart(b, h, SHEET_METAL, circular, holes=[(b - x, y, d) for x, y, d in holes], cutouts=[(b - cutout[0] - cutout[2], *cutout[1:])] if cutout else [])
    return outer, inner


def panel(b, h, holes=(), cutout=None):
    """Outer sheet, inner sheet, insulating core, edge strip, seal in local position."""
    ka, ki = panel_sheets(b, h, holes, cutout)
    inner = Pos(b, 0, PAN_D) * Rot(0, 180, 0) * ki.part()
    e = 2 * SHEET_METAL
    core = cuboid(e, e, SHEET_METAL, b - e, h - e, PAN_D - SHEET_METAL)
    if cutout:
        core -= Pos(cutout[0], cutout[1], -PAN_D) * Box(cutout[2], cutout[3], 3 * PAN_D, align=CORNER)
    for x, y, d in holes:
        core -= Pos(x, y, PAN_D / 2) * Cylinder(d / 2, 2 * PAN_D)
    strip = cuboid(0, 0, BEND_DOWN, b, h, PAN_D - BEND_DOWN) - cuboid(STRIP, STRIP, 0, b - STRIP, h - STRIP, PAN_D)
    tight = cuboid(0, 0, PAN_D, b, h, PAN_D + TIGHT_D) - cuboid(TIGHT_B, TIGHT_B, 0, b - TIGHT_B, h - TIGHT_B, 2 * PAN_D)
    return ka.part(), inner, core, strip, tight


def duct_cutout(p):
    """Opening 500 x 500 in the middle of an end panel."""
    a = (p["cross_section"] - 2 * MARGIN - 500) / 2
    return a, a, 500, 500


def coil_holes(p):
    """Penetrations in the front coil panel: (x, z, hole diameter, pipe diameter)."""
    x0, kind = coil_position(p), hx(p)
    if kind == ROTOR:
        return []
    if kind == ELECTRIC:
        return [(x0 + 65, REG_Z + REG_H / 2, 32, WORKFLOW_D)]
    return [(x0 + 45, REG_Z + REG_H - 70, 60, TUBE_D), (x0 + REG_DEPTH[kind] - 30, REG_Z + 70, 60, TUBE_D), (x0 + 210, 95, 32, WORKFLOW_D)]


def wheel_x(p):
    """Centre of the storage wheel, in the middle of the section it shares with the extract unit."""
    return sum(mass(p)[3]) / 2


def floor_cutout(p):
    """Opening (x, y, w, h) for the rotor casing in the panel between both units, in the middle of the panel."""
    a, b = mass(p)[3]
    w, h = he.CASE_T + 2 * RING, he.rotor_case(p["cross_section"]) + 2 * RING
    return (b - a - 2 * (PF_B + JOINT) - w) / 2, (p["cross_section"] - 2 * MARGIN - h) / 2, w, h


def coil_position(p):
    """Front edge of the fin block in X, rests against the coil wall."""
    return mass(p)[3][0] + 171.5


def holder():
    """Panel clamp outside: overlaps outer profile and panel edge, is screwed only into the outer profile."""
    return load("DUMMY-2001")


# ---------------------------------------------------------------- Door fittings, local at the hinge edge of the door
def hinge():
    """Frame part and door part, pin axis z through the origin. Frame at x < 0, door at x > 0, outer face y = 8."""
    fixed = cuboid(-31, 5, -30, -4, 8, 30) + Pos(0, 0, -15.25) * Cylinder(6, 29.5) + cuboid(-9, 0, -30, 0, 8, -0.5)
    door = cuboid(5, 5, -30, 45, 8, 30) + Pos(0, 0, 15.25) * Cylinder(6, 29.5) + cuboid(0, 0, 0.5, 9, 8, 30)
    return fixed, door


def latch():
    """Lever latch on the door, tongue reaches 16 mm over the outer profile. Local: door edge x = 0, door at x < 0."""
    return load("DUMMY-1004")


# ---------------------------------------------------------------- Bent parts other than panels
def bent_parts(p):
    L, B, H, xp = mass(p)
    wb, wh = B - 2 * INCH, H - 2 * INCH
    circular = {s: 25 for s in ("left", "right", "bottom", "top")}
    x0, t = xp[0], 1.5
    fz = FILTER[0] - 22                      # Opening behind the filter, 11 mm support all round
    gh = p["base_frame_h"]
    return {
        "K35": BentPart(L, gh, 3, {"bottom": 40, "top": 40}, holes=[(300, gh / 2, 36), (L - 300, gh / 2, 36)]),
        "K36": BentPart(B - 6, gh - 12, 3, {"bottom": 30, "top": 30}),
        "K38": BentPart(wb, wh, t, circular, cutouts=[((wb - fz) / 2, FILTERZ + 11 - INCH, fz, fz)]),
        "K39": BentPart(FILTER_DEPTH[int(p["filter_type"])], B - 160, t, {"left": FILTERZ - PAN_D, "right": FILTERZ - PAN_D}),
        "K43": BentPart(wb, wh, t, circular, cutouts=[(REG_Y + 10 - INCH, REG_Z + 10 - INCH, REG_B - 20, REG_H - 20)]),
        "K44": BentPart(p["l_register"] - 245, B - 2 * MARGIN, t, {s: 35 for s in circular}, holes=[(206.5, 40, WORKFLOW_D)]),
        "K45": BentPart(40, B - 160, t, {"left": TRAY_Z - PAN_D, "right": TRAY_Z - PAN_D}),
        "K48": BentPart(wb, wh, 2, circular, holes=[(wb / 2, wh / 2, 250)]),
        "K52": BentPart(300, H / 2 + 110 - BRACKET_Z, 3, {"left": 60, "right": 60, "bottom": 60},
                        holes=[(150, H / 2 - BRACKET_Z, 40)] + [(150 + 50 * i, H / 2 - BRACKET_Z + 50 * j, 9) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))]),
        "K53": BentPart(380, 420, 3, {s: 30 for s in circular}, holes=[(x, y, 9) for x in (50, 310) for y in (40, 380)]),
        "K55": BentPart(60, B - 2 * INCH, 3, {"left": 40, "right": 40}, holes=[(30, wb / 2 + s * 170, 9) for s in (-1, 1)]),
        "K92": fans.wall_for_four(wb, wh),
        "K98": fans.stiffener(wh),
        # Mirror images of coil wall and tray for the extract unit
        "K94": BentPart(wb, wh, t, circular, cutouts=[(wb - (REG_Y + 10 - INCH) - (REG_B - 20), REG_Z + 10 - INCH, REG_B - 20, REG_H - 20)]),
        "K95": BentPart(p["l_register"] - 245, B - 2 * MARGIN, t, {s: 35 for s in circular}, holes=[(p["l_register"] - 245 - 206.5, 40, WORKFLOW_D)]),
    } | rotor_sheets(p)


def rotor_sheets(p):
    """Partition around the rotor casing and its two supports. They are the same above and below the gap between the units."""
    B, case = p["cross_section"], he.rotor_case(p["cross_section"])
    wb, low = B - 2 * INCH, case / 2 - DECK_GAP / 2          # low = how far the casing reaches into each unit
    return {"K83": BentPart(wb, B - INCH - low, 1.5, {s: 25 for s in ("left", "right", "bottom", "top")}),
            "K84": BentPart((wb - case) / 2, low - INCH, 1.5, {"left": 25}),
            "K86": BentPart(wb, B - INCH - low, 2, {s: 30 for s in ("left", "right", "bottom", "top")})}


FILTERZ, REG_Y, REG_Z, TRAY_Z = 104, 140, 150, 108
BRACKET_Z = INNER2 + 40 + 30 + 3            # Cross member, damper, base plate
NODE_SET = (190, 240, 3, 120)                 # Gusset plate: length, height, thickness, distance from the centre


def sheet_parts(p):
    (a1, a2), (b1, b2), (c1, c2) = fields(p)
    h = p["cross_section"] - 2 * MARGIN
    ls = [(b2 - x, z - MARGIN, d) for x, z, d, _ in coil_holes(p)]
    n = DOOR_GAP - JOINT
    coil = {("K20", "K21"): panel_sheets(b2 - b1, h, ls)} if ls else {("K75", "K76"): panel_sheets(b2 - b1, h, cutout=floor_cutout(p))}
    if hx(p) == RUN_AROUND:
        coil[("K77", "K78")] = panel_sheets(b2 - b1, h, [(b2 - b1 - x, y, d) for x, y, d in ls])
    pairs = coil | {("K14", "K15"): panel_sheets(a2 - a1, p["cross_section"] - 2 * MARGIN), ("K16", "K17"): panel_sheets(b2 - b1, p["cross_section"] - 2 * MARGIN),
             ("K18", "K19"): panel_sheets(c2 - c1, p["cross_section"] - 2 * MARGIN),
             ("K22", "K23"): panel_sheets(a2 - a1 - n, h), ("K24", "K25"): panel_sheets(c2 - c1 - n, h),
             ("K26", "K27"): panel_sheets(p["cross_section"] - 2 * MARGIN, h, cutout=duct_cutout(p))}
    if p["top_intake"]:
        pairs |= {("K66", "K67"): panel_sheets(a2 - a1, h, cutout=ceiling_cutout(p)), ("K68", "K69"): panel_sheets(h, h)}
    out = {k: t for ids, metal_sheets in pairs.items() for k, t in zip(ids, metal_sheets)}
    if p["weatherproof"]:
        out |= {k: part for k, (_, part) in roof_parts(p).items()}
        if p["top_intake"]:
            out |= {"K73": ro.hood(opening(p)), "K74": ro.bracket(opening(p))}
    return out | bent_parts(p)


# ---------------------------------------------------------------- Internals
def filter_clamp(p, y, z, to):
    """Threaded rod on the filter wall with a claw in front of the filter frame. to = +1 or -1: direction towards the filter in Y."""
    x2 = 110 + FILTER_DEPTH[int(p["filter_type"])]
    k = Pos((92 + x2) / 2, y, z) * Rot(0, 90, 0) * Cylinder(4, x2 - 92)
    return Pos(chamber(p), 0, 0) * (k + cuboid(105, min(y - 6 * to, y + 34 * to), z - 15, 110, max(y - 6 * to, y + 34 * to), z + 15))


def register(p):
    """Fin block with feet, two headers and connecting stubs through the operating side."""
    x0, REG_T = coil_position(p), REG_DEPTH[hx(p)]
    k = cuboid(x0, REG_Y, REG_Z, x0 + REG_T, REG_Y + REG_B, REG_Z + REG_H)
    for y in (REG_Y + 40, REG_Y + REG_B - 70):
        k += cuboid(x0 + 30, y, TRAY_Z + 1.5, x0 + 100, y + 30, REG_Z)
    for x, z, _, d in coil_holes(p)[:2]:
        k += Pos(x, 100, REG_Z + REG_H / 2) * Cylinder(21, REG_H - 40)
        k += cuboid(x - 10, 100, REG_Z + 60, x + 10, REG_Y, REG_Z + REG_H - 60)
        k += Pos(x, 20, z) * Rot(90, 0, 0) * Cylinder(d / 2, 160)
    return k


def workflow(p):
    """Pipe bend under the tray, through the operating side to the outside."""
    x, z, _, d = coil_holes(p)[2]
    r = d / 2
    k = Pos(x, 102, (z + TRAY_Z) / 2) * Cylinder(r, TRAY_Z - z) + Pos(x, 31, z) * Rot(90, 0, 0) * Cylinder(r, 142 + 2 * r)
    return k & cuboid(x - 50, -40, z - 50, x + 50, 200, TRAY_Z)


def impeller(x0, B, H):
    """Backward curved radial impeller without housing, blades simplified as flat sheets. Axis X."""
    r = WHEEL_D / 2
    wheel = Pos(0, 0, 2) * (Cylinder(r, 4) - Cylinder(EYE / 2, 10))
    wheel += Pos(0, 0, WHEEL_B - 2) * Cylinder(r, 4) + Pos(0, 0, WHEEL_B - 22) * Cylinder(35, 40)
    for i in range(7):
        wheel += Rot(0, 0, i * 360 / 7) * Pos(r - 38, 0, WHEEL_B / 2) * Rot(0, 0, 52) * Box(92, 3, WHEEL_B - 6)
    wheel &= Pos(0, 0, WHEEL_B / 2) * Cylinder(r, 2 * WHEEL_B)
    return Pos(x0, B / 2, H / 2) * Rot(0, 90, 0) * wheel


def nozzle(x0, B, H):
    """Inlet cone: flange in front of the fan wall, neck dips 6 mm into the impeller."""
    d = Pos(0, 0, -1) * Cylinder(150, 2) + Pos(0, 0, 33) * Cylinder(115, 70)
    d -= Pos(0, 0, 30) * Cylinder(112, 100)
    return Pos(x0, B / 2, H / 2) * Rot(0, 90, 0) * d


def coil_end(p):
    """Rear end of whatever sits in the coil section, in X."""
    kind = hx(p)
    if kind == ROTOR:
        return wheel_x(p) + he.CASE_T / 2
    return coil_position(p) + REG_DEPTH[kind] + (sum(SEPARATOR) if kind == COOLING else 0)


def sealing_strip(x, p):
    """Four strips close the gap between partition and inner sheet, across the air direction."""
    _, B, H, _ = mass(p)
    a, i = PAN_D, INCH
    y1, y2, z1, z2 = LIP + 1, B - LIP - 1, LIP + 1, H - LIP - 1
    return [cuboid(x, y1, a, x + 20, y2, i), cuboid(x, y1, H - i, x + 20, y2, H - a),
            cuboid(x, a, z1, x + 20, i, z2), cuboid(x, B - i, z1, x + 20, B - a, z2)]


# ---------------------------------------------------------------- Flat roof, only for the weatherproof unit
def roof_rails(p):
    """[(y, x1, x2)] of front, middle and rear rail. With an intake on top the middle one starts behind the upstand."""
    L, B, _, _ = mass(p)
    return fr.rails(L, B, opening(p)[2] + ro.SHEET + ro.PLAY + ro.UP_FLANGE if p["top_intake"] else None)


def roof_parts(p):
    """{component: (where, bent part)} of the roof. Where is x for sheets and strips, the place of rails() for the rails."""
    L, B, _, _ = mass(p)
    s, o, places = p["roof_slope"], p["roof_overhang"], roof_rails(p)
    out = dict(zip(("K59", "K65"), fr.roof_sheets(L, B, s, o, places, ro.roof_cutout(opening(p)) if p["top_intake"] else None)))
    out |= dict(zip(("K63",), fr.cover_strips(L, B, s, o)))
    return out | {k: (place, fr.rail(place, B, GAP, s, L, o)) for k, place in zip(("K60", "K61", "K62"), places)}


def roof(p, t):
    """Rails on the outer profiles, seals, sheets that fall to the rear, cover strips over the joints."""
    L, B, H, _ = mass(p)
    s, o = p["roof_slope"], p["roof_overhang"]
    for k, (where, part) in roof_parts(p).items():
        if k in ("K60", "K61", "K62"):
            t[k] = [fr.rail_plane(where, H).location * part.part()]
            t["K64"].append(fr.rail_seal(where, B, H, GAP, s))
        else:   # the strip lies on top of the sheets
            level = fr.roof_plane(where, B, H, GAP, s, o).offset(-fr.SHEET if k == "K63" else 0)
            t[k] = [level.location * part.part()]


# ---------------------------------------------------------------- Intake on top
def intake(p, t):
    """Reveal and collar on the ceiling. On a weatherproof unit the collar passes through the roof and gets upstand, hood and brackets."""
    _, B, H, _ = mass(p)
    f = opening(p)
    x1, y1, x2, y2 = f
    t["K70"] = [cuboid(x1, y1, H - PAN_D, x2, y2, H) - cuboid(x1 + 3, y1 + 3, H - 2 * PAN_D, x2 - 3, y2 - 3, H + 1)]
    if not p["weatherproof"]:
        t["K71"] = [ro.collar(f, H, H + 60)]
        return
    s, o = p["roof_slope"], p["roof_overhang"]
    rim = ro.rim_height(f, lambda y: fr.underside(y, B, H, GAP, s) + fr.SHEET / math.cos(math.radians(s)))
    t["K71"] = [ro.collar(f, H, rim)]
    t["K72"] = [ro.roof_upstand(f, fr.roof_plane(0, B, H, GAP, s, o), rim)]
    t["K73"] = [ro.hood_plane(f, rim).location * ro.hood(f).part()]
    t["K74"] = [e.location * ro.bracket(f).part() for e in ro.bracket_planes(f, rim)]


# ---------------------------------------------------------------- Final assembly
def casing(p, t, lower=False):
    """Frame, panels, doors and reveals of one unit. Both units of a combined one have the same casing, only the openings between them and the pipes differ."""
    L, B, H, xp = mass(p)

    # Frame
    for axis, length, ka, ki in (("x", L, "K01", "K04"), ("y", B, "K02", "K05"), ("z", H, "K03", "K06")):
        outer, inner, webs = edge_profile(axis, length)
        t[ka] += four_edges(axis, outer, L, B, H)
        t[ki] += four_edges(axis, inner, L, B, H)
        for s in webs:
            t["K07"] += four_edges(axis, s, L, B, H)
    for x in xp:
        for length, levels, ka, ki in ((H, (front(x, 0), rear(x, 0, B)), "K08", "K09"), (B, (bottom(x, 0), top(x, B, H)), "K10", "K11")):
            outer, inner, webs, connector = upright_profile(length)
            for e in levels:
                t[ka].append(e.location * outer)
                t[ki].append(e.location * inner)
                t["K07"] += [e.location * s for s in webs]
                t["K13"] += [e.location * v for v in connector]
    corner = corner_node()
    top_bottom = [corner, corner.mirror(Plane.XY.offset(H / 2))]
    four = [f for k in top_bottom for f in (k, k.mirror(Plane.XZ.offset(-B / 2)))]
    t["K12"] += [f for k in four for f in (k, k.mirror(Plane.YZ.offset(L / 2)))]

    # Panels, the doors first: insulating core, strip and seal 1 belong to the filter door, 2 to the fan door
    A, R, V = fields(p)
    pb, ph, n = B - 2 * MARGIN, H - 2 * MARGIN, DOOR_GAP - JOINT

    def put(ids, levels, b, h, fixed=True, **kw):
        ka, ki, core, strip, tight = panel(b, h, **kw)
        for e in levels:
            o = e.location
            for k, f in zip((*ids, "K28", "K29", "K30"), (ka, ki, core, strip, tight)):
                t[k].append(o * f)
            if fixed:
                for x in (b / 6, b / 2, 5 * b / 6):
                    t["K31"] += [o * Pos(x, 0, 0) * holder(), o * Pos(x, h, 0) * Rot(0, 0, 180) * holder()]

    put(("K22", "K23"), [front(A[1] - n, MARGIN)], A[1] - A[0] - n, ph, False)
    put(("K24", "K25"), [front(V[1], MARGIN)], V[1] - V[0] - n, ph, False)
    ls = coil_holes(p)
    for (x1, x2), ids in ((A, ("K14", "K15")), (R, ("K16", "K17")), (V, ("K18", "K19"))):
        if ids[0] == "K14" and p["top_intake"]:   # the ceiling panel over the intake chamber has the opening
            put(ids, [bottom(x1, MARGIN)], x2 - x1, pb)
            put(("K66", "K67"), [top(x1, B - MARGIN, H)], x2 - x1, pb, cutout=ceiling_cutout(p))
            put(ids, [rear(x1, MARGIN, B)], x2 - x1, pb)
        elif ids[0] == "K16" and hx(p) == ROTOR:   # the wheel reaches through floor and ceiling between the units, no pipes at the front
            level = (top(x1, B - MARGIN, H), bottom(x1, MARGIN)) if lower else (bottom(x1, MARGIN), top(x1, B - MARGIN, H))
            put(("K75", "K76"), level[:1], x2 - x1, pb, cutout=floor_cutout(p))
            put(ids, [level[1], rear(x1, MARGIN, B)], x2 - x1, pb)
        else:
            put(ids, [bottom(x1, MARGIN), top(x1, B - MARGIN, H), rear(x1, MARGIN, B)], x2 - x1, pb)
    if not ls:
        put(("K16", "K17"), [front(R[1], MARGIN)], R[1] - R[0], ph)
    else:
        holes = [(R[1] - x, z - MARGIN, d) for x, z, d, _ in ls]
        put(("K77", "K78") if lower else ("K20", "K21"), [front(R[1], MARGIN)], R[1] - R[0], ph, holes=[(R[1] - R[0] - x, y, d) for x, y, d in holes] if lower else holes)
    if p["top_intake"]:
        put(("K68", "K69"), [end_face_in(MARGIN, MARGIN)], pb, ph)
    else:
        put(("K26", "K27"), [end_face_in(MARGIN, MARGIN)], pb, ph, cutout=duct_cutout(p))
    put(("K26", "K27"), [end_face_out(B - MARGIN, MARGIN, L)], pb, ph, cutout=duct_cutout(p))

    # Fittings: filter door hinged left, fan door right
    fixed, door = hinge()
    zu = latch()
    for z in (MARGIN + 100, H - MARGIN - 100):
        for mirrored, xb, xk in ((False, MARGIN - 1, A[1] - n), (True, L - MARGIN + 1, V[0] + n)):
            for k, f, x, y in (("K32", fixed, xb, -8), ("K33", door, xb, -8), ("K34", zu, xk, 0)):
                t[k].append(Pos(x, y, z) * (f.mirror(Plane.YZ) if mirrored else f))

    # Reveal and duct connection
    reveal = Pos(0, 0, PAN_D / 2) * (Box(500, 500, PAN_D) - Box(494, 494, 2 * PAN_D))
    frame = Pos(0, 0, -1.5) * (Box(556, 556, 3) - Box(500, 500, 10))
    for e in [end_face_in(B / 2, H / 2)] * (not p["top_intake"]) + [end_face_out(B / 2, H / 2, L)]:
        t["K56"].append(e.location * reveal)
        t["K57"].append(e.location * frame)


def internals(p, t, lower=False):
    """Filter, heat exchanger and fan, in the direction of the air of this unit."""
    _, B, H, xp = mass(p)
    f = {k: v.part() for k, v in bent_parts(p).items()}
    ls, kind = coil_holes(p), hx(p)

    # Filter section
    xf, yf = chamber(p) + 110, (B - FILTER[0]) / 2
    if p["filter_type"] == 1:
        t["K37"] = [Pos(xf, yf, FILTERZ) * load("DUMMY-1001")]
    else:
        t["K97"] = [panel_filter(xf, yf)]
    xw = xf + FILTER_DEPTH[int(p["filter_type"])]
    t["K38"] = [end_face_in(INCH, INCH, xw).location * f["K38"]]
    t["K39"] = [top(xf, B - 80, FILTERZ).location * f["K39"]]
    t["K40"] = [filter_clamp(p, y, z, s) for y, s in ((yf - 14, 1), (B - yf + 14, -1)) for z in (FILTERZ + 146, FILTERZ + 446)]

    # Coil section
    walls = [xw + 2]                                       # where a partition needs sealing strips
    if kind != ROTOR:
        xr, x0 = xp[0] + 170, coil_position(p)
        walls.append(xr + 2)
        t["K94" if lower else "K43"] = [end_face_in(INCH, INCH, xr).location * f["K43"]]
        if kind == ELECTRIC:
            t["K90"] = [electric(p)]
        else:
            t[{HEATING: "K42", COOLING: "K87", RUN_AROUND: "K89"}[kind]] = [register(p)]
            t["K95" if lower else "K44"] = [bottom(xr + 5, MARGIN, TRAY_Z).location * f["K44"]]
            t["K45"] = [top(x, B - 80, TRAY_Z).location * f["K45"] for x in (xr + 40, xr + 255)]
            t["K46"] = [workflow(p)]
        if kind == COOLING:
            low = TRAY_Z + 1.5
            t["K88"] = [Pos(x0 + REG_DEPTH[kind] + SEPARATOR[0], REG_Y, low) * he.droplet_separator(REG_B, REG_Z + REG_H - low, SEPARATOR[1])]
        t["K47"] = [Pos(x, PAN_D / 2, z) * Rot(90, 0, 0) * (Cylinder(d / 2, PAN_D) + Pos(0, 0, PAN_D / 2 + 2) * Cylinder(d / 2 + 5, 4) - Cylinder(r / 2, 2 * PAN_D))
                    for x, z, d, r in ls]

    # Fan section
    xv = xp[1] + 46
    walls.append(xv + 3)
    t["K41"] = [s for x in walls for s in sealing_strip(x, p)]
    if p["fan_type"] == FAN_FOUR:
        t["K92"] = [end_face_in(INCH, INCH, xv).location * f["K92"]]
        t["K93"] = [Pos(xv + 2, INCH + y, INCH + z) * sum(fans.ec_fan(250)[1:], fans.ec_fan(250)[0]) for y, z in fans.centres(B - 2 * INCH, H - 2 * INCH)]
    else:
        fan_on_wall(p, t, f, xv)


def fan_on_wall(p, t, f, xv):
    """One large impeller behind the fan wall, on a bracket with dampers or as an EC fan hanging on the wall."""
    _, B, H, _ = mass(p)
    t["K48"] = [end_face_in(INCH, INCH, xv).location * f["K48"]]
    t["K49"] = [nozzle(xv, B, H)]
    if p["fan_type"] == FAN_EC:
        t["K91"] = [Pos(xv + 2, B / 2, H / 2) * fans.ec_fan(355, fans.STIFF_T)[1]]
        rod, half = fans.SIZES[355]["rod"], fans.STIFF_B / 2
        t["K98"] = [end_face_in(B / 2 + s * rod - half, INCH + 30, xv + 2).location * f["K98"] for s in (-1, 1)]
        return
    xl = xv + 64
    t["K50"] = [impeller(xl, B, H)]
    xm = xl + WHEEL_B
    t["K51"] = [Pos(xm + MOTOR_L / 2, B / 2, H / 2) * load("DUMMY-1002")]
    xk = xm + MOTOR_L
    t["K52"] = [end_face_in(B / 2 - 150, BRACKET_Z, xk).location * f["K52"]]
    xg = xk - 260
    # Stiffeners: gusset plates in front of the bracket, welded to bracket and base plate
    three = extrude(Plane.XZ * area((xk, BRACKET_Z), (xk - NODE_SET[0], BRACKET_Z), (xk - NODE_SET[0], BRACKET_Z + 15), (xk - 15, BRACKET_Z + NODE_SET[1]), (xk, BRACKET_Z + NODE_SET[1])), amount=NODE_SET[2] / 2, both=True)
    t["K58"] = [Pos(0, B / 2 + y, 0) * three for y in (-NODE_SET[3], NODE_SET[3])]
    t["K53"] = [bottom(xg, B / 2 - 210, BRACKET_Z - 3).location * f["K53"]]
    places = [(xg + a, B / 2 + b) for a in (50, 310) for b in (-170, 170)]
    t["K54"] = [Pos(x, y, INNER2 + 55) * load("DUMMY-1003") for x, y in places]
    t["K55"] = [top(xg + a - 30, B - INCH, INNER2 + 40).location * f["K55"] for a in (50, 310)]


def panel_filter(x, y):
    """Panel filter with cardboard frame and pleated medium, simplified."""
    d = FILTER_DEPTH[2]
    return cuboid(x, y, FILTERZ, x + d, y + FILTER[0], FILTERZ + FILTER[1]) - cuboid(x - 1, y + 20, FILTERZ + 20, x + 20, y + FILTER[0] - 20, FILTERZ + FILTER[1] - 20)


def electric(p):
    """Electric heater with its conduit through the operating side."""
    x0 = coil_position(p)
    x, z, _, d = coil_holes(p)[0]
    return Pos(x0, REG_Y, REG_Z) * he.electric_heater(REG_B, REG_H, REG_DEPTH[ELECTRIC]) + Pos(x, 35, z) * Rot(90, 0, 0) * Cylinder(d / 2, 130)


# ---------------------------------------------------------------- Combined unit
def recovery(p, t):
    """What joins both units: bearing strips, connector plates and the heat recovery. Coordinates of the combined unit, lower edge at z = 0."""
    L, B, H, xp = mass(p)
    z1, z2, mid = H, H + DECK_GAP, H + DECK_GAP / 2
    t["K79"] = [cuboid(5, y, z1, L - 5, y + TAPE_B, z2) for y in (5, B - 5 - TAPE_B)]
    t["K79"] += [cuboid(x - w / 2, 5 + TAPE_B, z1, x + w / 2, B - 5 - TAPE_B, z2) for x, w in ((5 + TAPE_B / 2, TAPE_B), (L - 5 - TAPE_B / 2, TAPE_B), *((x, POST_B) for x in xp))]
    w, d, h = PLATE
    t["K80"] = [cuboid(x, y, mid - h / 2, x + w, y + d, mid + h / 2) for x in (5, L - 5 - w) for y in (-d, B)]
    if hx(p) == RUN_AROUND:
        e = extract(p)
        up, down = coil_holes(p), coil_holes(e)
        t["K96"] = he.circuit([(x, z + lift(p)) for x, z, *_ in up[:2]], [(L - x, z) for x, z, *_ in down[:2]], -60, TUBE_D)
        return
    f = {k: v.part() for k, v in rotor_sheets(p).items()}
    x, case = wheel_x(p), he.rotor_case(p["cross_section"])
    casing_, wheel = he.rotor(case)
    t["K82"], t["K85"] = ([Pos(x, B / 2, mid) * k] for k in (casing_, wheel))
    a, b = he.CASE_T / 2, case / 2
    t["K81"] = [Pos(x, B / 2, mid) * (Box(2 * a + 2 * RING, case + 2 * RING, DECK_GAP + 2 * PAN_D) - Box(2 * a, case, 400))]
    # Partition: above and below the casing full width, beside it narrow strips. In the lower unit the sheets under the casing carry it
    xw, top_, low = x - a, mid + b, mid - b
    upper_floor, lower_ceiling = z2 + INCH, H - INCH
    t["K83"] = [end_face_in(INCH, top_, xw).location * f["K83"]]
    t["K86"] = [end_face_in(INCH, INCH, xw).location * f["K86"], end_face_out(B - INCH, INCH, x + a).location * f["K86"]]
    for z in (upper_floor, low):
        height = low_height(p)
        t["K84"].append(end_face_in(INCH, z, xw).location * f["K84"])
        t["K84"].append(Plane((xw, B - INCH, z + height), x_dir=(0, -1, 0), z_dir=(1, 0, 0)).location * f["K84"])
    # Sealing strips beside, above and below
    s, i, o = PAN_D, INCH, LIP + 1
    xs, xe = xw + 3, xw + 23
    for z, ceiling in ((z2, True), (0, False)):
        t["K41"] += [cuboid(xs, s, z + o, xe, i, z + H - o), cuboid(xs, B - i, z + o, xe, B - s, z + H - o)]
        far = (z + H - i, z + H - s) if ceiling else (z + s, z + i)
        t["K41"].append(cuboid(xs, o, far[0], xe, B - o, far[1]))
        level = (z + s, z + i) if ceiling else (H - i, H - s)
        t["K41"] += [cuboid(xs, o, level[0], xe, B / 2 - b - RING, level[1]), cuboid(xs, B / 2 + b + RING, level[0], xe, B - o, level[1])]


def low_height(p):
    """Height of the narrow partition sheets beside the rotor casing."""
    return he.rotor_case(p["cross_section"]) / 2 - DECK_GAP / 2 - INCH


def one_unit(p, lower=False):
    t = {f"K{i:02d}": [] for i in range(1, 99)}
    # The roof and the intake chamber belong to the supply unit, below the chamber the section of the extract fan is that much longer
    casing(p | {"l_filter": chamber(p) + p["l_filter"], "top_intake": 0} if lower else p, t, lower)
    if lower:   # the extract air flows against x
        own, e = {k: [] for k in t}, extract(p)
        internals(e, own, True)
        swap = Plane.YZ.offset(mass(p)[0] / 2)
        for k, v in own.items():
            t[k] += [x.mirror(swap) for x in v]
        return t
    internals(p, t)
    if p["weatherproof"]:
        roof(p, t)
    if p["top_intake"]:
        intake(p, t)
    return t


def build(p):
    """All parts. Of a combined unit the supply unit comes first in every list, then the extract unit, then what joins both."""
    L, B, _, xp = mass(p)
    extract(p)                                             # also checks that the choices go together
    t = one_unit(p)
    if p["combined"]:
        below = one_unit(p, lower=True)
        up = Pos(0, 0, lift(p))
        t = {k: [up * x for x in v] + below[k] for k, v in t.items()}
        recovery(p, t)
    # Base frame: side rails carry only the outer profiles
    gh = p["base_frame_h"]
    if p["own_base_frame"]:
        f = {k: v.part() for k, v in bent_parts(p).items() if k in ("K35", "K36")}
        t["K35"] = [front(L, -gh).location * f["K35"], rear(0, -gh, B).location * f["K35"]]
        t["K36"] = [end_face_in(3, 6 - gh, x).location * f["K36"] for x in (0.5, xp[0] - 15, xp[1] - 15)] + [end_face_out(B - 3, 6 - gh, L - 0.5).location * f["K36"]]
    return t


OUTER = ("K01", "K02", "K03", "K08", "K10", "K14", "K16", "K18", "K20", "K22", "K24", "K26", "K31", "K32", "K33", "K34", "K35", "K36", "K57",
         "K59", "K60", "K61", "K62", "K63", "K65", "K66", "K68", "K71", "K72", "K73", "K74", "K75", "K77", "K80")
INNER = ("K04", "K05", "K06", "K09", "K11", "K13", "K15", "K17", "K19", "K21", "K23", "K25", "K27", "K38", "K39", "K40", "K42", "K43", "K44",
         "K45", "K46", "K48", "K49", "K50", "K51", "K52", "K53", "K55", "K58", "K67", "K69",
         "K76", "K78", "K82", "K83", "K84", "K85", "K86", "K87", "K88", "K89", "K90", "K91", "K92", "K93", "K94", "K95", "K98")


def separation_line(parts):
    """Smallest distance between metal inside and metal outside, measured over all pairs. Pipes in penetrations count."""
    boxes = lambda ks: [(f, f.bounding_box()) for k in ks for f in parts.get(k, [])]  # noqa: E731
    pairs = []
    for a, ba in boxes(OUTER):
        for b, bb in boxes(INNER):
            d = [max(0, u1 - o2, u2 - o1) for u1, o1, u2, o2 in ((ba.min.X, ba.max.X, bb.min.X, bb.max.X), (ba.min.Y, ba.max.Y, bb.min.Y, bb.max.Y),
                                                                (ba.min.Z, ba.max.Z, bb.min.Z, bb.max.Z))]
            pairs.append((math.hypot(*d), len(pairs), a, b))
    pairs.sort(key=lambda q: q[:2])
    best = 1e9
    for bottom_, _, a, b in pairs:
        if bottom_ >= best:
            break
        best = min(best, a.distance_to(b))
    return best


def metrics(p, parts):
    """Measured on the supply unit in its own coordinates, what concerns both units is measured on all parts."""
    if p["combined"]:
        down = Pos(0, 0, -lift(p))
        own = {k: [down * f for f in parts[k]] for k in ("K59", "K60", "K61", "K62", "K65", "K66", "K70", "K71", "K72", "K73") if parts.get(k)}
        own |= {"K57": parts["K57"][:-2]}
    else:
        own = parts
    bb = lambda k, i=0: parts[k][i].bounding_box()  # noqa: E731
    filt = bb("K37" if parts.get("K37") else "K97")
    rotor_ = hx(p) == ROTOR
    # Clear door opening: between the lips of corner profile and post, measured on the inner profiles
    clear_width_b = bb("K09").min.X - LIP
    clear_width_h = parts["K04"][2].bounding_box().min.Z - parts["K04"][0].bounding_box().max.Z
    q = p["air_volume_m3h"] / 3600
    fan_start = bb("K49").min.X if parts.get("K49") else bb("K93").min.X
    hole = lambda k: max(w.bounding_box().size.Y * w.bounding_box().size.Z for f in parts[k][0].faces() for w in f.inner_wires()) * 1e-6  # noqa: E731
    middle = lambda b: (b.min.X + b.max.X) / 2  # noqa: E731
    walls = [bb(k).size.Y for k in ("K38", "K43", "K48", "K92", "K83") if parts.get(k)]
    return {"casing_length": max(f.bounding_box().max.X for f in parts["K12"]) - min(f.bounding_box().min.X for f in parts["K12"]),
            "filter_post": middle(bb("K08", 0)), "fan_post": middle(bb("K08", 2)), "clear_width": bb("K17", 1).min.Y - bb("K17", 2).max.Y if rotor_ else bb("K17", 2).min.Y - bb("K21").max.Y,
            "partition_width": max(walls, key=lambda x: abs(x - (p["cross_section"] - 114))),   # the one that is furthest off
            "separation_mm": separation_line(parts),
            "filter_removal_clearance_b_mm": clear_width_b - filt.size.X, "filter_removal_clearance_h_mm": clear_width_h - filt.size.Z,
            "calc_filter_velocity_ms": q / (filt.size.Y * filt.size.Z * 1e-6), "calc_register_velocity_ms": he.rotor_velocity(p["air_volume_m3h"], p["cross_section"]) if rotor_ else q / hole("K43"),
            "register_distance_door_mm": bb("K83" if rotor_ else "K43").min.X - filt.max.X,
            "fan_intake_distance_mm": fan_start - coil_end(p),
            "doors_count": len(parts["K22"]) + len(parts["K24"]), "fans_count": len(parts.get("K50", [])) + len(parts.get("K91", [])) + len(parts.get("K93", [])),
            "units_count": len(parts["K12"]) // 8, "heat_recovery_count": len(parts.get("K85", [])) + len(parts.get("K89", [])), "post_offset_mm": post_offset(parts), "unit_pitch": bb("K12").min.Z - min(f.bounding_box().min.Z for f in parts["K12"]),
            "extract_filter_clearance_mm": extract_clearance(p, parts), "base_frame_parts": len(parts.get("K35", [])) + len(parts.get("K36", []))} | roof_metrics(p, own) | intake_metrics(p, own)


def post_offset(parts):
    """Largest distance in X between a post of the supply unit and the one below it."""
    x = [sum((f.bounding_box().min.X, f.bounding_box().max.X)) / 2 for f in parts["K08"]]
    return max((min(abs(a - b) for b in x[4:]) for a in x[:4]), default=0.0) if len(x) > 4 else 0.0


def extract_clearance(p, parts):
    """Width left when the filter of the extract unit is pulled out through the door below the supply fan. 0 without an extract unit."""
    if not p["combined"]:
        return 0.0
    filt = (parts.get("K37") or parts["K97"])[1].bounding_box()
    return mass(p)[0] - LIP - max(f.bounding_box().max.X for f in parts["K09"]) - filt.size.X


def roof_metrics(p, parts):
    """Measured on the roof, calc_ with the loads from the parameters. Without a roof only the number of sheets."""
    L, B, H, _ = mass(p)
    sheets = parts.get("K59", []) + parts.get("K65", [])
    out = {"roof_sheets_count": len(sheets)}
    if not sheets:
        return out
    b = [f.bounding_box() for f in sheets]
    top_face = max((f for f in sheets[0].faces() if f.normal_at().Z > 0.9), key=lambda f: f.area)
    n = top_face.normal_at()
    span = max(parts[b_][0].bounding_box().min.Y - parts[a][0].bounding_box().min.Y for a, b_ in (("K60", "K61"), ("K61", "K62")))
    screws = sum(len(k.holes) for _, k in roof_parts(p).values())
    area_ = (max(x.max.X for x in b) - min(x.min.X for x in b)) * (b[0].max.Y - b[0].min.Y)
    rail_ = parts["K62"][0].bounding_box()
    return out | {"roof_overhang_mm": min(-min(x.min.X for x in b), max(x.max.X for x in b) - L, -b[0].min.Y, b[0].max.Y - B),
                  "roof_slope_deg": math.degrees(math.atan2(n.Y, n.Z)), "roof_gap_mm": rail_.max.Z - H,
                  "calc_roof_deflection_mm": roof_loads.snow_deflection(p["snow_load"], span, fr.SHEET),
                  "calc_roof_safety": roof_loads.snow_safety(p["snow_load"], span, fr.SHEET, 140),
                  "calc_roof_uplift_n": roof_loads.uplift_per_screw(WIND, SUCTION, area_, screws)}


def intake_metrics(p, parts):
    """Measured on reveal, roof and hood."""
    if not parts.get("K70"):
        return {"top_opening_count": 0}
    q = p["air_volume_m3h"] / 3600
    clear = parts["K70"][0].bounding_box()
    a, b = clear.size.X - 6, clear.size.Y - 6
    out = {"top_opening_count": len(parts["K66"]), "end_opening_count": len(parts["K57"]), "calc_intake_velocity_ms": q / (a * b * 1e-6)}
    if "K73" in parts:
        hood, rim, roof_ = parts["K73"][0].bounding_box(), parts["K71"][0].bounding_box(), parts["K72"][0].bounding_box()
        out |= {"intake_hoods_count": len(parts["K73"]), "hood_cover_mm": rim.max.Z - hood.min.Z,
                "hood_overhang_mm": min(rim.min.X + ro.FLANGE - hood.min.X, rim.min.Y + ro.FLANGE - hood.min.Y),
                "roof_upstand_mm": roof_.max.Z - fr.underside(opening(p)[1], p["cross_section"], p["cross_section"], GAP, p["roof_slope"]) - fr.SHEET,
                "calc_hood_velocity_ms": q / (2 * (a + b) * (hood.max.Z - 2 - rim.max.Z) * 1e-6)}
    return out


def cross_sections(p):
    s, k = LEG, CHAMBER
    outer = [{"start": [0, 0], "end": [0, k], "direction": "v", "distance": -22}, {"start": [s - WALL, k], "end": [s, k], "direction": "h", "distance": 14}]
    inner = [{"start": [INNER1, INNER1], "end": [INNER2, INNER1], "direction": "h", "distance": -10},
             {"start": [LIP, INNER2 - LIP_D], "end": [LIP, INNER2], "direction": "v", "distance": 10}]
    x, i1, i2 = mass(p)[3][0], INNER1, INNER2   # the drawn post stands at x
    pf_a = [{"start": [x - PF_B, k - WALL], "end": [x - PF_B, k], "direction": "v", "distance": 85}, {"start": [x + PF_B - WALL, k], "end": [x + PF_B, k], "direction": "h", "distance": 14}]
    pf_i = [{"start": [x - PF_IB, i1], "end": [x + PF_IB, i1], "direction": "h", "distance": -10}, {"start": [x + PF_LIP, i2 - LIP_D], "end": [x + PF_LIP, i2], "direction": "v", "distance": 10}]
    alu = {"stock": "Extruded profile, wall 2 mm"}
    notch = {n: f"Lips at both ends {LIP - LEG} mm notched: {t}" for n, t in (("y", "both lips"), ("z", "only the lip parallel to the operating side"))}
    return {"K01": {"axis": "x", "mass": outer} | alu, "K02": {"axis": "y"} | alu, "K03": {"axis": "z", "mass": outer} | alu,
            "K04": {"axis": "x", "mass": inner} | alu, "K05": {"axis": "y", "note": notch["y"]} | alu, "K06": {"axis": "z", "mass": inner, "note": notch["z"]} | alu,
            "K08": {"axis": "z", "mass": pf_a} | alu, "K09": {"axis": "z", "mass": pf_i} | alu, "K10": {"axis": "y", "mass": pf_a} | alu, "K11": {"axis": "y", "mass": pf_i} | alu}


def interior_view(p):
    """Second assembly drawing: doors, front panels and their fittings left out."""
    front_, units = [], 2 if p["combined"] else 1
    for i in range(units):
        front_ += [f"{k}.{i + 1}" for k in ("K22", "K23", "K24", "K25")]
        # Panel numbers in K28 to K30 per unit: 1 and 2 doors, then three fixed panels each, 12 is the front panel of the coil section
        front_ += [f"{k}.{14 * i + j}" for k in ("K28", "K29", "K30") for j in (1, 2, 12)]
        front_ += [f"K31.{72 * i + j}" for j in range(55, 61)]
        front_ += [f"{k}.{4 * i + j}" for k in ("K33", "K34") for j in range(1, 5)]
        if hx(p) == ROTOR:
            front_ += [f"{k}.{3 * (i + 1)}" for k in ("K16", "K17")]
        else:
            front_ += [f"{k}.1" for k in (("K77", "K78") if i else ("K20", "K21"))]
    return front_


def detail_section(p):
    """Horizontal section through the front left corner with the filter door, shows the thermal break."""
    return {"z": p["cross_section"] / 2, "pane": [0, 150, 0, 110], "mass": [
        {"start": [CHAMBER, 104], "end": [INNER1, 104], "direction": "h", "distance": 12},
        {"start": [0, 104], "end": [INNER2, 104], "direction": "h", "distance": 22},
        {"start": [150, 0], "end": [150, PAN_D], "direction": "v", "distance": 4}]}


# ---------------------------------------------------------------- Verifications
def fem(p, parts):
    L, B, H, (xa, xb) = mass(p)
    alu = {"e": 70000, "nu": 0.33, "yield_strength": 160}
    pa = {"e": 6000, "nu": 0.35, "yield_strength": 90}
    steel = {"e": 210000, "nu": 0.3, "yield_strength": 235}
    # 1. Post at 1000 Pa negative pressure: the neighbouring panels press on the lips
    dp, input_field = 1000e-6, (p["l_register"] + p["l_fan"]) / 2
    outer, inner, webs, _ = upright_profile(H)
    force = dp * input_field * (H - 2 * LEG)
    lips = [[s * PF_LIP if s < 0 else PF_IB, LIP, INNER2 - LIP_D, -PF_IB if s < 0 else PF_LIP, H - LIP, INNER2 - LIP_D] for s in (-1, 1)]
    upright = {"name": "upright", "title": "Post at 1000 Pa negative pressure", "mesh": 9,
               "solid": [{"form": outer} | alu, {"form": inner} | alu] + [{"form": s} | pa for s in webs],
               "fixed": [{"box": [-60, y, 0, 60, y, CHAMBER]} for y in (LEG, H - LEG)]
               + [{"box": [-60, y, INNER1, 60, y, INNER2]} for y in (LIP, H - LIP)],
               "last": [{"box": b, "force": [0, 0, force / 2]} for b in lips],
               "assumption": "Ends clamped, panels themselves do not contribute"}
    crane = []
    if p["own_base_frame"]:   # otherwise the separate base frame is lifted, its project calculates that
        # 3. Side rail during crane lifting: half the unit mass, applied twice, tube through the crane holes
        density = {"K28": 80, "K37": 60, "K42": 1100, "K50": 1500, "K51": 5000, "K54": 1200, "K30": 1200, "K41": 1200, "K47": 1150, "K29": 1400, "K56": 1400, "K07": 1300, "K12": 1350,
                   "K79": 1350, "K81": 1400, "K82": 900, "K85": 450, "K87": 1100, "K88": 1000, "K89": 1100, "K90": 2500, "K91": 3300, "K93": 3300, "K96": 4000, "K97": 90}
        alu_k = ("K01", "K02", "K03", "K04", "K05", "K06", "K08", "K09", "K10", "K11", "K13")
        m = sum(f.volume * 1e-9 * density.get(k, 2700 if k in alu_k else 7850) for k, v in parts.items() for f in v) + p["roof_weight"]
        carrier, gh = parts["K35"][0], p["base_frame_h"]
        crane = [{"name": "base_frame", "title": "Side rail during crane lifting at 2 g", "mesh": 18,
                "solid": [{"form": carrier} | steel],
                "fixed": [{"box": [x - 18.1, -1, -gh / 2 + 1, x + 18.1, 4, -gh / 2 + 18.1]} for x in (300, L - 300)],
                "last": [{"box": [5, 6, 0, L - 5, 40, 0], "force": [0, 0, -m * 9.81]}],
                "assumption": f"Mass {m:.0f} kg from the model, load evenly on the top flange"}]
    return [upright, bracket_case(p, parts) if p["fan_type"] == FAN_BRACKET else fan_wall_case(p), *crane, heat_case(p, True), heat_case(p, False)]


def bracket_case(p, parts):
    """Motor bracket: impeller and motor with twice their own weight (lifting, shocks)."""
    steel, mid = {"e": 210000, "nu": 0.3, "yield_strength": 235}, lift(p) + p["cross_section"] / 2
    motor, bracket, plate = parts["K51"][0], parts["K52"][0], parts["K53"][0]
    bm, bp = motor.bounding_box(), plate.bounding_box()
    d = [t.bounding_box() for t in parts["K54"][:4]]
    g = 2 * 9.81
    mass_motor = motor.volume * 1e-9 * 5000
    # The circular face of the dampers is imprinted into the plate so that the support acts only there
    foot = [Pos(b.center().X, b.center().Y, bp.min.Z - 2.5) * Cylinder(20, 5) for b in d]
    return {"name": "motor_bracket", "title": "Motor bracket at 2 g", "mesh": 14, "fine": [[bm.max.X - 1, bm.min.Y - 20, mid - 100, bm.max.X + 5, bm.max.Y + 20, mid + 100, 7]],
                 "solid": [{"form": f} | steel for f in (bracket, plate, *parts["K58"][:2])] + [ {"form": motor, "e": 70000, "nu": 0.33, "yield_strength": 160}]
                 + [{"form": f} | steel for f in foot],
                 "fixed": [{"box": [b.min.X, b.min.Y, bp.min.Z - 5, b.max.X, b.max.Y, bp.min.Z - 5]} for b in d],
                 "last": [{"box": [bm.min.X, bm.min.Y, bm.min.Z, bm.min.X, bm.max.Y, bm.max.Z], "force": [0, 0, -MASS_IMPELLER * g]},
                          {"box": [bm.min.X + 1, bm.min.Y, bm.min.Z, bm.max.X, bm.max.Y, bm.max.Z], "force": [0, 0, -mass_motor * g]}],
                 "assumption": "Dampers as rigid feet, motor bolted as a solid cylinder"}


def fan_wall_case(p):
    """Fan wall with one or four EC fans on it, at twice their own weight. The fans hang in front of the wall on four rods each."""
    size, width = 355 if p["fan_type"] == FAN_EC else 250, p["cross_section"] - 2 * INCH
    steel, far = {"e": 210000, "nu": 0.3, "yield_strength": 140}, fans.depth(size)
    wall, bodies = fans.arrangement(size, width, width)
    kg = EC_MASS[size]
    load_ = []
    for b in (x.bounding_box() for x in bodies):
        load_.append({"box": [far - fans.ARM_T - fans.SIZES[size]["motor_l"] + 1, b.min.Y, b.min.Z, far, b.max.Y, b.max.Z], "force": [0, 0, -2 * 9.81 * kg]})
    return {"name": "fan_wall", "title": "Fan wall with EC fan at 2 g" if size == 355 else "Fan wall with four EC fans at 2 g", "mesh": 24,
            "fine": [[-3, b.min.Y, b.min.Z, 32, b.max.Y, b.max.Z, 8] for b in (x.bounding_box() for x in bodies)],
            "solid": [{"form": wall} | steel] + [{"form": x, "e": 210000, "nu": 0.3, "yield_strength": 235} for x in bodies],
            "fixed": [{"box": [-3, y1, z1, 1, y2, z2]} for y1, z1, y2, z2 in ((-1, -1, 0.1, width + 1), (width - 0.1, -1, width + 1, width + 1), (-1, -1, width + 1, 0.1), (-1, width - 0.1, width + 1, width + 1))],
            "last": load_, "assumption": f"{kg} kg per fan, wall clamped at its flanges, cones and impellers do not stiffen it"}


def heat_case(p, separated):
    """Slice through the corner profile lengthwise with the beginnings of rear and bottom panel. Comparison with aluminium strips."""
    a, d, b = 200, 12, 40
    outer, inner, lh, lv, webs = corner_profile_faces()
    s = lambda f: extrude(f, amount=d)  # noqa: E731
    frame_i = s(inner) + s(lh) + s(lv)
    q = lambda x1, y1, x2, y2: cuboid(x1, y1, 0, x2, y2, d)  # noqa: E731
    u = MARGIN
    def wall(swap):
        """Panel edge: outer sheet, inner sheet, strip, core, seal, local x in the wall, y inwards."""
        t = [q(u, 0, a, SHEET_METAL) + q(u, 0, u + SHEET_METAL, BEND_DOWN), q(u, PAN_D - SHEET_METAL, a, PAN_D) + q(u, PAN_D - BEND_DOWN, u + SHEET_METAL, PAN_D),
             q(u, BEND_DOWN, u + STRIP, PAN_D - BEND_DOWN), None, q(u, PAN_D, u + TIGHT_B, PAN_D + TIGHT_D)]
        core = q(u, SHEET_METAL, a, PAN_D - SHEET_METAL)
        for f in t[:3]:
            core -= f
        t[3] = core
        return [f.mirror(Plane((0, 0, 0), z_dir=(1, -1, 0))) for f in t] if swap else t
    lam = (50, 50, 0.17, 0.04, 0.25)
    solid = [{"form": s(outer), "lambda": 200}, {"form": frame_i, "lambda": 200}]
    solid += [{"form": s(f), "lambda": 0.3 if separated else 200} for f in webs]
    for w in (wall(False), wall(True)):
        solid += [{"form": f, "lambda": l} for f, l in zip(w, lam)]
    # Still air in profile and gaps as a solid with equivalent conductivity (radiation and circulation included)
    air = q(0, 0, u, INNER2) + q(0, 0, INNER2, u) + q(u, PAN_D, LIP, INNER2) + q(PAN_D, u, INNER2, LIP)
    for k in solid:
        air -= k["form"]
    air_parts = [x for x in air.solids() if x.volume > 1]
    solid += [{"form": x, "lambda": 0.1} for x in air_parts]
    return {"name": "heat" if separated else "heat_without", "kind": "heat", "solid": solid, "mesh": b / 4,
            "fine": [[0, 0, 0, 82, 82, d, 4]],
            "title": "Thermal bridge corner profile, " + ("PA strips" if separated else "aluminium strips for comparison"),
            "margin": [{"box": [[0, 0, 0, a, 0, d], [0, 0, 0, 0, a, d]], "t": 0, "alpha": 23},
                     {"box": [[INNER2, INNER2, 0, LIP, INNER2, d], [INNER2, INNER2, 0, INNER2, LIP, d], [LIP, PAN_D, 0, a, PAN_D, d], [PAN_D, LIP, 0, PAN_D, a, d]], "t": 20, "alpha": 8}],
            "assumption": "20 °C inside, 0 °C outside, heat transfer 8 and 23 W/(m² K), air in the chambers 0.1 W/(m K)"}


def push_time(width, height):
    """Seconds a person pushes with 20 N at the latch. They let go as soon as the door swings on far enough by itself: a light door needs longer than a wide one, which would slam into the stop otherwise."""
    inertia = 21 * width * (height - 100) * 1e-6 * (width * 1e-3) ** 2 / 3   # door of 21 kg/m²
    def swing(end):
        angle = speed = t = 0.0
        while t < end or speed > 0:
            speed += 0.005 * ((20 * (width - 35) * 1e-3 if t < end else 0) - 3 - 2 * speed) / inertia
            angle, t = angle + 0.005 * max(speed, 0), t + 0.005
        return math.degrees(angle)
    end = 0.3
    while swing(end) < 97 and end < 1.5:
        end += 0.01
    return round(end, 3)


def motion(p, parts):
    L, B, H, _ = mass(p)
    xb, a, mid = MARGIN - 1, fields(p)[0], lift(p) + H / 2
    door = {"name": "filter_door", "title": "Open filter door by hand", "elapsed": 3.0, "step": 0.001,
            "solid": [{"name": "door", "parts": ["K22.1", "K23.1", "K28.1", "K29.1", "K30.1", "K33.1", "K33.3", "K34.1", "K34.3"],
                         "hinge_distance": H - 2 * MARGIN - 200,
                         "pivots": [{"kind": "turn", "axis": [0, 0, 1], "point": [xb, -8, mid], "limits": [-105, 0], "damping": 2.0, "friction": 3.0}]}],
            "forces": [{"solid": "door", "point": [a[1] - 35, -30, mid], "force": [0, -20, 0], "co_rotating": True, "end": push_time(a[1] - xb, H)}],
            "assumption": "Hand force 20 N until the door swings on to about 97° by itself, friction hinges with 3 Nm in total and damping 2 Nm s so that the door does not hit the stop"}
    if p["fan_type"] != FAN_BRACKET:   # EC fans are balanced as one piece and hang on the wall without dampers
        return [door]
    # Unbalance to G 6.3: force = rotor mass times 6.3 mm/s times angular velocity
    f = MASS_IMPELLER * 6.3e-3 * 2 * math.pi * SPEED_HZ
    k, c = 4 * DAMPER_K, 4 * DAMPER_C
    wheel = parts["K50"][0].bounding_box().center()
    vent = {"name": "fan", "title": "Fan on vibration dampers", "elapsed": 2.0, "step": 0.0005, "gravity_force": (0, 0, 0), "exaggeration": 300,
            "solid": [{"name": "drive_unit", "parts": ["K50.1", "K51.1", "K52.1", "K53.1", "K58.1", "K58.2"],
                         "pivots": [{"name": "crosswise", "kind": "thrust", "axis": [0, 1, 0], "stiffness": k, "damping": c},
                                     {"name": "high", "kind": "thrust", "axis": [0, 0, 1], "stiffness": k, "damping": c}]}],
            "forces": [{"solid": "drive_unit", "point": [wheel.X, wheel.Y, wheel.Z], "rotating": {"axis": "x", "amount": f, "hz": SPEED_HZ, "run_up": 0.5}}],
            "collision": False, "assumption": f"Balance quality G 6.3, {SPEED_HZ * 60:.0f} rpm, excitation {f:.1f} N, per damper {DAMPER_K / 1000:.0f} N/mm, sideways as in height"}
    return [door, vent]
