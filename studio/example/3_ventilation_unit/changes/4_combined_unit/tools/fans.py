"""Plug fans with electronically commutated (EC) motor, one large or four small ones, and the wall they hang on.

All fans have their axis along x, the air flows towards +x. Dimensions in mm, common sizes, no models of a manufacturer.
An EC fan is delivered as one piece: inlet cone, impeller, motor in the hub and a cross of four arms that is bolted to the fan wall with four rods.
"""
import math

from sheet_metal import BentPart
from build123d import Box, Cylinder, Pos, RegularPolygon, Rot, extrude

WALL_T = 2.0                     # sheet thickness of the fan wall
NECK = 60.0                      # distance between fan wall and impeller
ROD_D, ARM_B, ARM_T = 10.0, 30.0, 5.0
STIFF_B, STIFF_H, STIFF_T = 60.0, 30.0, 3.0      # upright channel behind the wall, carries the rods of the large fan
SIZES = {355: {"width": 130.0, "eye": 236.0, "hole": 250.0, "motor_d": 140.0, "motor_l": 175.0, "rod": 200.0},
         250: {"width": 90.0, "eye": 166.0, "hole": 180.0, "motor_d": 102.0, "motor_l": 125.0, "rod": 138.0}}   # rod = half the distance between two rods


def impeller(size):
    """Backward curved impeller as a flat-bladed model. size = outer diameter in mm, a key of SIZES. Front edge at x = 0."""
    d = SIZES[size]
    r, b = size / 2, d["width"]
    wheel = Pos(0, 0, 2) * (Cylinder(r, 4) - Cylinder(d["eye"] / 2, 10)) + Pos(0, 0, b - 2) * Cylinder(r, 4)
    for i in range(7):
        wheel += Rot(0, 0, i * 360 / 7) * Pos(r * 0.786, 0, b / 2) * Rot(0, 0, 52) * Box(r * 0.52, 3, b - 6)
    return Rot(0, 90, 0) * (wheel & Pos(0, 0, b / 2) * Cylinder(r, 2 * b))


def ec_fan(size, start=0.0):
    """(inlet cone, fan) of an EC fan. size in mm, a key of SIZES. x = 0 is the face of the fan wall, start = where the rods begin in mm, the axis runs through y = z = 0."""
    d = SIZES[size]
    back = NECK + d["width"] - 30 + d["motor_l"]                                           # the motor sits partly inside the impeller
    along = lambda r, x1, x2: Pos((x1 + x2) / 2, 0, 0) * Rot(0, 90, 0) * Cylinder(r, x2 - x1)  # noqa: E731
    cone = along(d["hole"] / 2 - 2, 0, NECK - 4) - along(d["hole"] / 2 - 5, -1, NECK)
    cone += along(d["hole"] / 2 + 12, 0, 2) - along(d["hole"] / 2 - 5, -1, 3)
    fan = Pos(NECK, 0, 0) * impeller(size) + along(d["motor_d"] / 2, NECK + d["width"] - 30, back)
    reach = d["rod"] * math.sqrt(2)
    for a in (45, 135):
        fan += Pos(back + ARM_T / 2, 0, 0) * Rot(a, 0, 0) * Box(ARM_T, 2 * reach + ARM_B, ARM_B)
    for y in (-1, 1):
        for z in (-1, 1):
            fan += Pos(0, y * d["rod"], z * d["rod"]) * along(ROD_D / 2, start, back)
    return cone, fan


def depth(size):
    """Length of an EC fan in mm from the fan wall to the arms. size in mm, a key of SIZES."""
    d = SIZES[size]
    return NECK + d["width"] - 30 + d["motor_l"] + ARM_T


def centres(width, height):
    """(y, z) in mm of the four small fans on a wall of this size, from its lower left corner."""
    return [(width * a, height * b) for b in (0.25, 0.75) for a in (0.25, 0.75)]


def wall_for_four(width, height):
    """Fan wall in mm with four round openings as a bent part, flanges on all sides."""
    return BentPart(width, height, WALL_T, {s: 25 for s in ("left", "right", "bottom", "top")}, holes=[(y, z, SIZES[250]["hole"]) for y, z in centres(width, height)])


def stiffener(height):
    """Upright channel behind the fan wall for the large fan, as a bent part. height of the wall in mm."""
    return BentPart(STIFF_B, height - 60, STIFF_T, {"left": STIFF_H, "right": STIFF_H})


def arrangement(size, width, height):
    """Simplified solid for the FEM: (wall, [(rods with arms and motor as one body, box around the motor)]). The wall has its face at x = -WALL_T..0, lower left corner at y = z = 0."""
    d = SIZES[size]
    places = [(width / 2, height / 2)] if size == 355 else centres(width, height)
    wall = Pos(-WALL_T / 2, width / 2, height / 2) * Box(WALL_T, width, height)
    bodies = []
    back = depth(size) - ARM_T
    for y, z in places:
        wall -= Pos(0, y, z) * Rot(0, 90, 0) * extrude(RegularPolygon(d["hole"] / 2, 16), amount=10, both=True)   # corners instead of a round edge, easier to mesh
        side, motor = 2 * d["rod"] + ARM_B, d["motor_d"] * 0.88      # a plate for the arms and a block for the motor are easier to mesh
        body = Pos(back - d["motor_l"] / 2, y, z) * Box(d["motor_l"], motor, motor) + Pos(back + ARM_T / 2, y, z) * Box(ARM_T, side, side)
        for q in (-1, 1):
            for r in (-1, 1):
                first = STIFF_T if size == 355 else 0
                body += Pos((back + first) / 2, y + q * d["rod"], z + r * d["rod"]) * Box(back - first, ROD_D, ROD_D)
        bodies.append(body)
        if size == 355:      # the channels are welded to the wall here, their ends stop 30 mm before the flanges
            for q in (-1, 1):
                x, c = STIFF_T / 2, y + q * d["rod"]
                wall += Pos(x, c, height / 2) * Box(STIFF_T, STIFF_B, height - 60)
                for s in (-1, 1):
                    wall += Pos(STIFF_H / 2, c + s * (STIFF_B - STIFF_T) / 2, height / 2) * Box(STIFF_H, STIFF_T, height - 60)
    return wall, bodies
