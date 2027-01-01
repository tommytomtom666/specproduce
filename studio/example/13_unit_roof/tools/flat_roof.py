"""Flat roof of bent sheets on rails, slope falls to the rear (+y), for casings with a flat top.

Coordinates: x along the casing from 0 to length, y across from 0 (front) to width (rear), z upwards.
The roof has its own plane: origin at the rear low edge of the top surface, local y runs up the slope to the front, local z points down into the roof.
"""
import math

from sheet_metal import BentPart
from build123d import Plane, Polyline, Pos, extrude, make_face

SHEET, DRIP = 2.0, 40.0          # thickness of roof sheet and rails, height of the drip edge
RAIL, INSET, SEAL = 30.0, 10.0, 3.0   # flange width of the rails, distance to the casing edge, smallest thickness of the seal
MAX_SHEET = 2900.0               # longest roof sheet that still fits on a 3000 mm blank with its drip edges
HOLE, PITCH = 6.5, 300.0         # screw holes and their largest distance
STRIP = 120.0                    # width of the cover strip over a joint
CLEAR, SHORTEST = 60.0, 200.0    # distance of a middle rail to an opening, shortest piece of it


def underside(y, width, top, gap, slope):
    """Height of the roof underside in mm at depth y. top = upper edge of the casing, gap = height of the rear rail, slope in degrees."""
    return top + gap + SEAL + (width - INSET - y) * math.tan(math.radians(slope))


def rail_positions(width, number):
    """Front edges y in mm of the rails from front to rear, evenly spread."""
    first, last = INSET, width - INSET - RAIL
    return [first + i * (last - first) / (number - 1) for i in range(number)]


def rail_height(y, width, gap, slope):
    """Height in mm of the rail whose front edge lies at y, so that at its low side the seal is SEAL thick."""
    return underside(y + RAIL, width, 0, gap, slope) - SEAL


def rails(length, width, number, opening=None):
    """[(y, x1, x2)] of all rails in mm, 10 mm short of the casing: the front one first, the rear one last. A middle rail stops 60 mm before an opening (x1, y1, x2, y2) and goes
    on behind it. Pieces shorter than 200 mm are left out."""
    y = rail_positions(width, number)
    out = [(y[0], 10, length - 10)]
    for m in y[1:-1]:
        if opening:
            out += [(m, a, b) for a, b in ((10, opening[0] - CLEAR), (opening[2] + CLEAR, length - 10)) if b - a >= SHORTEST]
        else:
            out.append((m, 10, length - 10))
    return [*out, (y[-1], 10, length - 10)]


def screw_positions(x1, x2, length, overhang, opening=None):
    """x in mm of the screws on a rail from x1 to x2, at most PITCH apart, 40 mm from both ends, clear of the cover strips over the joints."""
    n = max(2, math.ceil((x2 - x1 - 80) / PITCH) + 1)
    out = [x1 + 40 + i * (x2 - x1 - 80) / (n - 1) for i in range(n)]
    for joint in joints(length, overhang, opening):
        out = [joint + math.copysign(STRIP / 2 + 15, x - joint) if abs(x - joint) < STRIP / 2 + 15 else x for x in out]
    return out


def rail(place, width, gap, slope, length, overhang, opening=None):
    """C-rail as a bent part, lying as in rail_plane. place = (y, x1, x2) from rails(), all in mm. The screw holes are in the upper flange."""
    y, x1, x2 = place
    holes = [("top", x2 - x, RAIL / 2 + SHEET, 4.2) for x in screw_positions(x1, x2, length, overhang, opening)]
    return BentPart(x2 - x1, rail_height(y, width, gap, slope), SHEET, {"bottom": RAIL, "top": RAIL}, flange_holes=holes)


def rail_plane(place, top):
    """Plane for the rail at place = (y, x1, x2) on a casing whose upper edge is at top, all in mm. The flanges point to the rear."""
    return Plane((place[2], place[0], top), x_dir=(-1, 0, 0), z_dir=(0, 1, 0))


def rail_seal(place, width, top, gap, slope):
    """Wedge-shaped seal between the level rail flange and the sloping roof. place = (y, x1, x2), all in mm."""
    y, x1, x2 = place
    low = top + rail_height(y, width, gap, slope)
    face = make_face(Polyline((y, low), (y + RAIL, low), (y + RAIL, underside(y + RAIL, width, top, gap, slope)), (y, underside(y, width, top, gap, slope)), close=True))
    return Pos(x1, 0, 0) * extrude(Plane.YZ * face, amount=x2 - x1)


def roof_plane(x, width, top, gap, slope, overhang):
    """Plane of a roof sheet that starts at x, all in mm, slope in degrees. Local z points down."""
    a = math.radians(slope)
    y = width + overhang
    return Plane((x, y, underside(y, width, top, gap, slope) + SHEET / math.cos(a)), x_dir=(1, 0, 0), z_dir=(0, -math.sin(a), -math.cos(a)))


def on_roof(y, width, slope, overhang):
    """Local y in mm on the roof plane for a depth y of the casing."""
    return (width + overhang - y) / math.cos(math.radians(slope))


def sheet_count(length, overhang):
    """Number of roof sheets for a casing of this length in mm."""
    return math.ceil((length + 2 * overhang) / MAX_SHEET)


def joints(length, overhang, opening=None):
    """x in mm of the joints between the roof sheets. A joint that would hit the opening moves behind it, or in front of it if that sheet would become too long."""
    n = sheet_count(length, overhang)
    out = [-overhang + i * (length + 2 * overhang) / n for i in range(1, n)]
    if opening and out:
        near = STRIP / 2 + 60
        x = out[0]
        if opening[0] - near < x < opening[2] + near:
            x = next((c for c in (opening[2] + near, opening[0] - near) if max(c + overhang, length + overhang - c) <= MAX_SHEET), x)
        out = [x]
    return out


def roof_sheets(length, width, slope, overhang, places, opening=None, cutout=None):
    """[(x, bent part)] of all roof sheets with drip edges outside. places = rails(), opening = clear opening and cutout = the larger cut-out around it, both (x1, y1, x2, y2) in
    casing coordinates in mm, or None."""
    edges = [-overhang, *joints(length, overhang, opening), length + overhang]
    h = on_roof(-overhang, width, slope, overhang)
    out = []
    for i, (x0, x3) in enumerate(zip(edges, edges[1:])):
        sides = {"bottom": DRIP, "top": DRIP} | ({"left": DRIP} if i == 0 else {}) | ({"right": DRIP} if i == len(edges) - 2 else {})
        holes = [(x - x0, on_roof(y + RAIL / 2 + SHEET, width, slope, overhang), HOLE) for y, x1, x2 in places
                 for x in screw_positions(x1, x2, length, overhang, opening) if x0 < x < x3]
        cut = []
        if cutout and cutout[0] > x0 and cutout[2] < x3:
            x1, y1, x2, y2 = cutout
            low, high = on_roof(y2, width, slope, overhang), on_roof(y1, width, slope, overhang)
            cut = [(x1 - x0, low, x2 - x1, high - low)]
        out.append((x0, BentPart(x3 - x0, h, SHEET, sides, holes=holes, cutouts=cut)))
    return out


def cover_strips(length, width, slope, overhang, opening=None):
    """[(x, bent part)] of the flat strips over the joints between the roof sheets, bedded in sealing tape."""
    return [(x - STRIP / 2, BentPart(STRIP, on_roof(-overhang, width, slope, overhang), SHEET)) for x in joints(length, overhang, opening)]
