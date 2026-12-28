"""Cutting plan for panel material: layout of the raw panels with dimensions, as DXF, PDF and PNG."""
from __future__ import annotations

import os
import tempfile

from drawing import PAGES, MARGIN, MARGIN_L, SF_H, dimstyle_override, new_doc_document, frame, rendering, scale_txt, title_block, text

SCALES = (0.2, 0.1, 0.05, 0.04, 0.025, 0.02, 0.01)
AIR = 24.0    # paper mm around every panel for dimensions and heading


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def panel_plan(plan, names, title, number, meta, out_base):
    """plan: {"plate": [length, width], "gap": mm, "parts": [{"part", "plate", "x", "y", "l", "b"}]}"""
    L, B = plan["plate"]
    parts = plan["parts"]
    if not parts:
        raise ValueError("Cutting plan: at least one part is larger than the raw panel")
    count = max(t["plate"] for t in parts)
    page = PAGES["A3"]
    wide, high = page[0] - MARGIN_L - MARGIN, page[1] - 2 * MARGIN - SF_H - 6
    choice = None
    for s in SCALES:
        columns = int(wide // (L * s + 2 * AIR))
        if columns and -(-count // columns) * (B * s + 2 * AIR) <= high:
            choice = s, columns
            break
    if not choice:
        raise ValueError(f"Cutting plan: {count} panels do not fit on one sheet")
    s, columns = choice
    tmp = tempfile.mktemp(suffix=".dxf")
    doc = new_doc_document({}, tmp)
    os.remove(tmp)
    doc.layers.add("section", lineweight=50)
    msp = doc.modelspace()
    frame(msp, page)
    title_block(msp, page, dict(meta, plot_scale=scale_txt(s), sheet_size="A3 landscape", number=number + "-Z", designation=f"{title}, blank"[:40], mass="-"))
    mass = {"dimstyle": "EZDXF", "override": dimstyle_override(s), "dxfattribs": {"layer": "dimensioning"}}
    for nr in range(1, count + 1):
        column, row = (nr - 1) % columns, (nr - 1) // columns
        x0 = MARGIN_L + AIR + column * (L * s + 2 * AIR)
        y0 = page[1] - MARGIN - AIR - B * s - row * (B * s + 2 * AIR)
        f = lambda x, y: (x0 + x * s, y0 + y * s)  # noqa: E731
        here = [t for t in parts if t["plate"] == nr]
        msp.add_lwpolyline([f(0, 0), f(L, 0), f(L, B), f(0, B)], close=True, dxfattribs={"layer": "title_block"})
        text(msp, f"Raw panel {nr} of {count}", x0, y0 + B * s + 16, h=3.5)
        for t in here:
            x, y, l, b = t["x"], t["y"], t["l"], t["b"]
            msp.add_lwpolyline([f(x, y), f(x + l, y), f(x + l, y + b), f(x, y + b)], close=True, dxfattribs={"layer": "section"})
            mx, my = f(x + l / 2, y + b / 2)
            item_rows = [f"{t['part']} {names[t['part']]['name']}", f"{num(l)} × {num(b)}"]
            if b * s < 14:   # narrow strips: everything on one line
                item_rows = [", ".join(item_rows)]
            for i, z in enumerate(item_rows):
                text(msp, z, mx, my + 3 * (len(item_rows) - 1) - 6 * i, h=3.5, align="MIDDLE_CENTER")
        msp.add_linear_dim(base=(x0, y0 + B * s + 9), p1=f(0, B), p2=f(L, B), **mass).render()
        msp.add_linear_dim(base=(x0 - 9, y0), p1=f(0, 0), p2=f(0, B), angle=90, **mass).render()
    y = MARGIN + SF_H - 4
    for z in (f"Loss per saw cut: {num(plan['gap'])} mm is allowed for.", "Lines are finished dimensions, saw next to the line.",
              "Notches and slots are shown on the part sheets."):
        text(msp, z, MARGIN_L + 6, y, h=3.5)
        y -= 7
    doc.saveas(out_base + ".dxf")
    rendering(doc, page, out_base + ".pdf", out_base + ".png")
