"""Linear axis with trapezoidal lead screw, assembly around uploaded purchased parts.

Origin: top of the base plate below the lead screw, at the outer face of the motor plate. X = lead screw axis, Y = across, Z upwards.
Motor, coupling, bearings, shaft supports, linear bearings and nut come as STEP from the parts library. The code reads their mounting dimensions and
performance data from their technical data: if an article is swapped, hole patterns, axis height and lengths of the made parts change along with it.
Assumptions: screws are missing in the model, threads are shown as core holes, lead screw and nut as smooth cylinders.
"""
import math

from sheet_metal import BentPart
from build123d import Align, Axis, Box, Cylinder, Plane, Pos, Rot
from parts import data, load

BOTTOM = (Align.CENTER, Align.CENTER, Align.MIN)
PASS_NO = {3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6}   # mm, clearance hole medium to ISO 273
CORE_HOLE = {3: 2.5, 4: 3.3, 5: 4.2, 6: 5.0}    # mm, core hole for coarse thread
BASIS_D = 10          # mm base plate
AIR = 3              # mm below motor and bearings
MARGIN = 6              # mm of sheet next to the outermost attached part
END_POSITION = 5           # mm of reserve in each end position
EDGE_DEPTH = 11      # mm core hole in the lower edge of the upright plates
HEAD_D, HEAD_T = 10, 5.5   # mm counterbore for M5 cap screw in the base plate
HOLDER_T = 3          # mm sheet of the nut bracket
HOLDER_B, HOLDER_L = 40, 25   # mm support of the nut bracket on the carriage
SHAFT_D = 8           # mm guide shaft, matching SHF8 and SC8UU
LEAD_SCREW_CORE = 5.5    # mm core diameter Tr8 with 2 mm pitch: 8 - 2 - 2 * 0.25
GROUND = 9.81           # m/s²
STEEL_E = 210000      # MPa
SPEED = 50            # mm/s travel speed
ACCELERATION = 1    # m/s²
USABLE_ = 0.5         # Share of the holding torque that remains at SPEED, assumption
FRICTION = 0.2         # Thread friction steel on brass, dry, assumption
ROLLING_FRICTION = 0.01    # Linear bearing, assumption


# ---------------------------------------------------------------- Dimensions that follow from the uploaded components
def holder_mass():
    """(distance of lead screw axis to carriage plate, hole for the spigot, distance of the screw holes from the axis in y and z)"""
    m = data("K13")
    a = m["bolt_circle_mm"] / 2 * math.cos(math.radians(45))
    spigot = m["spigot_d_mm"] + 0.6
    r = max(spigot / 2, a + m["hole_d_mm"] / 2)
    bend_zone = 2 * HOLDER_T
    return bend_zone + 2 * HOLDER_T + r + 0.1, spigot, a, r


def axes(p):
    """(height of the lead screw, height of the guide shafts) above the base plate."""
    lead_screw = max(data("K08")["width_y_mm"], data("K10")["length_x_mm"]) / 2 + AIR
    return lead_screw, lead_screw + max(0, holder_mass()[0] - data("K12")["axis_height_mm"])


def lengthwise(p):
    """All positions in x, from the motor to the free end."""
    m, k, l, s, t = data("K08"), data("K09"), data("K10"), data("K11"), p["plate_d"]
    insertion = min(k["height_z_mm"] / 2 - 0.5, m["shaft_length_mm"] - t - 1)   # Motor shaft in the coupling
    coupling = m["shaft_length_mm"] - insertion
    plate1 = coupling + k["height_z_mm"] + 2 + l["height_z_mm"]
    inner1 = plate1 + t
    plate2 = inner1 + p["stroke"] + p["carriage_l"] + 2 * (s["height_z_mm"] + END_POSITION)
    carriage = inner1 + s["height_z_mm"] + END_POSITION + p["carriage_l"] / 2 + p["stroke"] * p["pose"] / 100
    return {"coupling": coupling, "plate1": plate1, "inner1": inner1, "plate2": plate2, "finish": plate2 + t, "carriage": carriage,
            "lead_screw": (coupling + k["height_z_mm"] / 2 + 0.5, plate2 + t + l["height_z_mm"] + 2)}


def panel_widths(p):
    """(motor plate, bearing plate, base plate)"""
    motor = max(data("K08")["width_y_mm"], data("K10")["width_y_mm"]) + 2 * MARGIN
    bearing = p["shaft_distance"] + data("K11")["width_y_mm"] + 2 * MARGIN
    return motor, bearing, max(motor, bearing)


def edge_holes(width):
    """Positions in y of the two screws from below into an upright plate."""
    a = min(width / 2 - 10, 30)
    return -a, a


# ---------------------------------------------------------------- Tools
def crosswise(x, y, z, d, length=100):
    """Drilling tool along x, centred on (x, y, z)."""
    return Pos(x, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, length)


def vertical(x, y, d, start, end):
    return Pos(x, y, start) * Cylinder(d / 2, end - start, align=BOTTOM)


def to_plus_x(x, y, z, part):
    """Rotate a part with axis z so that +z points to +x."""
    return Pos(x, y, z) * Rot(0, 90, 0) * part


def to_minus_x(x, y, z, part):
    return Pos(x, y, z) * Rot(0, -90, 0) * part


# ---------------------------------------------------------------- Made parts
def motor_plate(p):
    """Stands on the base plate. Hole pattern and pilot come from the data of the motor."""
    m, t, za = data("K08"), p["plate_d"], axes(p)[0]
    b = panel_widths(p)[0]
    plate = Pos(t / 2, 0, 0) * Box(t, b, za + m["width_y_mm"] / 2 + AIR, align=BOTTOM)
    plate -= crosswise(t / 2, 0, za, m["pilot_d_mm"] + 0.3)
    a = m["hole_spacing_mm"] / 2
    for y in (-a, a):
        for z in (-a, a):
            plate -= crosswise(t / 2, y, za + z, PASS_NO[m["screw_mm"]])
    for y in edge_holes(b):
        plate -= vertical(t / 2, y, CORE_HOLE[5], -1, EDGE_DEPTH)
    return plate


def bearing_plate(p, x):
    """Carries the lead screw bearing outside and the two shaft supports inside. Both instances are identical."""
    bearing, support_block, t = data("K10"), data("K11"), p["plate_d"]
    za, zw = axes(p)
    b = panel_widths(p)[1]
    plate = Pos(x + t / 2, 0, 0) * Box(t, b, zw + support_block["length_x_mm"] / 2 + 2, align=BOTTOM)
    plate -= crosswise(x + t / 2, 0, za, bearing["bore_d_mm"] + 6)
    for z in (-bearing["hole_spacing_mm"] / 2, bearing["hole_spacing_mm"] / 2):
        plate -= crosswise(x + t / 2, 0, za + z, CORE_HOLE[bearing["screw_mm"]])
    for y in (-p["shaft_distance"] / 2, p["shaft_distance"] / 2):
        for z in (-support_block["hole_spacing_mm"] / 2, support_block["hole_spacing_mm"] / 2):
            plate -= crosswise(x + t / 2, y, zw + z, CORE_HOLE[support_block["screw_mm"]])
    for y in edge_holes(b):
        plate -= vertical(x + t / 2, y, CORE_HOLE[5], -1, EDGE_DEPTH)
    return plate


def base_plate(p):
    x, (bm, bl, b), t = lengthwise(p), panel_widths(p), p["plate_d"]
    plate = Pos(x["finish"] / 2, 0, -BASIS_D) * Box(x["finish"], b, BASIS_D, align=BOTTOM)
    for xm, width in ((t / 2, bm), (x["plate1"] + t / 2, bl), (x["plate2"] + t / 2, bl)):
        for y in edge_holes(width):
            plate -= vertical(xm, y, PASS_NO[5], -BASIS_D - 1, 1) + vertical(xm, y, HEAD_D, -BASIS_D - 1, -BASIS_D + HEAD_T)
    # four M6 holes for screwing down on the table, accessible from above between the bearing plates
    for xm in (x["inner1"] + 25, x["plate2"] - 25):
        for y in (-b / 2 + 12, b / 2 - 12):
            plate -= vertical(xm, y, PASS_NO[6], -BASIS_D - 1, 1)
    return plate


def storage_places(p):
    """Centres of the four linear bearings, relative to the carriage centre."""
    a, b = p["carriage_l"] / 2 - data("K12")["length_x_mm"] / 2, p["shaft_distance"] / 2
    return [(x, y) for x in (-a, a) for y in (-b, b)]


def holder_holes():
    """Two M4 screws of the nut bracket: distance from the carriage centre in x, positions in y."""
    return -HOLDER_L / 2 + 8, (-HOLDER_B / 2 + 8, HOLDER_B / 2 - 8)


def carriage_plate(p):
    l, xs = data("K12"), lengthwise(p)["carriage"]
    z = axes(p)[1] + l["axis_height_mm"]
    plate = Pos(xs, 0, z) * Box(p["carriage_l"], p["shaft_distance"] + l["width_y_mm"], p["plate_d"], align=BOTTOM)
    top = z + p["plate_d"] + 1
    for x, y in storage_places(p):
        for dx in (-l["hole_spacing_lengthwise_mm"] / 2, l["hole_spacing_lengthwise_mm"] / 2):
            for dy in (-l["hole_spacing_crosswise_mm"] / 2, l["hole_spacing_crosswise_mm"] / 2):
                plate -= vertical(xs + x + dx, y + dy, PASS_NO[l["screw_mm"]], z - 1, top)
    xh, ys = holder_holes()
    for y in ys:
        plate -= vertical(xs + xh, y, PASS_NO[4], z - 1, top)
    for x in (-20, 20):   # four M5 threads for the load
        for y in (-22, 22):
            plate -= vertical(xs + x, y, CORE_HOLE[5], z - 1, top)
    return plate


def holder_sheet_metal(p):
    """Angle below the carriage. The hole pattern comes from the data of the nut."""
    axis, spigot, a, r = holder_mass()
    m = data("K13")
    xh, ys = holder_holes()
    return BentPart(HOLDER_B, HOLDER_L, HOLDER_T, flanges={"top": math.ceil(axis + r + 2 * HOLDER_T)},
                    holes=[(y + HOLDER_B / 2, xh + HOLDER_L / 2, PASS_NO[4]) for y in ys],
                    flange_holes=[("top", HOLDER_B / 2, axis, spigot)]
                    + [("top", HOLDER_B / 2 + dy, axis + dz, m["hole_d_mm"]) for dy in (-a, a) for dz in (-a, a)])


def holder_position(p):
    """The base rests against the carriage plate from below, the flange hangs down."""
    z = axes(p)[1] + data("K12")["axis_height_mm"]
    return Plane(origin=(lengthwise(p)["carriage"] - HOLDER_L / 2, -HOLDER_B / 2, z), x_dir=(0, 1, 0), z_dir=(0, 0, -1)).location


def nut_position(p):
    """x of the face against which the nut rests."""
    return lengthwise(p)["carriage"] + HOLDER_L / 2


# ---------------------------------------------------------------- Final assembly
def build(p):
    x, (za, zw), wb = lengthwise(p), axes(p), p["shaft_distance"] / 2
    t = p["plate_d"]
    shaft = x["plate2"] - x["inner1"]
    s0, s1 = x["lead_screw"]
    return {
        "K01": base_plate(p),
        "K02": motor_plate(p),
        "K03": [bearing_plate(p, x["plate1"]), bearing_plate(p, x["plate2"])],
        "K04": carriage_plate(p),
        "K05": holder_position(p) * holder_sheet_metal(p).part(),
        "K06": [crosswise(x["inner1"] + shaft / 2, y, zw, SHAFT_D, shaft) for y in (-wb, wb)],
        "K07": crosswise((s0 + s1) / 2, 0, za, data("K13")["screw_thread_d_mm"], s1 - s0),
        "K08": to_plus_x(0, 0, za, load("K08")),
        "K09": to_plus_x(x["coupling"], 0, za, load("K09")),
        "K10": [to_minus_x(x["plate1"], 0, za, load("K10")), to_plus_x(x["plate2"] + t, 0, za, load("K10"))],
        "K11": [to_plus_x(x["inner1"], y, zw, load("K11")) for y in (-wb, wb)] + [to_minus_x(x["plate2"], y, zw, load("K11")) for y in (-wb, wb)],
        "K12": [Pos(x["carriage"] + a, y, zw) * load("K12") for a, y in storage_places(p)],
        "K13": to_minus_x(nut_position(p), 0, za, load("K13")),
    }


def sheet_parts(p):
    return {"K05": holder_sheet_metal(p)}


# ---------------------------------------------------------------- Verifications
def hole_axes(part, diameter, axis):
    """Axis positions of all round faces with this diameter, as points across the axis."""
    out = []
    for f in part.faces():
        if f.geom_type.name == "CYLINDER" and abs(2 * f.radius - diameter) < 0.05:
            a = f.axis_of_rotation
            if abs(tuple(a.direction)["XYZ".index(axis)]) > 0.999:
                out.append(tuple(w for c, w in zip("XYZ", tuple(a.position)) if c != axis))
    return out


def hole_offset(purchased_part, d_buy, made_part, d_own, axis):
    """Largest distance between a hole in the uploaded STEP and the nearest hole in the made part."""
    here, there = hole_axes(purchased_part, d_buy, axis), hole_axes(made_part, d_own, axis)
    if not here or not there:
        raise ValueError("Screw holes not found on the model")
    return max(min(math.dist(a, b) for b in there) for a in here)


def diameter_onto_axis(part, y, z, x1, x2):
    """Diameters of all round faces on the lead screw axis whose centre lies between x1 and x2."""
    return [2 * f.radius for f in part.faces() if f.geom_type.name == "CYLINDER" and abs(f.axis_of_rotation.direction.X) > 0.999
            and math.dist((f.axis_of_rotation.position.Y, f.axis_of_rotation.position.Z), (y, z)) < 0.05 and x1 <= f.center().X <= x2]


def metrics(p, parts):
    motor, coupl, bearing, support_block, linear, nut = (data(k) for k in ("K08", "K09", "K10", "K11", "K12", "K13"))
    box = {k: [t.bounding_box() for t in v] for k, v in parts.items()}
    za, zw = axes(p)

    # Do the hole patterns of the made parts match the uploaded models?
    offset_ = [hole_offset(parts["K08"][0], motor["hole_d_mm"], parts["K02"][0], PASS_NO[motor["screw_mm"]], "X"),
               hole_offset(parts["K13"][0], nut["hole_d_mm"], parts["K05"][0], nut["hole_d_mm"], "X")]
    offset_ += [hole_offset(t, bearing["hole_d_mm"], parts["K03"][i], CORE_HOLE[bearing["screw_mm"]], "X") for i, t in enumerate(parts["K10"])]
    offset_ += [hole_offset(t, support_block["hole_d_mm"], parts["K03"][i // 2], CORE_HOLE[support_block["screw_mm"]], "X") for i, t in enumerate(parts["K11"])]
    offset_ += [hole_offset(t, linear["hole_d_mm"], parts["K04"][0], PASS_NO[linear["screw_mm"]], "Z") for t in parts["K12"]]

    # Coupling: bore against shaft, both measured on the STEP models
    k, m, s = box["K09"][0], box["K08"][0], box["K07"][0]
    centre = (k.min.X + k.max.X) / 2
    shaft = min(diameter_onto_axis(parts["K08"][0], 0, za, 0, m.max.X))
    lead_screw = min(diameter_onto_axis(parts["K07"][0], 0, za, s.min.X, s.max.X))
    left = min(diameter_onto_axis(parts["K09"][0], 0, za, k.min.X, centre))
    right = min(diameter_onto_axis(parts["K09"][0], 0, za, centre, k.max.X))

    # End positions: free travel between the shaft supports
    carriage = box["K04"][0]
    free = min(b.min.X for b in box["K11"][2:]) - max(b.max.X for b in box["K11"][:2]) - carriage.size.X

    # Drive: force from feed, acceleration and friction, torque through the efficiency of the trapezoidal thread
    rho = {"K04": 2700, "K05": 7850}
    moved = p["last_kg"] + sum(parts[c][0].volume * 1e-9 * r for c, r in rho.items()) + 4 * 0.05   # four linear bearings of 50 g each
    force = p["feed_force"] + moved * (ACCELERATION + ROLLING_FRICTION * GROUND)
    flank = nut["screw_thread_d_mm"] - nut["thread_pitch_mm"] / 2
    lead = math.atan(nut["lead_mm"] / (math.pi * flank))
    friction_angle = math.atan(FRICTION / math.cos(math.radians(15)))
    efficiency = math.tan(lead) / math.tan(lead + friction_angle)
    moment = force * nut["lead_mm"] / 1000 / (2 * math.pi * efficiency)

    # Guide: load in the centre, two bearing forces per shaft at the distance of the linear bearings, shaft ends calculated as hinged (on the safe side)
    je_bearing = moved * GROUND / 4
    length = box["K06"][0].size.X
    bearing_span = 2 * storage_places(p)[-1][0]
    b = (length - bearing_span) / 2
    inertia_value = math.pi * SHAFT_D ** 4 / 64
    deflection = je_bearing * b * (3 * length ** 2 - 4 * b ** 2) / (24 * STEEL_E * inertia_value)
    # Feed acts below the load plane and tilts the carriage: force couple on two bearings each
    lever = carriage.max.Z - za
    tipping = p["feed_force"] * lever / bearing_span / 2

    # Critical speed of the lead screw, both ends hinged: n = 12.1 * d / L² * 1e7 (d, L in mm)
    span_width = box["K10"][1].min.X - box["K10"][0].max.X
    n_critical = 12.1 * LEAD_SCREW_CORE / span_width ** 2 * 1e7
    shafts, plates, supports, nut_, screw = (box[k] for k in ("K06", "K03", "K11", "K13", "K07"))
    centre = lambda b: ((b[0].min.Y + b[0].max.Y) / 2, (b[0].min.Z + b[0].max.Z) / 2)  # noqa: E731
    return {
        "shaft_spacing": abs((shafts[1].min.Y + shafts[1].max.Y) - (shafts[0].min.Y + shafts[0].max.Y)) / 2,
        "bearing_plate_gap": plates[1].min.X - plates[0].max.X,
        "travel_space": min(b.min.X for b in supports[2:]) - max(b.max.X for b in supports[:2]),
        "plate_thickness": max([q.size.X for q in box["K02"] + plates], key=lambda x: abs(x - p["plate_d"])),
        "screw_nut_offset": math.dist(centre(nut_), centre(screw)),
        "stroke_mm": free - 2 * END_POSITION,
        "end_reserve_mm": min(carriage.min.X - max(q.max.X for q in box["K11"][:2]), min(q.min.X for q in box["K11"][2:]) - carriage.max.X),
        "hole_offset_max_mm": round(max(offset_), 4),
        "shaft_fit_mm": round(abs(shaft - left) + abs(lead_screw - right), 3),
        "coupling_engagement_mm": min(m.max.X - k.min.X, k.max.X - s.min.X),
        "ground_clearance_mm": min(q.min.Z for q in box["K08"] + box["K10"] + box["K13"]),
        "calc_motor_reserve": motor["holding_torque_nm"] * USABLE_ / moment,
        "calc_shaft_deflection_mm": deflection,
        "calc_linear_bearing_safety": linear["load_rating_stat_n"] / (je_bearing + tipping),
        "calc_speed_reserve": 0.8 * n_critical / (SPEED / nut["lead_mm"] * 60),
    }


def fem(p, parts):
    axis = holder_mass()[0]
    x = nut_position(p)
    za, zw = axes(p)
    top = za + axis
    r = data("K13")["flange_d_mm"] / 2 + 0.5
    return [{"name": "holder", "title": "Nut bracket under feed force", "mesh": 4,
             "solid": [{"form": parts["K05"][0], "e": 210000, "nu": 0.3, "yield_strength": 235}],
             "fixed": [{"box": [x - 100, -100, top - 0.2, x + 100, 100, top + 0.2], "axes": "xyz"}],
             "last": [{"box": [x - 0.2, -r, za - r, x + 0.2, r, za + r], "force": [-p["feed_force"], 0, 0]}],
             "assumption": "Support fully fixed to the carriage, force even under the nut flange. Yield strength 235 MPa for S235JR."}]


def motion(p, parts):
    start = p["stroke"] * p["pose"] / 100
    xs, (za, zw) = lengthwise(p)["carriage"], axes(p)
    thrust, damping = 8, 40                       # N and Ns/m, 200 mm/s in equilibrium
    speed_max = thrust / damping * 1000
    apply = start / speed_max + 0.4                    # first back to the motor side, then over the full stroke
    return [{"name": "trip", "title": "Carriage over the full stroke", "elapsed": round(apply + p["stroke"] / speed_max + 0.4, 2), "step": 0.001,
             "solid": [{"name": "carriage", "parts": ["K04.1", "K05.1", "K12.1", "K12.2", "K12.3", "K12.4", "K13.1"],
                          "pivots": [{"kind": "thrust", "axis": [1, 0, 0], "point": [xs, 0, zw], "limits": [-start, p["stroke"] - start], "damping": damping}]}],
             "forces": [{"solid": "carriage", "point": [xs, 0, za], "force": [-thrust, 0, 0], "end": apply},
                         {"solid": "carriage", "point": [xs, 0, za], "force": [thrust, 0, 0], "start": apply}],
             "assumption": "8 N of thrust and 40 Ns/m of damping instead of the lead screw, first to the motor side, then to the other end position. Only the travel is checked."}]


# ---------------------------------------------------------------- Drawing
def drawing_dims(p):
    """Height of the lead screw axis above the base plate."""
    x, za = lengthwise(p), axes(p)[0]
    return {"": [{"view": "in_front", "start": [x["finish"], 0, 0], "end": [x["finish"], 0, za], "direction": "v", "distance": 18}]}
