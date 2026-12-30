"""Snowboard strap binding: disc, foot holder with heel hoop, highback, ankle and toe strap.

Origin: centre of the disc on the surface of the board. X = foot axis, toe towards +X. Y = across the foot, Z = up. The board is not part of it.
The foot holder is turned on the disc by the stance angle. The model stays aligned with the foot, so the disc with its screw pattern turns instead.
With cutouts = 1 the foot holder is lighter: a row of pockets in each side wall and two windows in the sole plate under the footbed.
"""
import math

from build123d import Axis, Box, Circle, Cylinder, Ellipse, GeomType, Plane, Polyline, Pos, Rectangle, RectangleRounded, Rot, extrude, fillet, make_face
from tools import lightening

# ---- Mounting
PLATE, SEAT = 8.0, 4.0                    # Thickness of the sole plate, height of the step on which the disc clamps
DISC, DISC_LOW, PLAY = 90.0, 76.0, 1.0    # Disc at the top and bottom, radial clearance in the plate
PATTERN = 40.0                            # 4 x 4 screw pattern of the board
GAP = 0.5                                 # Disc does not touch the board, so it clamps the plate
# ---- Foot holder
HOOP_T, HOOP_H, HOOP_LEG = 5.0, 22.0, 55.0
HOOP_TOP = 8.0                            # Upper edge of the hoop below the upper edge of the wall
TOE_WALL = 34.0                           # Height of the side wall at the toe
SCREW, HOLE, HEAD, HEAD_H = 6.0, 6.5, 12.0, 3.0
# ---- Highback and straps
SHELL, SHELL_LOW, SHELL_UP = 4.0, 75.0, 55.0    # Thickness, half opening angle below and above
STRAP_T, ANKLE_W, TOE_W = 4.0, 44.0, 34.0
ANKLE_TILT = 25.0
# ---- Cut-outs of the foot holder
RIM, FLOOR, CORNER = 9.0, 9.0, 4.0        # Material above the pockets, below them over the sole plate, corner radius
FOAM = 6.0


def box(x1, x2, y1, y2, z1, z2):
    return Pos((x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2) * Box(x2 - x1, y2 - y1, z2 - z1)


def places(p):
    """Positions that several parts share: heel x, outer face of the wall y, ankle strap x, toe strap x."""
    heel = -p["base_length"] / 2
    return heel, p["inner_width"] / 2 + p["wall_t"], heel + 102, p["base_length"] / 2 - 34


def bolt(x, z, y_in, y_out, side):
    """Screw across the foot, flush inside, head outside. side = +1 left, -1 right."""
    k = Pos(x, side * (y_in + y_out) / 2, z) * Rot(90, 0, 0) * Cylinder(SCREW / 2, y_out - y_in)
    return k + Pos(x, side * (y_out + HEAD_H / 2), z) * Rot(90, 0, 0) * Cylinder(HEAD / 2, HEAD_H)


def bore(x, z):
    """Tool body for a screw hole through both walls."""
    return Pos(x, 0, z) * Rot(90, 0, 0) * Cylinder(HOLE / 2, 400)


# ---------------------------------------------------------------- B1 Mounting
def pattern(p):
    """Screw positions, turned against the foot by the stance angle."""
    a = math.radians(-p["stance_angle"])
    h = PATTERN / 2
    return [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x in (-h, h) for y in (-h, h)]


def disc(p):
    k = Pos(0, 0, (SEAT + PLATE) / 2) * Cylinder(DISC / 2, PLATE - SEAT) + Pos(0, 0, (GAP + SEAT) / 2) * Cylinder(DISC_LOW / 2, SEAT - GAP)
    for x, y in pattern(p):
        k -= Pos(x, y, 0) * Cylinder(HOLE / 2, 40)
        k -= Pos(x, y, PLATE) * Cylinder(HEAD / 2 + 0.5, 2 * (HEAD_H + 0.5))
    return k


def disc_screws(p):
    z = PLATE - 0.5 - HEAD_H
    return [Pos(x, y, z - 6) * Cylinder(SCREW / 2, 12) + Pos(x, y, z + HEAD_H / 2) * Cylinder(HEAD / 2, HEAD_H) for x, y in pattern(p)]


# ---------------------------------------------------------------- B2 Foot holder
def wall_outline(p):
    """Side view of the wall as (x, z), high at the heel, low at the toe."""
    heel, _, ankle, toe = places(p)
    end, h = p["base_length"] / 2, p["wall_height"]
    return [(heel, 0), (end, 0), (end, TOE_WALL - 8), (end - 8, TOE_WALL), (toe - 22, TOE_WALL), (ankle + 24, h), (heel, h)]


def holes(p):
    """(x, z) of all screws through the walls: two at the hoop, one per strap."""
    heel, _, ankle, toe = places(p)
    h = p["wall_height"]
    return {"hoop": [(heel + 15, h - HOOP_TOP - HOOP_H / 2), (heel + 42, h - HOOP_TOP - HOOP_H / 2)], "ankle": [(ankle, h - 22)], "toe": [(toe, 20)]}


def foot_holder(p):
    heel, y, _, _ = places(p)
    k = box(heel, -heel, -y, y, 0, PLATE)
    k = fillet(k.edges().filter_by(Axis.Z).sort_by(Axis.X)[-2:], 12)
    k -= Pos(0, 0, PLATE) * Cylinder(DISC / 2 + PLAY, 2 * (PLATE - SEAT)) + Cylinder(DISC_LOW / 2 + PLAY, 3 * PLATE)
    wall = extrude(Plane.XZ * make_face(Polyline(*wall_outline(p), close=True)), amount=p["wall_t"])
    # the plate is rounded at the toe, the walls end before that
    wall &= box(heel, -heel - 12, -100, 100, 0, 400)
    for s in (y, -y + p["wall_t"]):
        k += Pos(0, s, 0) * wall
    for listing in holes(p).values():
        for x, z in listing:
            k -= bore(x, z)
    if p["cutouts"]:
        pockets, windows = cutout_faces(p)
        for f in pockets:
            k -= extrude(Plane.XZ * f, amount=200, both=True)
        for f in windows:
            k -= extrude(f, amount=PLATE)
    return k


def hoop(p):
    """Heel hoop: flat bar outside on the walls, half circle around the heel."""
    heel, y, _, _ = places(p)
    ring = Circle(y + HOOP_T) - Circle(y)
    ring &= Pos(-200, 0) * Rectangle(400, 600)
    for s in (1, -1):
        ring += Pos(HOOP_LEG / 2, s * (y + HOOP_T / 2)) * Rectangle(HOOP_LEG, HOOP_T)
    z = p["wall_height"] - HOOP_TOP - HOOP_H
    k = Pos(heel, 0, z) * extrude(ring, amount=HOOP_H)
    for x, zz in holes(p)["hoop"]:
        k -= bore(x, zz)
    for e in shell_screw_places(p):
        k -= e * Cylinder(HOLE / 2, 60)
    return k


def footbed(p):
    heel, _, _, _ = places(p)
    return Pos(0, 0, PLATE) * extrude(RectangleRounded(-2 * heel - 6, p["inner_width"] - 2, 14), amount=FOAM)


# ---------------------------------------------------------------- B3 Highback
def shell_screw_places(p):
    """Axes of the two screws between highback and hoop, radial at 62 degrees from the heel."""
    heel, y, _, _ = places(p)
    z = p["wall_height"] - HOOP_TOP - HOOP_H / 2
    return [Pos(heel, 0, z) * Rot(0, 0, 180 + s * 62) * Pos(y, 0, 0) * Rot(0, 90, 0) for s in (1, -1)]


def sector(r1, r2, half):
    """Part of a ring around -X, half opening angle in degrees."""
    a = math.radians(half)
    far = 3 * r2
    wedge = make_face(Polyline((0, 0), (-far * math.cos(a), far * math.sin(a)), (-far, far * math.sin(a)), (-far, -far * math.sin(a)), (-far * math.cos(a), -far * math.sin(a)), close=True))
    return (Circle(r2) - Circle(r1)) & wedge


def highback(p):
    """Shell inside the hoop, above it leaning forward by the forward lean."""
    heel, y, _, _ = places(p)
    r = y - 0.5
    z1, z2 = p["wall_height"] - HOOP_TOP - HOOP_H, p["wall_height"] + 2
    k = Pos(heel, 0, z1) * extrude(sector(r - SHELL, r, SHELL_LOW), amount=z2 - z1)
    a, h = math.radians(p["forward_lean"]), p["highback_height"]
    upper = extrude(sector(r - SHELL, r, SHELL_UP), amount=h / math.cos(a), dir=(math.sin(a), 0, math.cos(a)))
    # rounded at the top, seen from behind
    b = r * math.sin(math.radians(SHELL_UP)) + 2
    form = Pos(0, h / 2 - 30) * Rectangle(2 * b, h - 60 + 2) + Pos(0, h - 60) * Ellipse(b, 60)
    upper &= extrude(Plane.YZ * form, amount=300, both=True)
    k += Pos(heel, 0, z2) * upper
    for e in shell_screw_places(p):
        k -= e * Cylinder(HOLE / 2, 60)
    return k


def shell_screws(p):
    out = []
    for e in shell_screw_places(p):
        out.append(e * (Pos(0, 0, (HOOP_T - SHELL) / 2) * Cylinder(SCREW / 2, HOOP_T + SHELL + 1) + Pos(0, 0, HOOP_T + 0.1 + HEAD_H / 2) * Cylinder(HEAD / 2, HEAD_H)))
    return out


# ---------------------------------------------------------------- B4 Straps
def strap(y, straight, arch, width):
    """Strap over the foot, lies outside on both walls. Local: centre of the lower edge at the origin."""
    def outline(d):
        return Pos(0, straight / 2) * Rectangle(2 * (y + d), straight) + (Pos(0, straight) * Ellipse(y + d, arch + d) & Pos(0, straight + 200) * Rectangle(800, 400))
    band = outline(STRAP_T) - outline(0)
    return extrude(Plane.YZ * band, amount=width / 2, both=True)


def buckle(y, z1, z2, width):
    """Ratchet as an envelope, outside on the right."""
    k = box(-width / 2, width / 2, -y - STRAP_T - 9, -y - STRAP_T, z1, z2)
    return fillet(k.edges().filter_by(Axis.X), 3)


def strap_places(p):
    """Location of the lower edge: ankle strap tilted backwards about its screw, toe strap upright."""
    _, _, ankle, toe = places(p)
    (xa, za), (xt, zt) = holes(p)["ankle"][0], holes(p)["toe"][0]
    return Pos(xa, 0, za) * Rot(0, -ANKLE_TILT, 0) * Pos(0, 0, -11), Pos(xt, 0, zt - 11)


def straps(p):
    _, y, _, _ = places(p)
    ea, et = strap_places(p)
    a, t = ea * strap(y, 62, 40, ANKLE_W), et * strap(y, 42, 26, TOE_W)
    for k in ("ankle", "toe"):
        for x, z in holes(p)[k]:
            a, t = (a - bore(x, z), t) if k == "ankle" else (a, t - bore(x, z))
    return a, t, [ea * buckle(y, 30, 58, 34), et * buckle(y, 23, 41, 26)]


# ---------------------------------------------------------------- Final assembly
def build(p):
    _, y, _, _ = places(p)
    a, t, buckles = straps(p)
    h = holes(p)
    inside = p["inner_width"] / 2
    return {"K01": [disc(p)], "K02": disc_screws(p), "K03": [foot_holder(p)], "K04": [hoop(p)],
            "K05": [bolt(x, z, inside, y + HOOP_T, s) for x, z in h["hoop"] for s in (1, -1)], "K06": [footbed(p)],
            "K07": [highback(p)], "K08": shell_screws(p), "K09": [a], "K10": [t],
            "K11": [bolt(x, z, inside, y + STRAP_T, s) for k in ("ankle", "toe") for x, z in h[k] for s in (1, -1)], "K12": buckles}


def metrics(p, parts):
    holder, back, bed = parts["K03"][0], parts["K07"][0].bounding_box(), parts["K06"][0].bounding_box()
    b = holder.bounding_box()
    # clear width between the walls, measured at the height of the footbed
    # over the whole length, because a cut-out may divide a wall at any single place
    cut = [s.bounding_box() for s in (holder & box(-400, 400, -200, 200, PLATE + 1, TOE_WALL - 2)).solids()]
    right, left = [s for s in cut if s.center().Y < 0], [s for s in cut if s.center().Y > 0]
    ring = parts["K04"][0].bounding_box()
    top = max(parts["K07"][0].vertices(), key=lambda v: v.Z)
    screws = [s.bounding_box().center() for s in parts["K02"]]
    seat = [e for e in holder.edges().filter_by(GeomType.CIRCLE) if abs(e.arc_center.X) + abs(e.arc_center.Y) < 0.01 and abs(e.arc_center.Z - PLATE) < 0.01]
    strap_top = parts["K09"][0] & box(-300, 300, -0.5, 0.5, bed.max.Z, 400)
    angle = math.degrees(math.atan2(screws[2].Y - screws[0].Y, screws[2].X - screws[0].X))
    return {"clear_width": min(s.min.Y for s in left) - max(s.max.Y for s in right), "holder_length": b.size.X, "holder_width": max(s.max.Y for s in left) - min(s.min.Y for s in right), "wall_top": b.max.Z,
            "heel_space_mm": ring.max.X - HOOP_LEG - ring.min.X - HOOP_T, "highback_top_mm": back.max.Z, "stance_deg": -angle, "pattern_mm": (screws[1] - screws[0]).length,
            "disc_gap_mm": parts["K01"][0].bounding_box().min.Z, "seat_diameter": 2 * seat[0].radius, "instep_room_mm": strap_top.bounding_box().min.Z - bed.max.Z,
            "holder_mass_kg": holder.volume * 1e-9 * 1360, "foot_room_mm": bed.size.Y, "solids_holder": len(holder.solids()), "highback_peak_x_mm": top.X} | cutout_metrics(p, holder)


def fem(p, parts):
    """Foot holder clamped by the disc, pulled at the screws of the ankle strap and at the hoop."""
    pa = {"e": 6000, "nu": 0.35, "yield_strength": 90}
    heel, y, _, _ = places(p)
    (xa, za), f = holes(p)["ankle"][0], p["strap_force"]
    yi = p["inner_width"] / 2
    r = DISC / 2 + PLAY
    pull = [{"box": [xa - 3.3, s * yi if s > 0 else -y, za + 1, xa + 3.3, y if s > 0 else -yi, za + 3.3], "force": [0, 0, f]} for s in (1, -1)]
    lean = [{"box": [x - 3.3, s * yi if s > 0 else -y, z - 3.3, x - 1, y if s > 0 else -yi, z + 3.3], "force": [-f / 4, 0, 0]} for x, z in holes(p)["hoop"] for s in (1, -1)]
    return [{"name": "holder", "title": "Foot holder under strap pull", "mesh": 9, "fine": [[xa - 20, -y, za - 20, xa + 20, y, za + 20, 4]],
             "solid": [{"form": parts["K03"][0]} | pa], "fixed": [{"box": [-r, -r, SEAT, r, r, SEAT]}], "last": pull + lean,
             "assumption": f"Clamped on the seat of the disc, ankle strap {f:.0f} N upwards on each side, highback {f:.0f} N backwards through the hoop screws. PA6 GF30 conditioned, short-term, without notch effect of the fibres"}]


def cutout_faces(p):
    """([pockets in the wall as (x, z)], [windows in the sole plate as (x, y)])."""
    heel, _, ankle, toe = places(p)
    h, web = p["wall_height"], p["cutout_web"]
    hoop_low = h - HOOP_TOP - HOOP_H
    # upper limit: below the hoop and the ankle strap at the heel, then parallel to the sloping edge down to the toe strap
    end = toe - TOE_W / 2 - 4
    low, strap = PLATE + FLOOR, h - 22 - HOLE / 2 - 15
    slope = (h - TOE_WALL) / (toe - 22 - ankle - 24)
    sloping = lambda x: h - slope * (x - ankle - 24) - RIM * math.sqrt(1 + slope ** 2)  # noqa: E731
    knee = ankle + 24 + (sloping(ankle + 24) - strap) / slope
    line = [(heel, hoop_low - 2), (ankle - 24, hoop_low - 2), (ankle - 18, strap), (knee, strap), (end + 1, max(low + 1, sloping(end + 1)))]
    pockets = lightening.pocket_row(heel + 9, end, low, line, int(p["cutout_count"]), web, CORNER)
    inside, length = DISC / 2 + PLAY + web, -heel - 12
    windows = [lightening.window(s * (inside + length) / 2, 0, length - inside, p["inner_width"] - 2 * web - 8, 8) for s in (-1, 1)]
    return pockets, windows


def cutout_metrics(p, holder):
    """Saving against the same foot holder without cut-outs, webs measured on the finished part."""
    if not p["cutouts"]:
        return {"cutout_count_side": 0}
    y = p["inner_width"] / 2 + p["wall_t"]
    outside = max((f for f in holder.faces() if abs(f.normal_at().Y + 1) < 1e-6 and abs(f.center().Y + y) < 0.01), key=lambda f: f.area)
    wires = [w for w in outside.inner_wires() if w.bounding_box().size.X > HEAD]
    full = foot_holder(p | {"cutouts": 0}).volume
    webs = [a.distance_to(b) for i, a in enumerate(wires) for b in wires[i + 1:]]
    margin = min(w.distance_to(outside.outer_wire()) for w in wires)
    return {"cutout_count_side": len(wires), "cutout_web_mm": min(webs), "cutout_margin_mm": margin, "cutout_saving_percent": 100 * (1 - holder.volume / full)}
