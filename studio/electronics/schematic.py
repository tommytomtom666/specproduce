"""Draws circuit.json: every part as a box with its pins, connected through named nets like on a schematic with net labels. SVG, PDF and PNG."""
from __future__ import annotations

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Polygon

from .circuit import Circuit, Grid

INK, MUTED, GROUND, POWER = "#18262b", "#5d6f76", "#5d6f76", "#b3261e"
COLOURS = ["#0b5d5e", "#8a4b08", "#5b3f8c", "#1d5fa8", "#7a5a00", "#a03a6b", "#2e6b2e", "#4a5568"]
STEP, WIDTH, GAP, COLUMN = 4.2, 34, 9, 92   # mm on paper
KINDS = [("supply", "protection", "switch", "interface"), ("controller",), ("sensor", "actuator")]


def _colours(g: Grid) -> dict:
    supply = g.spread([n for n, pins in g.nets.items() if any(x.kind in ("power_out", "power_in") for _, x in pins)], load=False, both=True)
    signals = [n for n in g.nets if n not in g.ground and n not in supply]
    return {n: GROUND if n in g.ground else POWER for n in g.nets} | {n: COLOURS[i % len(COLOURS)] for i, n in enumerate(sorted(signals))}


def _symbol(ax, p, x, y):
    """Small mark for what a two-pin part does, so that a fuse is not just a box."""
    kind, links = "".join(c for c in p.ref if c.isalpha()), p.links
    if kind == "R":
        ax.add_patch(FancyBboxPatch((x - 3.4, y - 1.1), 6.8, 2.2, boxstyle="square,pad=0", fc="none", ec=INK, lw=0.8))
    elif kind == "F":
        ax.add_patch(FancyBboxPatch((x - 3.4, y - 1.1), 6.8, 2.2, boxstyle="square,pad=0", fc="none", ec=INK, lw=0.8))
        ax.plot([x - 5, x + 5], [y, y], color=INK, lw=0.8)
    elif kind == "D":
        ax.add_patch(Polygon([(x - 1.6, y + 1.6), (x - 1.6, y - 1.6), (x + 1.4, y)], fc="none", ec=INK, lw=0.8))
        ax.plot([x + 1.4, x + 1.4], [y - 1.6, y + 1.6], color=INK, lw=0.8)
    elif kind in ("SW", "TH", "TS") and links:
        ax.plot([x - 4.5, x - 2, x + 2], [y, y, y + 1.8], color=INK, lw=0.8)
        ax.plot([x + 2, x + 4.5], [y, y], color=INK, lw=0.8)
        ax.plot([x - 2, x + 2], [y, y], "o", color=INK, ms=1.6)


def _sides(p):
    """Inputs left, outputs and ground right, so that a sheet reads from left to right. Two pins: one each."""
    if len(p.pins) == 2:
        return [p.pins[0]], [p.pins[1]]
    through = {k.a for k in p.links} if {x.kind for x in p.pins} <= {"passive", "ground"} and len(p.links) * 2 == len(p.pins) else None   # switch, connector
    left = [x for x in p.pins if (x.name in through if through else x.kind in ("power_in", "input") or x.name == "G")]   # G: gate
    right = [x for x in p.pins if x not in left]
    while len(p.pins) > 8 and abs(len(left) - len(right)) > 1:   # balance long boards
        a, b = (left, right) if len(left) < len(right) else (right, left)
        a.append(b.pop(0))
    return left, right


def _height(p):
    return max(len(x) for x in _sides(p)) * STEP + 9


def draw(c: Circuit, s, title: str) -> Figure:
    g, kind = Grid(c), {d.id: d for d in s.electronics.devices}
    colours = _colours(g)
    columns = [[p for d in kind.values() if d.kind in group for p in c.parts if p.device == d.id] for group in KINDS]
    # Too long a column goes on beside itself
    columns = [q for col in columns for q in _split(col)]
    height = max(sum(_height(p) + GAP for p in col) for col in columns) + 20
    width = len(columns) * COLUMN + 8
    fig = Figure(figsize=(width / 25.4, height / 25.4))
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, width), ylim=(0, height))
    ax.axis("off")
    ax.text(6, height - 7, title, fontsize=11, weight="bold", color=INK, va="center")
    ax.text(6, height - 12.5, "Same name = connected. Checked against rules by SpecProduce, not measured on a real device.", fontsize=6.5, color=MUTED, va="center")
    for i, col in enumerate(columns):
        x, y = i * COLUMN + 4 + (COLUMN - WIDTH) / 2, height - 20
        for p in col:
            _part(ax, p, kind[p.device], x, y, colours, g)
            y -= _height(p) + GAP
    return fig


def _split(col, at_most=250):
    out, now, length = [], [], 0
    for p in col:
        if now and length + _height(p) + GAP > at_most:
            out.append(now)
            now, length = [], 0
        now.append(p)
        length += _height(p) + GAP
    return [*out, now] if now else out


def _cut(text, n):
    return text if len(text) <= n else text[:n - 1] + "…"


def _part(ax, p, device, x, y, colours, g):
    h = _height(p)
    ax.add_patch(FancyBboxPatch((x, y - h), WIDTH, h, boxstyle="round,pad=0,rounding_size=1", fc="#ffffff", ec=INK, lw=1.0))
    ax.text(x, y + 1.2, f"{p.ref}  {_cut(p.name, 42)}", fontsize=6.6, weight="bold", color=INK, va="bottom")
    ax.text(x + WIDTH / 2, y - 2.6, _cut(p.value or device.name, 30), fontsize=5.2, color=MUTED, va="center", ha="center")
    if len(p.pins) == 2:
        _symbol(ax, p, x + WIDTH / 2, y - 7.4)
    for pins, side in zip(_sides(p), (-1, 1)):
        edge = x if side < 0 else x + WIDTH
        for i, pin in enumerate(pins):
            v = y - 7.4 - i * STEP
            align = "left" if side < 0 else "right"
            if len(p.pins) > 2 or len(pin.name) < 5:
                ax.text(edge - side * 1.2, v, _cut(pin.name, 15), fontsize=5.4, color=INK, va="center", ha=align)
            if not pin.net:
                ax.plot([edge, edge + side * 2.5], [v, v], color=MUTED, lw=0.7)
                ax.plot([edge + side * 2.5], [v], "x", color=MUTED, ms=3, mew=0.8)
                continue
            colour, tip = colours[pin.net], edge + side * 5
            ax.plot([edge, tip], [v, v], color=colour, lw=1.3)
            if pin.net in g.ground:
                for k, w in enumerate((1.6, 1.0, 0.4)):
                    ax.plot([tip + side * k * 0.6] * 2, [v - w, v + w], color=colour, lw=1)
                ax.text(tip + side * 2.4, v, pin.net, fontsize=5.2, color=colour, va="center", ha="right" if side < 0 else "left")
            else:
                ax.text(tip + side * 0.8, v, pin.net, fontsize=5.6, color=colour, weight="bold", va="center", ha="right" if side < 0 else "left",
                        bbox={"boxstyle": "square,pad=0.18", "fc": "#ffffff", "ec": colour, "lw": 0.6})


def write(c: Circuit, s, folder: Path):
    fig = draw(c, s, f"{s.designation}: circuit")
    for kind in ("svg", "pdf"):
        fig.savefig(folder / f"schematic.{kind}", metadata={"Date": None} if kind == "svg" else {"CreationDate": None})
    fig.savefig(folder / "schematic.png", dpi=130)
