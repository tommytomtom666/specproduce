"""Bent parts: a rectangular base with up to four 90-degree bends in the same direction.

The same dimensions yield the 3D part, the flat pattern and the rule check. The outside of the base lies at z = 0,
the flanges point towards +z. Dimensions are outside dimensions, the origin is the bottom left corner.
The corners stay open (corner relief), so the part can be bent from one blank.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from build123d import Align, Box, Cylinder, Plane, Polyline, Pos, Rot, extrude, make_face

SIDES = ("left", "right", "bottom", "top")


@dataclass
class BentPart:
    width: float
    height: float
    thickness: float
    flanges: dict = field(default_factory=dict)        # {"left": 20, ...} outside height from z = 0
    radius: float | None = None                         # inside radius, default = sheet thickness
    holes: list = field(default_factory=list)         # (x, y, d) in the base
    cutouts: list = field(default_factory=list)     # (x, y, w, h) in the base, bottom left corner
    flange_holes: list = field(default_factory=list)  # (side, position along the edge, z, d)
    k_factor: float = 0.4

    def __post_init__(self):
        self.radius = self.thickness if self.radius is None else self.radius
        wrong = set(self.flanges) - set(SIDES)
        if wrong:
            raise ValueError(f"Bent part: unknown sides {wrong}, allowed are {SIDES}")

    # ---- Dimensions
    @property
    def zone(self):
        """Width of the bend zone at the outside dimension."""
        return self.radius + self.thickness

    @property
    def arc(self):
        """Developed length of the bend arc."""
        return math.pi / 2 * (self.radius + self.k_factor * self.thickness)

    def _margin(self, side):
        return self.zone if side in self.flanges else 0.0

    def _span_range(self, side):
        """Position of the flange along its edge: between the bend zones of its neighbours."""
        a, b, length = ("bottom", "top", self.height) if side in ("left", "right") else ("left", "right", self.width)
        return self._margin(a), length - self._margin(b)

    # ---- 3D
    def _am_margin(self, side, solid):
        """Body is built for the left edge: x inwards, y along the edge."""
        if side == "left":
            return solid
        if side == "right":
            return Pos(self.width, 0, 0) * solid.mirror(Plane.YZ)
        k = solid.mirror(Plane((0, 0, 0), z_dir=(1, -1, 0)))   # swap x and y
        return k if side == "bottom" else Pos(0, self.height, 0) * k.mirror(Plane.XZ)

    def part(self):
        t, r = self.thickness, self.radius
        x0, x1, y0, y1 = self._margin("left"), self.width - self._margin("right"), self._margin("bottom"), self.height - self._margin("top")
        corner = (Align.MIN, Align.MIN, Align.MIN)
        k = Pos(x0, y0, 0) * Box(x1 - x0, y1 - y0, t, align=corner)
        for side, h in self.flanges.items():
            a, b = self._span_range(side)
            n = 8
            outer = [(self.zone - self.zone * math.sin(w), self.zone - self.zone * math.cos(w)) for w in (i * math.pi / 2 / n for i in range(n + 1))]
            inner = [(self.zone - r * math.sin(w), self.zone - r * math.cos(w)) for w in (i * math.pi / 2 / n for i in range(n + 1))]
            profile = make_face(Polyline(*outer, (0, h), (t, h), *reversed(inner), close=True))
            fl = extrude(Plane.XZ * profile, amount=-(b - a))
            k += self._am_margin(side, Pos(0, a, 0) * fl)
        for x, y, d in self.holes:
            k -= Pos(x, y, t / 2) * Cylinder(d / 2, 3 * t)
        for x, y, b, h in self.cutouts:
            k -= Pos(x, y, -t) * Box(b, h, 3 * t, align=corner)
        for side, s, z, d in self.flange_holes:
            k -= self._am_margin(side, Pos(t / 2, s, z) * Rot(0, 90, 0) * Cylinder(d / 2, 3 * t))
        return k

    # ---- Flat pattern
    def flat_pattern(self):
        """Blank with its origin in the base corner of the bend zone: outline, holes, cut-outs, bend lines."""
        lf = {s: h - self.zone + self.arc for s, h in self.flanges.items()}
        x0, x1, y0, y1 = self._margin("left"), self.width - self._margin("right"), self._margin("bottom"), self.height - self._margin("top")
        l, r, u, o = (lf.get(s, 0.0) for s in SIDES)
        outline = [(x0, y0)]
        if u:
            outline += [(x0, y0 - u), (x1, y0 - u)]
        outline.append((x1, y0))
        if r:
            outline += [(x1 + r, y0), (x1 + r, y1)]
        outline.append((x1, y1))
        if o:
            outline += [(x1, y1 + o), (x0, y1 + o)]
        outline.append((x0, y1))
        if l:
            outline += [(x0 - l, y1), (x0 - l, y0)]
        tidy = [p for i, p in enumerate(outline) if p != outline[i - 1]]
        half = self.arc / 2
        strokes = {"left": ((x0 - half, y0), (x0 - half, y1)), "right": ((x1 + half, y0), (x1 + half, y1)),
                  "bottom": ((x0, y0 - half), (x1, y0 - half)), "top": ((x0, y1 + half), (x1, y1 + half))}
        circles = list(self.holes)
        for side, s, z, d in self.flange_holes:
            w = z - self.zone + self.arc
            circles.append({"left": (x0 - w, s, d), "right": (x1 + w, s, d), "bottom": (s, y0 - w, d), "top": (s, y1 + w, d)}[side])
        return {"outline": tidy, "circles": circles, "rectangles": list(self.cutouts),
                "bend_lines": [(s, *strokes[s]) for s in self.flanges],
                "quantity": (x1 - x0 + l + r, y1 - y0 + u + o)}

    # ---- Rules
    def rules(self, max_stock_sheet=(1500, 3000)):
        """[(rule, actual, target, met)]. Common guide values for laser cutting and air bending, not a standard."""
        t, r = self.thickness, self.radius
        z = []
        if self.flanges:
            z.append(("Inside radius at least sheet thickness", r, t, r >= t - 1e-9))
            target = 4 * t + r + t
            actual = min(self.flanges.values())
            z.append(("Flange height at least 5 t + r", actual, target, actual >= target - 1e-9))
        edges = [(x - d / 2, self.width - x - d / 2, y - d / 2, self.height - y - d / 2) for x, y, d in self.holes]
        edges += [(x, self.width - x - b, y, self.height - y - h) for x, y, b, h in self.cutouts]
        bend, margin = [], []
        for k in edges:
            for side, a in zip(SIDES, k):
                (bend if side in self.flanges else margin).append(a - self._margin(side))
        for side, s, h, d in self.flange_holes:
            bend.append(h - d / 2 - self.zone)
            margin.append(self.flanges[side] - h - d / 2)
        if bend:
            z.append(("Hole edge to bend zone at least 2 t", round(min(bend), 2), 2 * t, min(bend) >= 2 * t - 1e-9))
        if margin:
            z.append(("Hole edge to sheet edge at least 1.5 t", round(min(margin), 2), 1.5 * t, min(margin) >= 1.5 * t - 1e-9))
        ds = [d for _, _, d in self.holes] + [d for *_, d in self.flange_holes]
        if ds:
            z.append(("Hole diameter at least t", min(ds), t, min(ds) >= t - 1e-9))
        a, b = sorted(self.flat_pattern()["quantity"])
        z.append((f"Blank fits on the sheet {max_stock_sheet[0]} × {max_stock_sheet[1]}", round(b, 1), max_stock_sheet[1], a <= max_stock_sheet[0] and b <= max_stock_sheet[1]))
        return z
