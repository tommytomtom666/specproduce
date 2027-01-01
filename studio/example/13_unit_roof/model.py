"""Flat weather roof for a machine with a level top: rails, roof sheets with a slope to the rear, opening for an air duct with upstand, sleeve and rain hood.

Origin: front left corner of the machine, on its upper edge. X = length, Y = depth (y = 0 is the front), Z = height. Everything lies above z = 0.
The rails rest on the outer edges of the machine, its top carries nothing in between except under the middle rails.
With opening = 1 the roof has a cut-out. Its position belongs to the machine, which has a collar of 60 mm around its own opening there.
All numbers are general guide values, no dimensions of a manufacturer.
"""
import math

from tools import flat_roof as fr, roof_loads, roof_opening as ro

GAP = 45                                  # height of the rear rail, air between machine and roof
SLEEVE_Z = 10                             # the sleeve begins above the flange of the collar
WIND, SUCTION = 0.8, 1.4                  # peak velocity pressure in kN/m² and factor suction plus pressure from below, assumptions
YIELD = 140                               # N/mm²
RAILS = ("K01", "K02", "K03", "K12", "K13", "K14")


def opening(p):
    """Clear opening (x1, y1, x2, y2) in mm or None."""
    if not p["opening"]:
        return None
    x, y = p["opening_x"], p["opening_y"]
    return x, y, x + p["opening_length"], y + p["opening_width"]


def places(p):
    return fr.rails(p["length"], p["width"], int(p["rails"]), opening(p))


def sheets(p):
    """{component: [(where, bent part)]}. Where is the place of rails() for a rail and x for sheets and strips."""
    L, B, s, o, f, rows = p["length"], p["width"], p["slope"], p["overhang"], opening(p), places(p)
    rail = lambda row: (row, fr.rail(row, B, GAP, s, L, o, f))  # noqa: E731
    roof = fr.roof_sheets(L, B, s, o, rows, f, ro.roof_cutout(f) if f else None)
    middle = {k: [] for k in ("K02", "K12", "K13", "K14")}      # K02 and K13 run to the rear end, K12 and K14 are the pieces in front of an opening
    levels = sorted({y for y, *_ in rows[1:-1]})
    for row in rows[1:-1]:
        second, before = levels.index(row[0]), f is not None and row[2] < f[0]
        middle[("K13", "K14")[before] if second else ("K02", "K12")[before]].append(rail(row))
    return middle | {"K01": [rail(rows[0])], "K03": [rail(rows[-1])], "K05": roof[:1], "K06": roof[1:], "K07": fr.cover_strips(L, B, s, o, f)}


def sheet_parts(p):
    f = opening(p)
    out = {k: rows[0][1] for k, rows in sheets(p).items() if rows}
    return out | ({"K10": ro.hood(f), "K11": ro.bracket(f)} if f else {})


def rim(p):
    """Height of the upper edge of the sleeve."""
    return ro.rim_height(opening(p), lambda y: fr.underside(y, p["width"], 0, GAP, p["slope"]) + fr.SHEET / math.cos(math.radians(p["slope"])))


def build(p):
    B, s, o, f = p["width"], p["slope"], p["overhang"], opening(p)
    t = {f"K{i:02d}": [] for i in range(1, 15)}
    for k, rows in sheets(p).items():
        for where, part in rows:
            if k in RAILS:
                t[k].append(fr.rail_plane(where, 0).location * part.part())
                t["K04"].append(fr.rail_seal(where, B, 0, GAP, s))
            else:   # the strip lies on top of the sheets
                t[k].append(fr.roof_plane(where, B, 0, GAP, s, o).offset(-fr.SHEET if k == "K07" else 0).location * part.part())
    if f:
        top = rim(p)
        t["K08"] = [ro.roof_upstand(f, fr.roof_plane(0, B, 0, GAP, s, o), top)]
        t["K09"] = [ro.sleeve(f, SLEEVE_Z, top)]
        t["K10"] = [ro.hood_plane(f, top).location * ro.hood(f).part()]
        t["K11"] = [e.location * ro.bracket(f).part() for e in ro.bracket_planes(f, top)]
    return t


def metrics(p, parts):
    L, B = p["length"], p["width"]
    boxes = lambda k: [f.bounding_box() for f in parts.get(k, [])]  # noqa: E731
    roof = boxes("K05") + boxes("K06")
    rails_ = [b for k in RAILS for b in boxes(k)]
    y = sorted({round(b.min.Y, 3) for b in rails_})
    face = max((f for f in parts["K05"][0].faces() if f.normal_at().Z > 0.9), key=lambda f: f.area).normal_at()
    screws = sum(len(x.holes) for k in ("K05", "K06") for _, x in sheets(p)[k])
    span = max(b - a for a, b in zip(y, y[1:]))
    area = (max(b.max.X for b in roof) - min(b.min.X for b in roof)) * (roof[0].max.Y - roof[0].min.Y)
    out = {"roof_length": boxes("K01")[0].size.X + 20, "roof_width": max(b.max.Y for b in rails_) - min(b.min.Y for b in rails_) + 2 * fr.INSET,
           "bearing_level": min(b.min.Z for b in rails_), "roof_sheets_count": len(roof), "rail_rows_count": len(y), "rail_span_mm": span,
           "roof_overhang_mm": min(-min(b.min.X for b in roof), max(b.max.X for b in roof) - L, -roof[0].min.Y, roof[0].max.Y - B),
           "roof_slope_deg": math.degrees(math.atan2(face.Y, face.Z)), "roof_gap_mm": boxes("K03")[0].max.Z,
           "calc_deflection_mm": roof_loads.snow_deflection(p["snow_load"], span, fr.SHEET), "calc_safety": roof_loads.snow_safety(p["snow_load"], span, fr.SHEET, YIELD),
           "calc_uplift_n": roof_loads.uplift_per_screw(WIND, SUCTION, area, screws), "opening_count": len(parts.get("K08", []))}
    return out | (opening_metrics(p, parts) if p["opening"] else {"clear_length": 0.0, "clear_width": 0.0})


def opening_metrics(p, parts):
    """Measured on sleeve, upstand and hood."""
    sleeve, up, hood = (parts[k][0].bounding_box() for k in ("K09", "K08", "K10"))
    edge = ro.SHEET + ro.PLAY + ro.UP_SHEET      # the widest place of the sleeve is the flange on the upstand
    surface = fr.underside(opening(p)[1], p["width"], 0, GAP, p["slope"]) + fr.SHEET
    return {"clear_length": sleeve.size.X - 2 * edge, "clear_width": sleeve.size.Y - 2 * edge, "upstand_mm": up.max.Z - surface,
            "hood_cover_mm": sleeve.max.Z - hood.min.Z, "hood_overhang_mm": min(sleeve.min.X + edge - hood.min.X, sleeve.min.Y + edge - hood.min.Y)}
