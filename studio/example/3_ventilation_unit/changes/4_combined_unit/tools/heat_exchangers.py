"""Heat exchangers for a ventilation unit: water coils of different depth, electric heater, droplet separator, rotary heat exchanger, pipes between two coils.

x = air direction, y = depth from the operating side, z = height, dimensions in mm. All of them are placeholders in common sizes.
"""
import math

from build123d import Align, Box, Cylinder, Pos, Rot, Sphere

CORNER = (Align.MIN, Align.MIN, Align.MIN)
WHEEL_T, CASE_T = 200.0, 270.0            # depth of the storage wheel and of its casing
WHEEL_MARGIN = 20.0                       # casing beside the wheel
FREE_SHARE = 0.92                         # free share of the wheel face, the rest is hub, bar and seal
KIT_Y = 17.0                              # axis of the connecting pipes in front of the ends of the stubs


def cuboid(x1, y1, z1, x2, y2, z2):
    """Box between two corners in mm."""
    return Pos(x1, y1, z1) * Box(x2 - x1, y2 - y1, z2 - z1, align=CORNER)


def electric_heater(width, height, depth):
    """Electric heater in mm with two rows of heating rods, a terminal box at the operating side (y < 0) and its cable conduit. Lower front corner of the frame at the origin."""
    frame = cuboid(0, 0, 0, depth, width, height) - cuboid(-1, 20, 20, depth + 1, width - 20, height - 20)
    n = int((height - 60) // 45)
    for row, x in enumerate((depth * 0.3, depth * 0.7)):
        for i in range(n):
            frame += Pos(x, width / 2, 42 + row * 20 + i * 45) * Rot(90, 0, 0) * Cylinder(4.25, width - 30)
    return frame + cuboid(10, -50, height / 2 - 90, depth - 10, 0, height / 2 + 90)


def droplet_separator(width, height, depth):
    """Frame with upright zigzag slats in mm, lower front corner at the origin. Catches the droplets that the air carries off a cooling coil."""
    out = cuboid(0, 0, 0, depth, width, height) - cuboid(-1, 12, 12, depth + 1, width - 12, height - 12)
    n = int((width - 40) // 30)
    pitch, half = (width - 24) / n, depth / 2
    for i in range(1, n):
        y = 12 + i * pitch
        for x, turn in ((half / 2 + 1, 30), (1.5 * half - 1, -30)):
            out += Pos(x, y, height / 2) * Rot(0, 0, turn) * Box(half * 1.05, 1.2, height - 20)
    return out


def rotor_case(cross_section):
    """Side of the square rotor casing in mm that still fits through the opening in floor and ceiling of a unit with this cross-section in mm."""
    return math.floor((cross_section - 214) / 10) * 10


def wheel_diameter(case):
    """Diameter of the storage wheel in mm for a casing of this side in mm."""
    return case - 2 * WHEEL_MARGIN


def rotor_velocity(air_volume, cross_section):
    """Air velocity in m/s on the half of the wheel that one air stream gets. air_volume in m³/h, cross_section in mm."""
    d = wheel_diameter(rotor_case(cross_section)) / 1000
    return air_volume / 3600 / (math.pi / 8 * d * d * FREE_SHARE)


def rotor(case):
    """(casing, wheel) of a rotary heat exchanger whose axis runs along x through the origin. case = side of the casing in mm. The bar on both faces separates the two air streams."""
    r, t = wheel_diameter(case) / 2, CASE_T / 2
    lying = lambda radius, length: Rot(0, 90, 0) * Cylinder(radius, length)  # noqa: E731
    casing = Box(CASE_T, case, case) - lying(r + 3, CASE_T + 2)
    for s in (-1, 1):
        casing += Pos(s * (t - 12), 0, 0) * Box(20, 2 * r + 4, 50)
    casing -= lying(26, CASE_T + 2)
    wheel = lying(r, WHEEL_T) - lying(22, WHEEL_T + 2) + lying(22, CASE_T - 10)
    for s in (-1, 1):      # spokes stand out a little, so the wheel can be told from a plate
        for i in range(8):
            wheel += Pos(s * (WHEEL_T / 2 + 3), 0, 0) * Rot(i * 45, 0, 0) * Pos(0, 0, r / 2 + 10) * Box(6, 12, r - 30)
        wheel += Pos(s * (WHEEL_T / 2 + 3), 0, 0) * (lying(r, 6) - lying(r - 14, 8))
    return casing, wheel


def pipe(points, d):
    """Pipe with diameter d in mm along points (x, y, z), corners as balls."""
    out = None
    for (x1, y1, z1), (x2, y2, z2) in zip(points, points[1:]):
        size = [max(abs(b - a), 0) for a, b in ((x1, x2), (y1, y2), (z1, z2))]
        length, axis = max(size), size.index(max(size))
        if length < 1e-6:
            continue
        piece = Pos((x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2) * (Rot(0, 90, 0) if axis == 0 else Rot(90, 0, 0) if axis == 1 else Rot(0, 0, 0)) * Cylinder(d / 2, length)
        out = piece if out is None else out + piece
    for x, y, z in points[1:-1]:
        out += Pos(x, y, z) * Sphere(d / 2)
    return out


def circuit(upper, lower, y, d):
    """Two pipes between the coils of the upper and the lower unit, with the pump in the first one. upper and lower are ((x, z) of the top stub, (x, z) of the
    bottom stub), y = where the stubs end, all in mm, d = pipe diameter in mm. The jogs lie at different heights, so the pipes never cross."""
    (t1, b1), (t2, b2) = upper, lower
    a, mid = y - KIT_Y, (b1[1] + t2[1]) / 2
    first = pipe([(t1[0], y, t1[1]), (t1[0], a, t1[1]), (t1[0], a, b2[1]), (b2[0], a, b2[1]), (b2[0], y, b2[1])], d)
    second = pipe([(b1[0], y, b1[1]), (b1[0], a, b1[1]), (b1[0], a, mid), (t2[0], a, mid), (t2[0], a, t2[1]), (t2[0], y, t2[1])], d)
    pump = Pos(t1[0], a, mid) * Cylinder(38, 150) + Pos(t1[0], a - 55, mid) * Rot(90, 0, 0) * Cylinder(42, 70)
    return [first + pump, second]
