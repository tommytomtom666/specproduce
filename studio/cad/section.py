"""Detail section of an assembly: horizontal section at height z, seen from above, as DXF, PDF and PNG."""
from __future__ import annotations

COLOURS = ["#7f97a3", "#a3b3bb", "#c9a36a", "#2f5d73", "#4f86a0", "#f0dfa8", "#3b3b3b", "#d2541b", "#7a9a5b", "#8d6fa8"]


def _points(wire):
    """Vertices of a wire, arcs are divided into short segments."""
    pnt = []
    for e in wire.order_edges():
        n = 1 if e.geom_type.name == "LINE" else 24
        pnt += [(p.X, p.Y) for p in (e @ (i / n) for i in range(n))]
    return pnt


def section(parts, names, choice, title, out_base):
    """choice: {"z": height, "pane": [x1, x2, y1, y2], "mass": [{"start": [x, y], "end": [x, y], "direction": "h"|"v", "distance": mm}]}"""
    import ezdxf
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from build123d import Align, Box, Pos
    from matplotlib.colors import to_rgb
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path

    x1, x2, y1, y2 = choice["pane"]
    z = choice["z"]
    # Section picture as the face of the cut bodies in plane z
    casebox = Pos(x1, y1, z - 1) * Box(x2 - x1, y2 - y1, 1, align=(Align.MIN, Align.MIN, Align.MIN))
    doc = ezdxf.new("R2010", setup=True)
    doc.units = 4
    msp = doc.modelspace()
    b, h = x2 - x1, y2 - y1
    fig, ax = plt.subplots(figsize=(11, max(4.5, 11 * h / b * 0.8)))
    shown = []
    for nr, (k, shapes) in enumerate(parts.items()):
        colour = names[k].get("colour") or COLOURS[nr % len(COLOURS)]
        doc.layers.add(k).rgb = tuple(round(c * 255) for c in to_rgb(colour))
        for f in shapes:
            bb = f.bounding_box()
            if bb.max.Z < z - 1 or bb.min.Z > z or bb.max.X < x1 or bb.min.X > x2 or bb.max.Y < y1 or bb.min.Y > y2:
                continue
            rest = f & casebox
            for area in (rest.faces() if rest is not None and not isinstance(rest, list) else []):
                if abs(area.center().Z - z) > 1e-6 or area.normal_at().Z < 0.99:
                    continue
                rings = [_points(area.outer_wire())] + [_points(w) for w in area.inner_wires()]
                corners, codes = [], []
                hatch = msp.add_hatch(dxfattribs={"layer": k})
                hatch.set_pattern_fill("ANSI31", scale=0.25 if b < 120 else 1)
                for r in rings:
                    msp.add_lwpolyline(r, close=True, dxfattribs={"layer": k})
                    hatch.paths.add_polyline_path(r, is_closed=True)
                    corners += r + [r[0]]
                    codes += [Path.MOVETO] + [Path.LINETO] * (len(r) - 1) + [Path.CLOSEPOLY]
                path = Path(corners, codes)
                ax.add_patch(PathPatch(path, facecolor=colour, edgecolor="#111", lw=0.8))
                if k not in [g[0] for g in shown]:
                    shown.append((k, colour))
    for m in choice.get("mass") or []:
        (ax1, ay1), (bx, by) = m["start"], m["end"]
        d, horiz = m.get("distance", 5), m.get("direction", "h") == "h"
        basis = (ax1, max(ay1, by) + d) if horiz else (max(ax1, bx) + d, ay1)
        msp.add_linear_dim(base=basis, p1=(ax1, ay1), p2=(bx, by), angle=0 if horiz else 90, dimstyle="EZDXF",
                           override={"dimtxt": b / 45, "dimasz": b / 70, "dimlfac": 1, "dimdec": 2, "dimdsep": ord("."), "dimzin": 8}).render()
        value = f"{abs(bx - ax1) if horiz else abs(by - ay1):.2f}".rstrip("0").rstrip(".")
        if horiz:
            for x, y in ((ax1, ay1), (bx, by)):
                ax.plot([x, x], [y, basis[1]], color="#111", lw=0.6)
            ax.annotate("", (ax1, basis[1]), (bx, basis[1]), arrowprops={"arrowstyle": "<->", "lw": 0.8, "shrinkA": 0, "shrinkB": 0})
            ax.text((ax1 + bx) / 2, basis[1] + h / 90, value, ha="center", va="bottom", fontsize=10)
        else:
            for x, y in ((ax1, ay1), (bx, by)):
                ax.plot([x, basis[0]], [y, y], color="#111", lw=0.6)
            ax.annotate("", (basis[0], ay1), (basis[0], by), arrowprops={"arrowstyle": "<->", "lw": 0.8, "shrinkA": 0, "shrinkB": 0})
            ax.text(basis[0] + b / 150, (ay1 + by) / 2, value, ha="left", va="center", fontsize=10)
    ax.set_xlim(x1 - b * .02, x2 + b * .08)
    ax.set_ylim(y1 - h * .04, y2 + h * .32)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title(f"{title}: section at z = {z:g} mm, seen from above, dimensions in mm", loc="left", fontsize=11)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, fc=f, ec="#111", lw=.6, label=f"{k} {names[k]['name']}") for k, f in shown],
              loc="upper center", bbox_to_anchor=(0.5, 0), ncol=4, frameon=False, fontsize=9)
    doc.saveas(out_base + ".dxf")
    fig.savefig(out_base + ".pdf", bbox_inches="tight")
    fig.savefig(out_base + ".png", dpi=130, bbox_inches="tight")
    plt.close(fig)
