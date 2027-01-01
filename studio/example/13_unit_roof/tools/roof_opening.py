"""Rectangular opening through a roof for intake or exhaust air: sleeve over the collar of the machine, upstand on the sloping roof, rain hood with brackets.

An opening is (x1, y1, x2, y2) in mm: x along the casing, y across. All heights in mm.
"""
import math

from sheet_metal import BentPart
from build123d import Align, Box, Plane, Pos

CORNER = (Align.MIN, Align.MIN, Align.MIN)
SHEET, FLANGE = 1.5, 25.0      # thickness of collar and sleeve, flange of the collar
SLEEVE = 2.5                   # distance of the sleeve to the clear opening, 1 mm of play to the collar of the machine
PLAY, UPSTAND = 10.0, 100.0    # gap between sleeve and upstand, height of the sleeve above the highest point of the roof
UP_SHEET, UP_FLANGE = 2.0, 40.0
SKIRT = 30.0                   # the skirt of the hood ends this far below the rim, so that rain at 45 degrees stays outside


def _ring(x1, y1, x2, y2, z1, z2, a, b=0.0):
    """Frame around a rectangle, from b to a outside its edge."""
    outer = Pos(x1 - a, y1 - a, z1) * Box(x2 - x1 + 2 * a, y2 - y1 + 2 * a, z2 - z1, align=CORNER)
    return outer - Pos(x1 - b, y1 - b, z1 - 1) * Box(x2 - x1 + 2 * b, y2 - y1 + 2 * b, z2 - z1 + 2, align=CORNER)


def grown(opening, d):
    """The opening enlarged by d mm on every side."""
    x1, y1, x2, y2 = opening
    return x1 - d, y1 - d, x2 + d, y2 + d


def sleeve(opening, bottom, rim):
    """Sleeve that slips over the collar of the machine, from height bottom to the rim, both in mm. It hangs with a narrow flange on the upstand of the roof."""
    return _ring(*opening, bottom, rim, SLEEVE + SHEET, SLEEVE) + _ring(*opening, rim - 10, rim - 10 + SHEET, SHEET + PLAY + UP_SHEET, SLEEVE)


def roof_cutout(opening):
    """Cut-out in the roof sheet (x1, y1, x2, y2) in mm, leaves room for the collar."""
    return grown(opening, SHEET + PLAY - 2)


def rim_height(opening, roof_top):
    """Height of the collar rim in mm. roof_top(y) = height of the roof surface at depth y."""
    return max(roof_top(opening[1]), roof_top(opening[3])) + UPSTAND


def roof_upstand(opening, plane, rim):
    """Upstand welded to the roof around the opening, its flange follows the slope. plane = plane of the roof surface with z pointing down, rim in mm."""
    x1, y1, x2, y2 = grown(opening, SHEET + PLAY)
    above = plane.location * Pos(0, 0, -500) * Box(20000, 20000, 1000)
    flange = plane.location * Pos(0, 0, -UP_SHEET / 2) * Box(20000, 20000, UP_SHEET)
    walls = _ring(x1, y1, x2, y2, rim - 800, rim - 10, UP_SHEET) & above
    foot = _ring(x1, y1, x2, y2, rim - 800, rim + 800, UP_FLANGE) & flange
    return walls + foot


def inflow_gap(opening):
    """Clear height between rim and hood in mm, so that the air enters at most as fast as it passes the opening. Rounded up to 10 mm."""
    a, b = opening[2] - opening[0], opening[3] - opening[1]
    return math.ceil(a * b / (2 * (a + b)) / 10) * 10


def hood(opening):
    """Rain hood as a bent part with a skirt on four sides."""
    gap = inflow_gap(opening)
    x1, y1, x2, y2 = grown(opening, SHEET + PLAY + UP_SHEET + gap)
    return BentPart(x2 - x1 + 4, y2 - y1 + 4, 2.0, {s: gap + SKIRT for s in ("left", "right", "bottom", "top")})


def hood_plane(opening, rim):
    """Plane of the hood, its outside lies on top."""
    gap = inflow_gap(opening)
    x1, _, _, y2 = grown(opening, SHEET + PLAY + UP_SHEET + gap + 2)
    return Plane((x1, y2, rim + gap + 2.0), x_dir=(1, 0, 0), z_dir=(0, 0, -1))


def bracket(opening):
    """Bracket between upstand and hood as a bent part, 40 mm wide, screwed to both."""
    height = inflow_gap(opening) + 70
    return BentPart(40, height, 3.0, {"top": 30}, holes=[(20, 15, 6.5), (20, 40, 6.5)])


def bracket_planes(opening, rim):
    """Planes of the four brackets on the two short sides of the upstand."""
    x1, y1, x2, y2 = grown(opening, SHEET + PLAY + UP_SHEET)
    places = [y1 + (y2 - y1) * q for q in (0.2, 0.8)]
    return [Plane((x1, y + 20, rim - 70), x_dir=(0, -1, 0), z_dir=(-1, 0, 0)) for y in places] + [Plane((x2, y - 20, rim - 70), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) for y in places]
