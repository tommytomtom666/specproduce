"""Base frame for a machine: two side rails, end and intermediate cross members, levelling feet.

Origin: lower front corner of the rails at the front end. X = length, Y = depth (y = 0 is the front), Z = height.
The rails lie with their webs outside, flush with the machine. Two intermediate cross members stand exactly under the supports of the machine.
The machine rests on a sealing tape, so its lower edge lies at z = height + tape. Lugs on both long sides keep it from sliding.
All numbers are general guide values, no dimensions of a manufacturer.
"""
from sheet_metal import BentPart
from build123d import Align, Box, Cylinder, Plane, Pos
from parts import load

CORNER = (Align.MIN, Align.MIN, Align.MIN)
TAPE, TAPE_B = 5, 30              # thickness and width of the sealing tape
FLANGE, CROSS_FLANGE = 50, 40     # flanges of rails and cross members
CROSS_T = 3                       # sheet thickness of the cross members
LIFT_D = 42                       # hole for the lifting tube
LUG = (60, 3, 30)                 # lug: length, thickness, height above the top of the rail
LUG_X = 40                        # distance of the lugs from the ends
FOOT_H, FOOT_INSET = 60, 60       # levelling foot, distance of the outer feet from the ends


def cuboid(x1, y1, z1, x2, y2, z2):
    return Pos(x1, y1, z1) * Box(x2 - x1, y2 - y1, z2 - z1, align=CORNER)


def lift_x(p):
    """Lifting tubes at a fifth of the length, there the rail bends least."""
    return 0.2 * p["length"], 0.8 * p["length"]


def bent(p):
    h, t = p["height"], p["rail_thickness"]
    rail = BentPart(p["length"], h, t, {"bottom": FLANGE, "top": FLANGE}, holes=[(x, h / 2, LIFT_D) for x in lift_x(p)])
    cross = BentPart(p["width"] - 4 * t,   # starts behind the bend of the rail
                      h - 2 * t, CROSS_T, {"bottom": CROSS_FLANGE, "top": CROSS_FLANGE})
    return {"K01": rail, "K02": cross, "K03": cross}


def sheet_parts(p):
    return bent(p)


def feet_x(p):
    n, a, b = int(p["feet_per_side"]), FOOT_INSET, p["length"] - FOOT_INSET
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def build(p):
    L, B, h, t = p["length"], p["width"], p["height"], p["rail_thickness"]
    f = {k: v.part() for k, v in bent(p).items()}
    out = {f"K{i:02d}": [] for i in range(1, 7)}
    # Local x, y lie in the web, z points to the inside where the flanges go
    front, rear = Plane((L, 0, 0), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)), Plane((0, B, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    out["K01"] = [front.location * f["K01"], rear.location * f["K01"]]

    def across(x, towards_rear_end):
        if towards_rear_end:   # flanges point to +x
            return Plane((x, 2 * t, t), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location
        return Plane((x, B - 2 * t, t), x_dir=(0, -1, 0), z_dir=(-1, 0, 0)).location
    out["K02"] = [across(0, True) * f["K02"], across(L, False) * f["K02"]]
    out["K03"] = [across(x - CROSS_FLANGE / 2, True) * f["K03"] for x in (p["support_1"], p["support_2"])]

    # Tape on the rails all along, in between on the cross members
    z = h
    out["K04"] = [cuboid(0, 0, z, L, TAPE_B, z + TAPE), cuboid(0, B - TAPE_B, z, L, B, z + TAPE)]
    out["K04"] += [cuboid(0, TAPE_B, z, TAPE_B, B - TAPE_B, z + TAPE), cuboid(L - TAPE_B, TAPE_B, z, L, B - TAPE_B, z + TAPE)]
    length, _, high = LUG
    for x in (LUG_X, L - LUG_X - length):
        out["K05"] += [cuboid(x, -LUG[1], h - 40, x + length, 0, h + high), cuboid(x, B, h - 40, x + length, B + LUG[1], h + high)]
    if p["feet"]:
        out["K06"] = [Pos(x, y, 0) * load("K06") for y in (FLANGE / 2, B - FLANGE / 2) for x in feet_x(p)]
    return out


def metrics(p, parts):
    bb = lambda k, i=0: parts[k][i].bounding_box()  # noqa: E731
    middle = lambda b: (b.min.X + b.max.X) / 2  # noqa: E731
    top = max(f.bounding_box().max.Z for f in parts["K04"])
    feet = sorted({round(middle(f.bounding_box()), 3) for f in parts.get("K06", [])})
    # Largest free span of a rail: between the feet, without feet it lies on the floor
    span = max((b - a for a, b in zip(feet, feet[1:])), default=0)
    line = p["load"] * 9.81 / 2 / p["length"]                       # N/mm on one rail
    return {"frame_length": bb("K01").size.X, "frame_width": bb("K01", 1).max.Y - bb("K01").min.Y, "bearing_level": top,
            "cross_member_1": middle(bb("K03")), "cross_member_2": middle(bb("K03", 1)),
            "feet_count": len(parts.get("K06", [])), "foot_span_mm": span,
            "calc_foot_load_n": p["load"] * 9.81 * 1.5 / len(parts["K06"]) if parts.get("K06") else 0.0,
            "calc_rail_deflection_mm": 5 * line * span ** 4 / (384 * 210000 * inertia(p)) if span else 0.0}


def inertia(p):
    """Second moment of area of a rail about the horizontal axis, sharp-edged C section."""
    h, t = p["height"], p["rail_thickness"]
    return t * h ** 3 / 12 + 2 * ((FLANGE - t) * t ** 3 / 12 + (FLANGE - t) * t * ((h - t) / 2) ** 2)


def fem(p, parts):
    """Lifting with two tubes: rail with the machine on its top flange, twice its weight."""
    L, h, t = p["length"], p["height"], p["rail_thickness"]
    steel = {"e": 210000, "nu": 0.3, "yield_strength": 235}
    r = LIFT_D / 2
    return [{"name": "rail", "title": "Side rail during crane lifting at 2 g", "mesh": 20, "solid": [{"form": parts["K01"][0]} | steel],
             "fixed": [{"box": [x - r - 0.1, -1, h / 2 + 1, x + r + 0.1, t + 1, h / 2 + r + 0.1]} for x in lift_x(p)],
             "last": [{"box": [5, t, h, L - 5, FLANGE, h], "force": [0, 0, -p["load"] * 9.81]}],
             "assumption": f"{p['load']:.0f} kg spread evenly over both rails, two tubes through the holes"}]

