"""Cut-outs that make walls and plates lighter: rows of pockets with slanted webs like a truss, and windows with rounded corners.

All faces lie in the plane of the wall, u along it and v upwards, in mm. Subtract them after an extrude through the thickness.
"""
import math

from build123d import Kind, Polyline, Pos, RectangleRounded, make_face, offset


def top_edge(outline, u):
    """Height v in mm of the upper edge of a wall at u. outline = [(u, v)] of the upper edge from left to right."""
    for (u1, v1), (u2, v2) in zip(outline, outline[1:]):
        if u1 <= u <= u2:
            return v1 + (v2 - v1) * (u - u1) / (u2 - u1) if u2 > u1 else min(v1, v2)
    raise ValueError(f"u = {u} is outside the outline")


def pocket_row(u1, u2, v1, outline, count, web, radius, slant=0.35):
    """[face] of count pockets between u1 and u2, from v1 up to the line outline = [(u, v)]. web = width of the webs in mm, measured across them,
    radius of the corners in mm, slant = horizontal run of a web per mm of height, less if the pockets would get too narrow.
    Neighbouring webs lean in opposite directions."""
    pitch, out = (u2 - u1) / count, []
    spare = pitch - 1.1 * web - 2 * radius - 1
    if spare < 0:
        raise ValueError(f"{count} pockets with webs of {web:g} mm do not fit into {u2 - u1:.0f} mm")
    slant = min(slant, spare / 2 / max(max(v for _, v in outline) - v1 - 12, 12))
    lean = lambda i: 0 if i in (0, count) else slant * (1 if i % 2 else -1)  # noqa: E731
    half = web / 2 * math.sqrt(1 + slant ** 2)
    for i in range(count):
        a, b = u1 + i * pitch, u1 + (i + 1) * pitch
        left = lambda v, s=lean(i), u=a, d=0 if i == 0 else half: u + d + s * (v - v1 - 12)  # noqa: E731, B023
        right = lambda v, s=lean(i + 1), u=b, d=0 if i == count - 1 else half: u - d + s * (v - v1 - 12)  # noqa: E731, B023
        # upper corners lie on the edge line, two steps are enough because the webs are steep
        vl = vr = v1
        for _ in range(8):
            vl, vr = top_edge(outline, min(max(left(vl), u1), u2)), top_edge(outline, min(max(right(vr), u1), u2))
        knees = [(u, v) for u, v in outline if left(vl) + 0.01 < u < right(vr) - 0.01]
        face = make_face(Polyline((left(v1), v1), (right(v1), v1), (right(vr), vr), *reversed(knees), (left(vl), vl), close=True))
        # shrink and grow again: rounds every corner and also survives short edges and pointed ends
        out += offset(offset(face, -radius, kind=Kind.INTERSECTION), radius, kind=Kind.ARC).faces()
    return out


def window(u, v, width, height, radius):
    """Rounded rectangular window with its centre at (u, v), everything in mm."""
    return Pos(u, v) * RectangleRounded(width, height, radius)


def smallest_web(faces):
    """Smallest distance in mm between neighbouring cut-outs, measured on the faces."""
    return min((a.distance_to(b) for i, a in enumerate(faces) for b in faces[i + 1:]), default=math.inf)
