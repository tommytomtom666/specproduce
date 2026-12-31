from math import cos, pi, sin, sqrt

from blocks import block, count, mm
from build123d import Circle, Polyline, Pos, Rectangle, Rot, extrude, make_face, scale

GAP_X = 10.5      # motif centre to window centre, leaves 2.5 mm to the window at the largest width with every motif


def _heart(width):
    """Upright heart centred on its bounding box: a square on its corner with a half circle on each upper side."""
    s = width / (1 + 1 / sqrt(2))
    q = s / (2 * sqrt(2))
    face = Rot(0, 0, 45) * Rectangle(s, s) + Pos(-q, q) * Circle(s / 2) + Pos(q, q) * Circle(s / 2)
    return Pos(0, (2 * q - (q + s / 2)) / 2) * face


def _star(width):
    """Upright five-pointed star centred on its bounding box, slightly plump so the points stay printable."""
    r = width / (2 * sin(0.4 * pi))
    radii = (r, 0.45 * r)
    points = [(radii[i % 2] * sin(i * pi / 5), radii[i % 2] * cos(i * pi / 5)) for i in range(10)]
    return Pos(0, -r * (1 - cos(pi / 5)) / 2) * make_face(Polyline(*points, close=True))


def _moon(width):
    """Tilted crescent centred on its bounding box, about 5 % higher than wide."""
    face = Rot(0, 0, 25) * (Circle(1) - Pos(0.45, 0) * Circle(0.8))
    box = face.bounding_box()
    return scale(Pos(-box.center().X, -box.center().Y) * face, width / box.size.X)


@block("Motif on the lid")
def heart_mark(a, width=mm("Width", 7, 5, 8), depth=mm("Depth", 0.3, 0.2, 0.3),
               motif=count("Motif (1 heart, 2 star, 3 moon)", 1, 1, 3)):
    """Engraved motif (heart, star or moon) next to the temperature window, so that two sensors can be told apart."""
    window = max((w.bounding_box() for w in a.parts["K07"]), key=lambda b: b.max.Z)
    centre = window.center()
    top = a.parts["K02"][0].bounding_box().max.Z
    outline = (_heart, _star, _moon)[int(motif) - 1](width)
    tool = Pos(centre.X + GAP_X, centre.Y, top - depth) * extrude(outline, 1.0, dir=(0, 0, 1))
    a.parts["K02"] = [lid - tool for lid in a.parts["K02"]]
