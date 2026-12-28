"""Spirulina system for the garden: frame, culture tank, paddle wheel, hinged hood, harvest station.

Origin: on the ground below the tank centre.
Axes:     x lengthwise, y across to the back towards the hinges, z upwards. Operating side at -y. Everything in mm.
Installed position: hood closed.

Assumptions
- Purchased parts (motor, pump, fan, gas spring, hinge, foot, valve, box) are placeholders with bounding dimensions.
- Water, screws, cables and sealing tape are not modelled. The tubes get no holes, they are drilled by hand
  during assembly, the hole patterns of the sheets serve as a template.
- Also drilled together during assembly are hood angles, gable flanges and multiwall sheets, the lugs of the
  hinges and the bearing blocks. Hole patterns of motor and fan are missing until the data sheets of the purchased parts are available.
- sheet_metal_rule_violations only checks the parts from sheet_parts(), not the separate bodies named below.
- All sheets with a rectangular blank and bends to one side are built as BentPart. Not possible that way
  and therefore separate bodies: tank (rim bent outwards), motor bracket (Z shape), gable and rib (slanted
  top edge), lower front hood angle (notch through both legs). Gable and rib have sharp edges.
- The upper hood angles are bent to 90 degrees. Sealing tape fills the wedge to the sloping roof sheet.
- The paddles have a chamfer at the outer corners so that the hood opens past the wheel in every wheel position.
"""
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt, tan

from build123d import *
from sheet_metal import BentPart

# --- Fixed dimensions from spec.json / analysis.md (not parameters) ------------------------------------------------
TANK_B, TANK_T, SHEET_METAL = 1030, 200, 1.5      # Inner width, inner depth, sheet thickness
MARGIN = 25                                       # Rim flange, measured from the inner wall
TUBE = 50                                       # Square tube outside
FOOT_H = 40                                     # Height of the adjustable foot below the leg
SUPPORT = 3                                     # EPDM under the tank and under the hood
N_CROSSWISE = 7                                      # Cross member
PROP_Y = 520                                 # Position of the leg and side rail axes
FRAME_Y = PROP_Y + TUBE / 2                 # Outside of the frame, 545
THICK = 3                                        # Thickness of the holding parts
BAFFLE_H, BAFFLE_FOOT = 195, 30
WHEEL_X, WHEEL_Y, GROUND_GAP = -450, -258, 20
PADDLE_B, PADDLE_H = 460, 130
PADDLE_CORNER_AXIAL, PADDLE_CORNER_RADIAL = 12, 40   # Clearance to the hood angle swinging open
SHAFT_D, SHAFT_Y1, SHAFT_Y2 = 20, 12, -575
MOTOR_PLATE_Y = -606                            # Back of the 3 mm motor plate, it lies at y = -609 to -606
HOOD_Y = 530                                   # Outside of the hood angles
ANGLE, ANGLE_FRONT = 25, 70
PC = 10                                         # Multiwall sheet
PANEL_JOINT = 3                                       # Joint of the sheets at x = 0
AXIS_Y, AXIS_OVER_MARGIN = 556, 7.5            # Pivot axis of the hood
RECESS_B = 70
HARVEST_X, HARVEST_Y = 550, -560                    # Centre and back of the harvest tray
HARVEST_OVER_MARGIN, HARVEST_WALL = 45.5, 110
GAP = 20                                      # Overflow gap around the sieve frames
FRAME_H, LIP = 40, 30
STRIP = 15
PIPE_LINE_UNDER_MARGIN = 25.5                       # Axis of both lines, z = 879
PUMP_X, PUMP_Y = 900, -440
SPRING_X_AIR = 18                               # Spring axis in front of the gable
RHO_1_4404 = 8000


class Positions:
    """All derived positions in one place."""

    def __init__(self, p):
        self.L = p["tank_length"]
        self.w = p["profile_wall"]
        self.R = p["wheel_diameter"] / 2
        self.frame_x = self.L / 2 + MARGIN                   # End face of the frame, 1245
        self.prop_x = self.frame_x - TUBE / 2           # 1220
        self.z_lengthwise = FOOT_H + p["prop_length"]        # Underside of side rail, 600
        self.z_crosswise = self.z_lengthwise + TUBE                  # 650
        self.z_support = self.z_crosswise + TUBE                 # 700
        self.z_tank = self.z_support + SUPPORT            # 703
        self.z_base = self.z_tank + SHEET_METAL                # 704,5
        self.z_margin = self.z_base + TANK_T               # 904,5
        self.z_axis = self.z_base + GROUND_GAP + self.R    # Wheel axis, 924.5
        self.z_hood = self.z_margin + SUPPORT                # Lower edge of hood, 907.5
        self.hood_x = self.L / 2 + 20                      # Outside of gable, 1240
        self.tan = tan(radians(p["hood_slope"]))
        self.z_front = self.z_hood + p["hood_height_front"]  # Roof line at the front edge y = -530
        self.recess_h = GROUND_GAP + self.R - 170        # nominal 50
        self.z_turn = self.z_margin + AXIS_OVER_MARGIN        # 912
        self.z_pipe_line = self.z_margin - PIPE_LINE_UNDER_MARGIN
        self.z_harvest = self.z_margin + HARVEST_OVER_MARGIN       # 950
        self.el, self.et = p["harvest_length"], p["harvest_depth"]
        self.crosswise_x = [-self.prop_x + i * 2 * self.prop_x / (N_CROSSWISE - 1) for i in range(N_CROSSWISE)]

    def roof(self, y):
        """Height of the roof line (underside of roof sheet) at y."""
        return self.z_front + (y + HOOD_Y) * self.tan


# --- Helpers ------------------------------------------------------------------------------------------------------
def cuboid(x1, x2, y1, y2, z1, z2):
    return Pos((x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2) * Box(abs(x2 - x1), abs(y2 - y1), abs(z2 - z1))


def stab(a, b, d):
    """Cylinder with diameter d from point a to b."""
    a, b = Vector(*a), Vector(*b)
    r = b - a
    return Plane(origin=(a + b) / 2, z_dir=r).location * Cylinder(d / 2, r.length)


def put(part, origin, xd, zd):
    """Places a part with its x axis on xd and its z axis on zd."""
    return Plane(origin=origin, x_dir=xd, z_dir=zd).location * part


def prism_x(points, x1, x2):
    """Polygon from (y, z) points, extruded from x1 to x2."""
    area = Plane.YZ.location * make_face(Polyline(*points, close=True))
    return Pos(min(x1, x2), 0, 0) * extrude(area, amount=abs(x2 - x1), dir=(1, 0, 0))


def prism_y(points, y1, y2):
    """Polygon from (x, z) points, extruded from y1 to y2."""
    # Plane.XZ has the normal -y, its local axes are x and z
    area = Plane.XZ.location * make_face(Polyline(*points, close=True))
    return Pos(0, min(y1, y2), 0) * extrude(area, amount=abs(y2 - y1), dir=(0, 1, 0))


def hose(points, da, di):
    """Tube along a polyline, corners as spheres."""
    def strand(d, allowance):
        pnt = [Vector(*q) for q in points]
        pnt[0] = pnt[0] + (pnt[0] - pnt[1]).normalized() * allowance
        pnt[-1] = pnt[-1] + (pnt[-1] - pnt[-2]).normalized() * allowance
        k = stab(pnt[0], pnt[1], d)
        for a, b in zip(pnt[1:-1], pnt[2:]):
            k += Pos(*a) * Sphere(d / 2)
            k += stab(a, b, d)
        return k
    return strand(da, 0) - strand(di, 1)


def edges_x(part, places):
    """Edges parallel to x whose centre lies on one of the (y, z) places."""
    return [k for k in part.edges().filter_by(Axis.X)
            if any(abs(k.center().Y - y) < 0.01 and abs(k.center().Z - z) < 0.01 for y, z in places)]


# --- Frame --------------------------------------------------------------------------------------------------------
def tube(length, axis, w):
    """Square tube, centred on the origin. Corner radii neglected."""
    i = TUBE - 2 * w
    if axis == "x":
        return Box(length, TUBE, TUBE) - Box(length + 2, i, i)
    if axis == "y":
        return Box(TUBE, length, TUBE) - Box(i, length + 2, i)
    return Box(TUBE, TUBE, length) - Box(i, i, length + 2)


def adjustable_foot(w):
    """Plate, spindle M16, head plate and insert plug. Purchased part, placeholder.

    The plate has a diameter of 50 instead of 60 mm (analysis.md) so that it does not protrude beyond the leg. Otherwise the
    anchor lug would need a cut-out through its bend edge, which violates the sheet metal rules.
    """
    disc_plate, lashing, head = 5, 10, 5
    plug = TUBE - 2 * w - 0.4        # Clearance in the tube
    k = Pos(0, 0, disc_plate / 2) * Cylinder(TUBE / 2, disc_plate)
    k += Pos(0, 0, lashing / 2) * Cylinder(20, lashing)
    k += Pos(0, 0, FOOT_H / 2) * Cylinder(8, FOOT_H)
    k += cuboid(-TUBE / 2, TUBE / 2, -TUBE / 2, TUBE / 2, FOOT_H - head, FOOT_H)
    k += cuboid(-plug / 2, plug / 2, -plug / 2, plug / 2, FOOT_H - 1, FOOT_H + 20)
    return k


def gusset_plate_lengthwise(g, x, s, drilling=True):
    """Outside on leg and side rail. s = 0 centre, otherwise sign of the corner. Position y = 0 to 3, is moved."""
    z0, z1, z2, r, arm = g.z_lengthwise - 120, g.z_lengthwise, g.z_crosswise, TUBE / 2, 80
    if s == 0:
        pnt = [(-r, z0), (r, z0), (arm, z1), (arm, z2), (-arm, z2), (-arm, z1)]
        hole = [(0, z0 + 25), (0, z1 - 25), (-arm + 20, z1 + 25), (arm - 20, z1 + 25)]
    else:
        long_ = 2 * arm - r
        pnt = [(s * a, b) for a, b in [(r, z0), (r, z2), (-long_, z2), (-long_, z1), (-r, z0)]]
        hole = [(0, z0 + 25), (0, z1 - 25), (-s * (long_ - 20), z1 + 25), (0, z1 + 25)]
    k = prism_y([(x + a, b) for a, b in pnt], 0, THICK)
    if drilling:
        for a, b in hole:
            k -= stab((x + a, -1, b), (x + a, THICK + 1, b), 6.6)    # Clearance hole M6
    return k


def gusset_plate_crosswise(g, s, t, drilling=True):
    """End face x = s*1245: connects corner leg and outer cross member. t = sign of y."""
    z0, z2 = g.z_lengthwise - 120, g.z_support
    pnt = [(FRAME_Y, z0), (FRAME_Y, z2), (FRAME_Y - 150, z2), (FRAME_Y - 150, g.z_crosswise), (FRAME_Y - TUBE, z0)]
    k = prism_x([(t * a, b) for a, b in pnt], s * g.frame_x, s * (g.frame_x + THICK))
    if drilling:
        for a, b in [(PROP_Y, z0 + 25), (PROP_Y, g.z_lengthwise - 25), (PROP_Y, g.z_crosswise + 25),
                     (FRAME_Y - 130, g.z_crosswise + 25)]:
            k -= stab((s * (g.frame_x - 1), t * a, b), (s * (g.frame_x + THICK + 1), t * a, b), 6.6)
    return k


def bl_mounting_bracket():
    return BentPart(40, 40, THICK, flanges={"left": 40}, holes=[(25, 20, 6.6)],
                    flange_holes=[("left", 20, 25, 6.6)])


ANCHOR_B = 80


def bl_anchor_lug():
    """Base = foot leg next to the adjustable foot, flange on the inside of the leg."""
    return BentPart(70, ANCHOR_B, THICK, flanges={"left": 100}, holes=[(45, ANCHOR_B / 2, 11)],
                    flange_holes=[("left", 25, 70, 6.6), ("left", ANCHOR_B - 25, 70, 6.6)])


def rack(p, g):
    w, k = g.w, {}
    zl, zq = g.z_lengthwise + TUBE / 2, g.z_crosswise + TUBE / 2
    sx = [-g.prop_x, 0, g.prop_x]
    k["K01"] = [Pos(0, y, zl) * tube(2 * g.frame_x, "x", w) for y in (-PROP_Y, PROP_Y)]
    k["K02"] = [Pos(x, 0, zq) * tube(2 * FRAME_Y, "y", w) for x in g.crosswise_x]
    k["K03"] = [Pos(x, y, FOOT_H + p["prop_length"] / 2) * tube(p["prop_length"], "z", w)
                for y in (-PROP_Y, PROP_Y) for x in sx]
    k["K04"] = [Pos(0, y0, 0) * gusset_plate_lengthwise(g, x, (x > 0) - (x < 0))
                for y0 in (-FRAME_Y - THICK, FRAME_Y) for x in sx]
    k["K05"] = [gusset_plate_crosswise(g, s, t) for s in (-1, 1) for t in (-1, 1)]
    k["K06"] = []
    for x in g.crosswise_x:
        s = 1 if x < 1 else -1              # Angle sits on the inner side of the cross member
        for y in (-PROP_Y, PROP_Y):
            k["K06"].append(put(bl_mounting_bracket().part(), (x + s * TUBE / 2, y - s * 20, g.z_crosswise), (s, 0, 0), (0, 0, 1)))
    k["K07"] = [Pos(x, y, 0) * adjustable_foot(w) for y in (-PROP_Y, PROP_Y) for x in sx]
    k["K08"] = [cuboid(x - TUBE / 2, x + TUBE / 2, -510, 510, g.z_support, g.z_tank) for x in g.crosswise_x]
    k["K51"] = [put(bl_anchor_lug().part(), (s * (g.prop_x - TUBE / 2), y + s * ANCHOR_B / 2, 0), (-s, 0, 0), (0, 0, 1))
                for s in (-1, 1) for y in (-PROP_Y, PROP_Y)]
    return k


# --- Tank ---------------------------------------------------------------------------------------------------------
DRAIN_X, DRAIN_Y = 1015, 400
D_DELIVERY, D_RETURN_LINE = 14, 21.3       # Hose 10x2, pipe 1/2 inch


def tank(g):
    """Bent tray with rim outwards, corners welded watertight."""
    li, bi, t, r = g.L / 2, TANK_B / 2, SHEET_METAL, 1.5
    inner = cuboid(-li, li, -bi, bi, g.z_base, g.z_margin + 5)
    k = cuboid(-li - t, li + t, -bi - t, bi + t, g.z_tank, g.z_margin)
    k += cuboid(-li - MARGIN, li + MARGIN, -bi - MARGIN, bi + MARGIN, g.z_margin - t, g.z_margin)
    k -= inner

    def ring(x, y, z):
        """The four horizontal edges of a rectangle with the half dimensions x, y at height z."""
        return [e for e in k.edges() if abs(e.bounding_box().min.Z - z) < 0.01 and abs(e.bounding_box().max.Z - z) < 0.01
                and ((abs(abs(e.center().Y) - y) < 0.01 and abs(e.center().X) < 1)
                     or (abs(abs(e.center().X) - x) < 0.01 and abs(e.center().Y) < 1))]
    k = fillet(ring(li, bi, g.z_base), r)
    k = fillet(ring(li + t, bi + t, g.z_tank), r + t)
    k = fillet(ring(li, bi, g.z_margin), r + t)
    k = fillet(ring(li + t, bi + t, g.z_margin - t), r)
    k -= stab((DRAIN_X, DRAIN_Y, g.z_tank - 5), (DRAIN_X, DRAIN_Y, g.z_base + 5), 28)
    for x, d in ((PUMP_X, D_DELIVERY + 0.7), (HARVEST_X, D_RETURN_LINE + 0.7)):
        k -= stab((x, -bi - 10, g.z_pipe_line), (x, -bi + 10, g.z_pipe_line), d)
    return k


def bl_baffle(g):
    return BentPart(g.L - TANK_B, BAFFLE_H, SHEET_METAL, flanges={"bottom": BAFFLE_FOOT})


def drain_valve(g):
    x, y, z = DRAIN_X, DRAIN_Y, g.z_tank
    k = stab((x, y, g.z_base), (x, y, g.z_base + 2.5), 50)            # Collar inside
    k += stab((x, y, z - 70), (x, y, g.z_base + 1), 27)
    k += stab((x, y, z - 12), (x, y, z), 45)                            # Nut below the bottom
    k += cuboid(x - 25, x + 25, y - 20, y + 20, z - 62, z - 22)
    k += cuboid(x - 5, x + 60, y - 28, y - 18, z - 48, z - 36)          # Lever
    return k - stab((x, y, z - 75), (x, y, z + 10), 20)


def tank_parts(g):
    return {"K09": [tank(g)],
            "K10": [put(bl_baffle(g).part(), ((g.L - TANK_B) / 2, -SHEET_METAL / 2, g.z_base), (-1, 0, 0), (0, 1, 0))],
            "K11": [drain_valve(g)]}


# --- Circulation --------------------------------------------------------------------------------------------------
def paddle_tip(g):
    """Radial end of the paddle so that its corner lies exactly on the outer diameter."""
    return sqrt(g.R ** 2 - SHEET_METAL ** 2)


def paddle(g):
    """Paddle vertically upwards, axis y through the origin."""
    b, za = PADDLE_B / 2, paddle_tip(g)
    zi, zk, bk = za - PADDLE_H, za - PADDLE_CORNER_RADIAL, b - PADDLE_CORNER_AXIAL
    return prism_x([(-b, zi), (b, zi), (b, zk), (bk, za), (-bk, za), (-b, zk)], 0, SHEET_METAL)


def wheel_spider(g, n):
    """Laser-cut spider, 3 mm, with welded stroke. The paddles rest sideways against the arms."""
    k = stab((0, -THICK / 2, 0), (0, THICK / 2, 0), 60)
    for i in range(n):
        k += Rot(0, angle(i, n), 0) * cuboid(-30, 0, -THICK / 2, THICK / 2, 0, paddle_tip(g) - 10)
    k += stab((0, -10, 0), (0, 10, 0), 34)
    # A set screw M6 in the stroke clamps the shaft, not modelled
    return k - stab((0, -15, 0), (0, 15, 0), SHAFT_D + 0.05)


def angle(i, n):
    """Paddle position as installed. The first paddle lies horizontal."""
    return 90 + i * 360 / n


def motor_bracket(g):
    """Z sheet: at the bottom on the side rail, at the top the motor plate."""
    z0, zs, z1, b = g.z_lengthwise + 3, g.z_margin - 84.5, g.z_axis + 40, 60
    ya, yi = -FRAME_Y, MOTOR_PLATE_Y
    k = cuboid(WHEEL_X - b, WHEEL_X + b, ya - THICK, ya, z0, zs + THICK)
    k += cuboid(WHEEL_X - b, WHEEL_X + b, yi - THICK, ya, zs, zs + THICK)
    k += cuboid(WHEEL_X - b, WHEEL_X + b, yi - THICK, yi, zs, z1)
    k = fillet(edges_x(k, [(ya - THICK, zs), (yi, zs + THICK)]), THICK)               # Inner radii
    k = fillet(edges_x(k, [(ya, zs + THICK), (yi - THICK, zs)]), 2 * THICK)           # Outer radii
    k -= stab((WHEEL_X, yi - 10, g.z_axis), (WHEEL_X, yi + 10, g.z_axis), 12)         # Motor shaft
    for x in (-40, 40):
        k -= stab((WHEEL_X + x, ya - 10, g.z_lengthwise + TUBE / 2), (WHEEL_X + x, ya + 10, g.z_lengthwise + TUBE / 2), 6.6)
    # Mating holes of the cover. The hole pattern of the motor comes with the data sheet.
    margin, deep, d = COVER_HOLE
    for x in (-COVER_B / 2 + margin, COVER_B / 2 - margin):
        k -= stab((WHEEL_X + x, yi - 10, z1 - deep), (WHEEL_X + x, yi + 10, z1 - deep), d)
    return k


COVER_B = 80
COVER_HOLE = 15, 13, 4.5       # Distance from the edge, distance from the top, clearance hole M4


def bl_cover(g):
    """Cover over coupling and shaft, third flange for screwing to the motor plate.

    The sides reach down to 5 mm above the Z sheet so that nobody can touch the rotating coupling from below.
    """
    side = (g.z_axis + 40) - (g.z_margin - 84.5 + THICK) - 5
    margin, deep, d = COVER_HOLE
    return BentPart(COVER_B, -548 - MOTOR_PLATE_Y, SHEET_METAL, flanges={"left": side, "right": side, "top": 20},
                    flange_holes=[("top", margin, deep, d), ("top", COVER_B - margin, deep, d)])


def circulation(p, g):
    n, za = int(round(p["paddle_count"])), g.z_axis
    k = {}
    k["K12"] = [stab((WHEEL_X, SHAFT_Y2, za), (WHEEL_X, SHAFT_Y1, za), SHAFT_D)]
    k["K13"] = [Pos(WHEEL_X, WHEEL_Y + dy, za) * wheel_spider(g, n) for dy in (-150, 150)]
    k["K14"] = [Pos(WHEEL_X, WHEEL_Y, za) * Rot(0, angle(i, n), 0) * paddle(g) for i in range(n)]
    # Bearing blocks with 0.5 mm running clearance, top 3 mm below the hood recess
    top = g.z_hood + g.recess_h - 3
    bore = stab((WHEEL_X, -600, za), (WHEEL_X, SHAFT_Y1 + 0.5, za), SHAFT_D + 0.5)
    k["K15"] = [cuboid(WHEEL_X - 30, WHEEL_X + 30, -TANK_B / 2 - MARGIN, -506, g.z_margin, top) - bore]
    z_guide = g.z_base + BAFFLE_H
    k["K16"] = [cuboid(WHEEL_X - 30, WHEEL_X + 30, -18, 18, z_guide - 20, top)
                - cuboid(WHEEL_X - 40, WHEEL_X + 40, -1.25, 1.25, z_guide - 30, z_guide) - bore]
    coupling = stab((WHEEL_X, -600, za), (WHEEL_X, -556, za), 32)
    coupling -= stab((WHEEL_X, SHAFT_Y2, za), (WHEEL_X, -550, za), SHAFT_D)
    k["K17"] = [coupling - stab((WHEEL_X, -605, za), (WHEEL_X, SHAFT_Y2 + 1, za), 10)]
    ym = MOTOR_PLATE_Y - THICK
    k["K18"] = [stab((WHEEL_X, ym - 40, za), (WHEEL_X, ym, za), 60) + stab((WHEEL_X, ym - 120, za), (WHEEL_X, ym - 39, za), 52)
                + stab((WHEEL_X, ym - 1, za), (WHEEL_X, -580, za), 10)]
    k["K19"] = [motor_bracket(g)]
    zk = g.z_lengthwise - 270
    k["K20"] = [cuboid(-70, 70, -FRAME_Y - 90, -FRAME_Y, zk, zk + 140)]      # at the front on the middle leg
    k["K50"] = [put(bl_cover(g).part(), (WHEEL_X - COVER_B / 2, -548, za + 40), (1, 0, 0), (0, 0, -1))]
    return k


# --- Hood ---------------------------------------------------------------------------------------------------------
SUPPLY_AIR = (-300, 100, 42.5, 162.5)       # y1, y2 and height above the lower edge of the hood, z = 950 to 1070
VENT_FAN_Y, VENT_FAN_H = -50, 242.5       # Centre, z = 1150
BRACKET_B, BRACKET_T, BRACKET_FL = 40, 2, 21


def hood_frame(g, x, flange, bottom=True):
    """Sheet across the hood with bends towards +x (flange > 0) or -x. It rests against the longitudinal angles on the inside."""
    t, s = SHEET_METAL, 1 if flange > 0 else -1
    ya, yf = HOOD_Y - t, HOOD_Y - ANGLE - 0.5        # touching the angle / next to the leg of the angle
    zu, zo, zh = g.z_hood, g.z_front - t, g.roof(HOOD_Y - ANGLE) - t
    c = 2                                               # Corner chamfer, keeps the inner radii of the angles clear
    pnt = [(-ya, zu + t + c), (-ya + c, zu + t), (-yf, zu + t), (-yf, zu), (yf, zu), (yf, zu + t), (ya - c, zu + t),
           (ya, zu + t + c), (ya, zh - c), (ya - c, zh), (yf, zh), (yf, g.roof(yf)), (-yf, g.roof(-yf)), (-yf, zo),
           (-ya + c, zo), (-ya, zo - c)]
    k = prism_x(pnt, x, x + s * t)
    k += cuboid(x, x + flange, -ya, -ya + t, zu + 5, zo - 2)                       # front
    k += cuboid(x, x + flange, ya - t, ya, zu + 5, zh - 2)                         # rear
    dz = t / cos(atan2(g.tan, 1))
    k += prism_x([(-yf, g.roof(-yf)), (yf, g.roof(yf)), (yf, g.roof(yf) - dz), (-yf, g.roof(-yf) - dz)], x, x + flange)
    if bottom:
        k += cuboid(x, x + flange, -yf, yf, zu, zu + t)
    return k


D_SPRING_PIN = 8


def gable_hole(g, s, y, z, d):
    """Drilling tool through the gable sheet on side s."""
    return stab((s * g.hood_x - 5, y, z), (s * g.hood_x + 5, y, z), d)


def cover_holes(g):
    """Two M5 screws of the ventilation cover, (y, z)."""
    y1, y2, h1, h2 = SUPPLY_AIR
    return [(y1 - 10, g.z_hood + h1 - 10), (y2 + 10, g.z_hood + h2 + 10)]


def gable_left(g):
    y1, y2, h1, h2 = SUPPLY_AIR
    k = hood_frame(g, -g.hood_x, 20) - cuboid(-g.hood_x - 5, -g.hood_x + 5, y1, y2, g.z_hood + h1, g.z_hood + h2)
    for y, z in cover_holes(g):
        k -= gable_hole(g, -1, y, z, 5.5)
    return k - gable_hole(g, -1, *spring_points(g)[1], D_SPRING_PIN + 0.5)


def gable_right(g):
    zm = g.z_hood + VENT_FAN_H
    k = hood_frame(g, g.hood_x, -20) - cuboid(g.hood_x - 5, g.hood_x + 5, VENT_FAN_Y - 55, VENT_FAN_Y + 55, zm - 55, zm + 55)
    return k - gable_hole(g, 1, *spring_points(g)[1], D_SPRING_PIN + 0.5)


def middle_rib(g):
    """Portal frame without lower strut so that the tank stays freely accessible. Flange 40 mm for the sheet joint."""
    yi = HOOD_Y - SHEET_METAL - 40
    free = prism_x([(-yi, g.z_hood - 10), (yi, g.z_hood - 10), (yi, g.roof(yi) - 45), (-yi, g.roof(-yi) - 45)], -50, 50)
    return hood_frame(g, -20, 40, bottom=False) - free


def bl_hood_angle(g, side, h=ANGLE):
    return BentPart(2 * g.hood_x, h, SHEET_METAL, flanges={side: ANGLE})


def recess(g):
    b = RECESS_B / 2
    return cuboid(WHEEL_X - b, WHEEL_X + b, -HOOD_Y - PC - 5, -HOOD_Y + ANGLE + 5, g.z_hood - 5, g.z_hood + g.recess_h)


def hinge_positions(g):
    # middle bracket next to the middle gusset plate
    return [-(g.prop_x - 320), 140, g.prop_x - 320]


def bl_bracket(g):
    """U-bracket: back on the side rail, the two cheeks carry the hinge pin."""
    ha = g.z_turn - g.z_lengthwise
    return BentPart(BRACKET_B, ha + 10, BRACKET_T, flanges={"left": BRACKET_FL, "right": BRACKET_FL},
                    holes=[(BRACKET_B / 2, 14, 6.6), (BRACKET_B / 2, 36, 6.6)],
                    # Hole 5.5 keeps 2 t distance to the bending zone of the cheeks
                    flange_holes=[(s, ha, AXIS_Y - FRAME_Y, D_PEN + 0.5) for s in ("left", "right")])


D_PEN = 5


def hinge(g, x):
    """Two lugs on the back plate, outside next to the cheeks of the bracket, connected by the pin.

    Rotates with the hood. Between the lugs the back of the bracket stays clear.
    """
    y0, z, x1, x2 = HOOD_Y + PC, g.z_turn, BRACKET_B / 2 + 2, BRACKET_B / 2 + 26
    k = stab((x - x2, AXIS_Y, z), (x + x2, AXIS_Y, z), D_PEN)
    for s in (-1, 1):
        a, b = x + s * x1, x + s * x2
        k += cuboid(a, b, y0, y0 + 3, z - 3, z + 33) + cuboid(a, b, y0, AXIS_Y, z - 1.5, z + 1.5)
        k += stab((a, AXIS_Y, z), (b, AXIS_Y, z), 10)
    return k


def spring_points(g):
    """Mounting points (y, z) of the gas spring on the frame and on the closed hood."""
    return (356, g.z_crosswise + TUBE / 2), (141, g.z_hood + 115.5)


def gas_spring(g, s):
    (y1, z1), (y2, z2) = spring_points(g)
    x = s * (g.hood_x + SPRING_X_AIR)
    a, b = Vector(x, y1, z1), Vector(x, y2, z2)
    e = (b - a).normalized()
    k = stab(a, a + e * 60, 10) + stab(a + e * 55, b, 22)           # Piston rod at the bottom, cylinder at the top
    k += stab((x - 8, y1, z1), (x + 8, y1, z1), 20) + stab((x - 8, y2, z2), (x + 8, y2, z2), 20)
    k += stab((s * g.frame_x, y1, z1), (x, y1, z1), 8) + stab((s * g.hood_x, y2, z2), (x, y2, z2), 8)
    return k


def hood(p, g):
    x, zu, t, k = g.hood_x, g.z_hood, SHEET_METAL, {}
    k["K21"], k["K47"], k["K22"] = [gable_left(g)], [gable_right(g)], [middle_rib(g)]
    # K23: bent profile with notch through both legs, therefore not in sheet_parts()
    k["K23"] = [put(bl_hood_angle(g, "bottom", ANGLE_FRONT).part(), (x, -HOOD_Y, zu), (-1, 0, 0), (0, 1, 0)) - recess(g)]
    k["K24"] = [put(bl_hood_angle(g, "bottom").part(), (-x, HOOD_Y, zu), (1, 0, 0), (0, -1, 0))]
    k["K25"] = [put(bl_hood_angle(g, "top").part(), (x, -HOOD_Y, g.z_front - ANGLE), (-1, 0, 0), (0, 1, 0))]
    k["K26"] = [put(bl_hood_angle(g, "top").part(), (-x, HOOD_Y, g.roof(HOOD_Y - ANGLE) - ANGLE), (1, 0, 0), (0, -1, 0))]
    fields = [(-x, -PANEL_JOINT / 2), (PANEL_JOINT / 2, x)]
    a, ue = atan2(g.tan, 1), HOOD_Y + PC + 5                       # 5 mm roof overhang
    n = (-PC * sin(a), PC * cos(a))
    roof = [(-ue, g.roof(-ue)), (ue, g.roof(ue)), (ue + n[0], g.roof(ue) + n[1]), (-ue + n[0], g.roof(-ue) + n[1])]
    k["K27"] = [prism_x(roof, x1, x2) for x1, x2 in fields]
    front = [cuboid(x1, x2, -HOOD_Y - PC, -HOOD_Y, zu, g.roof(-HOOD_Y - PC)) for x1, x2 in fields]
    k["K28"] = [front[0] - recess(g), front[1]]
    k["K29"] = [cuboid(x1, x2, HOOD_Y, HOOD_Y + PC, zu, g.roof(HOOD_Y)) for x1, x2 in fields]
    # Seal on the tank rim, interrupted at the bearing block
    ax, ay, ix, iy = g.frame_x, TANK_B / 2 + MARGIN, g.L / 2 + 3, TANK_B / 2 + 3
    k["K30"] = [cuboid(-ax, ax, -ay, ay, g.z_margin, zu) - cuboid(-ix, ix, -iy, iy, g.z_margin - 5, zu + 5)
                - cuboid(WHEEL_X - RECESS_B / 2, WHEEL_X + RECESS_B / 2, -ay - 5, -iy + 5, g.z_margin - 5, zu + 5)]
    y1, y2, h1, h2 = SUPPLY_AIR
    k["K31"] = [cuboid(-x + t, -x + t + 1, y1 - 10, y2 + 10, zu + h1 - 10, zu + h2 + 10)]
    k["K32"] = [cuboid(-x - t, -x, y1 - 20, y2 + 20, zu + h1 - 20, zu + h2 + 20)
                - stab((-x - 5, y1 - 10, zu + h1 - 10), (-x + 5, y1 - 10, zu + h1 - 10), 5.5)
                - stab((-x - 5, y2 + 10, zu + h2 + 10), (-x + 5, y2 + 10, zu + h2 + 10), 5.5)]
    zm = zu + VENT_FAN_H
    k["K48"] = [cuboid(x - t - 25, x - t, VENT_FAN_Y - 60, VENT_FAN_Y + 60, zm - 60, zm + 60)
                - stab((x - 40, VENT_FAN_Y, zm), (x + 5, VENT_FAN_Y, zm), 112) + stab((x - t - 20, VENT_FAN_Y, zm), (x - t - 5, VENT_FAN_Y, zm), 40)
                + cuboid(x - t - 15, x - t - 10, VENT_FAN_Y - 58, VENT_FAN_Y + 58, zm - 5, zm + 5)]
    k["K49"] = [cuboid(x, x + 1, VENT_FAN_Y - 65, VENT_FAN_Y + 65, zm - 65, zm + 65)]
    k["K33"] = [put(bl_bracket(g).part(), (xs + BRACKET_B / 2, FRAME_Y, g.z_lengthwise), (-1, 0, 0), (0, 1, 0)) for xs in hinge_positions(g)]
    k["K34"] = [hinge(g, xs) for xs in hinge_positions(g)]
    k["K35"] = [gas_spring(g, s) for s in (-1, 1)]
    yv, zg = -HOOD_Y - PC, zu + 35
    handle = cuboid(-60, 60, yv - 35, yv - 25, zg - 5, zg + 5)       # Handle made of flat bar, placeholder
    for xs in (-55, 55):
        handle += cuboid(xs - 5, xs + 5, yv - 30, yv, zg - 5, zg + 5)
    k["K36"] = [handle]
    # Toggle latch on the front panel. Its counterpart is a flat bar down to the side rail so that the lift-off force
    # of the hood goes into the frame and not into the loosely resting tank.
    k["K37"] = [cuboid(xs - 20, xs + 20, yv - 20, yv, g.z_margin - 25, g.z_margin + 45)
                + cuboid(xs - 20, xs + 20, -FRAME_Y - 5, -FRAME_Y, g.z_lengthwise + 5, g.z_margin - 24)
                - stab((xs, -FRAME_Y - 10, g.z_lengthwise + TUBE / 2), (xs, -FRAME_Y + 5, g.z_lengthwise + TUBE / 2), 6.6)
                for xs in (-1000, 1000)]
    return k


# --- Harvest station ------------------------------------------------------------------------------------------------
RETURN_LINE_Y = -640


BRACKET_HOLE = 24                       # Hole distance from the outside of the web of the harvest bracket
BRACKET_FRONT = 10                       # Bracket ends this far behind the front edge of the tray


def brackets_x(g):
    """Outside of the web of both harvest brackets, their 40 mm flange points towards +x."""
    return [HARVEST_X + s * (g.el / 2 - 110) - 20 for s in (-1, 1)]


def tray_screws(g):
    """Distances of the screws from the front edge of the bracket."""
    return [60, -FRAME_Y - (HARVEST_Y - g.et) - BRACKET_FRONT - 60]


def bl_tray(g):
    """Tray with drain and four screw holes to the brackets, screws with sealing washers there."""
    return BentPart(g.el, g.et, SHEET_METAL, flanges={s: HARVEST_WALL for s in ("left", "right", "bottom", "top")},
                    holes=[(g.el / 2, RETURN_LINE_Y - (HARVEST_Y - g.et), D_RETURN_LINE + 0.7)]
                    + [(x + BRACKET_HOLE - (HARVEST_X - g.el / 2), BRACKET_FRONT + y, 6.6) for x in brackets_x(g) for y in tray_screws(g)])


def bl_sieve_frame(g):
    l, b = g.el - 2 * GAP, g.et - 2 * GAP
    return BentPart(l, b, SHEET_METAL, flanges={s: FRAME_H for s in ("left", "right", "bottom", "top")},
                    cutouts=[(LIP, LIP, l - 2 * LIP, b - 2 * LIP)])


BRACKET_ARM, BRACKET_WEB, BRACKET_STRIPS = 60, 100, 30    # Harvest bracket: web widths top, back, front and bottom
# 5 instead of 3 mm (analysis.md): the tilting moment passes off-centre through the bend into the side rail over a height of only 50 mm.
# With 3 mm the FEM only reaches safety 1.3 there.
BRACKET_THICK = 5


def bl_harvest_bracket(g):
    """Rectangular web with closed window, back flange on the side rail, upper flange under the tray."""
    depth = -FRAME_Y - (HARVEST_Y - g.et) - BRACKET_FRONT
    high = g.z_harvest - g.z_lengthwise
    st = BRACKET_STRIPS
    return BentPart(depth, high, BRACKET_THICK, flanges={"right": 40, "top": 40},
                    cutouts=[(st, st, depth - BRACKET_WEB - st, high - BRACKET_ARM - st)],
                    # as far apart on the side rail as sheet edge and tube wall allow
                    flange_holes=[("right", 12, BRACKET_HOLE, 6.6), ("right", TUBE - 12, BRACKET_HOLE, 6.6)]
                    + [("top", y, BRACKET_HOLE, 6.6) for y in tray_screws(g)])


def harvest_station(p, g):
    k, xl, yv, zw = {}, HARVEST_X - g.el / 2, HARVEST_Y - g.et, g.z_harvest
    ex, ez = (1, 0, 0), (0, 0, 1)
    k["K38"] = [put(bl_tray(g).part(), (xl, yv, zw), ex, ez)]
    k["K39"] = [put(bl_harvest_bracket(g).part(), (x, yv + BRACKET_FRONT, g.z_lengthwise), (0, 1, 0), (1, 0, 0)) for x in brackets_x(g)]
    z1 = zw + SHEET_METAL + STRIP
    k["K43"] = [cuboid(HARVEST_X + s * (g.el / 2 - GAP - LIP / 2) - 10, HARVEST_X + s * (g.el / 2 - GAP - LIP / 2) + 10,
                       yv + GAP + 5, HARVEST_Y - GAP - 5, zw + SHEET_METAL, z1) for s in (-1, 1)]
    k["K40"] = [put(bl_sieve_frame(g).part(), (xl + GAP, yv + GAP, z), ex, ez) for z in (z1, z1 + FRAME_H)]
    margin = GAP + 10                                   # Cloth ends before the bend of the frame

    def cloth(z, d):
        return cuboid(xl + margin, xl + g.el - margin, yv + margin, HARVEST_Y - margin, z + SHEET_METAL, z + SHEET_METAL + d)
    k["K41"], k["K42"] = [cloth(z1, 0.3)], [cloth(z1 + FRAME_H, 0.3)]
    k["K44"] = [cuboid(PUMP_X - 30, PUMP_X + 30, PUMP_Y - 30, PUMP_Y + 30, g.z_base, g.z_base + 80)]

    # Lines. Collars on both sides of the tank wall are the fittings.
    ya, yi, zl = -TANK_B / 2 - SHEET_METAL, -TANK_B / 2, g.z_pipe_line
    y_h, z_h, x_e = -590, zw + HARVEST_WALL + 30, HARVEST_X + g.el / 2 - 60
    y_m = HARVEST_Y - g.et / 2                            # Outlet above the centre of the pre-screen

    def lashings(x, d_inner, d_lashing):
        k = stab((x, ya - 12, zl), (x, ya, zl), d_lashing) + stab((x, yi, zl), (x, yi + 8, zl), d_lashing)
        return k - stab((x, ya - 20, zl), (x, yi + 20, zl), d_inner)
    k["K45"] = [hose([(PUMP_X, PUMP_Y, g.z_base + 80), (PUMP_X, PUMP_Y, zl), (PUMP_X, y_h, zl), (PUMP_X, y_h, z_h),
                          (x_e, y_h, z_h), (x_e, y_m, z_h), (x_e, y_m, zw + HARVEST_WALL - 5)], D_DELIVERY, 10) + lashings(PUMP_X, D_DELIVERY - 1, 28)]
    return_line = hose([(HARVEST_X, RETURN_LINE_Y, zw + SHEET_METAL + 3), (HARVEST_X, RETURN_LINE_Y, zl), (HARVEST_X, yi + 20, zl)], D_RETURN_LINE, 16)
    flanges = stab((HARVEST_X, RETURN_LINE_Y, zw - 10), (HARVEST_X, RETURN_LINE_Y, zw), 34)
    flanges += stab((HARVEST_X, RETURN_LINE_Y, zw + SHEET_METAL), (HARVEST_X, RETURN_LINE_Y, zw + SHEET_METAL + 3), 34)
    flanges -= stab((HARVEST_X, RETURN_LINE_Y, zw - 20), (HARVEST_X, RETURN_LINE_Y, zw + 20), D_RETURN_LINE - 1)
    k["K46"] = [return_line + flanges + lashings(HARVEST_X, D_RETURN_LINE - 1, 34)]
    return k


# --- Contract with the app -----------------------------------------------------------------------------------------
def build(p):
    g = Positions(p)
    parts = {}
    for group in (rack(p, g), tank_parts(g), circulation(p, g), hood(p, g), harvest_station(p, g)):
        parts.update(group)
    return {n: parts[n] for n in sorted(parts)}


def sheet_parts(p):
    g = Positions(p)
    return {"K06": bl_mounting_bracket(), "K10": bl_baffle(g), "K24": bl_hood_angle(g, "bottom"), "K25": bl_hood_angle(g, "top"),
            "K26": bl_hood_angle(g, "top"), "K33": bl_bracket(g), "K38": bl_tray(g), "K39": bl_harvest_bracket(g),
            "K40": bl_sieve_frame(g), "K50": bl_cover(g), "K51": bl_anchor_lug()}


def level_faces(part, axis):
    """Flat faces with normal parallel to the axis (0 = x, 1 = y, 2 = z) as (position, sign, area)."""
    out = []
    for f in part.faces().filter_by(GeomType.PLANE):
        n = tuple(f.normal_at())
        if abs(abs(n[axis]) - 1) < 1e-6:
            out.append((tuple(f.center())[axis], 1 if n[axis] > 0 else -1, f))
    return out


def metrics(p: dict, part) -> dict:
    tray = part["K09"][0]
    # Inner walls: the flat faces closest to the centre, bottom: largest face pointing up
    inner = [min(abs(l) for l, _, _ in level_faces(tray, a)) * 2 for a in (0, 1)]
    base = max((e for e in level_faces(tray, 2) if e[1] > 0), key=lambda e: e[2].area)[0]
    margin = tray.bounding_box().max.Z
    # The water is not a body, so the water level can only come from the parameter.
    depth = p["culture_depth"]

    boxes = [t.bounding_box() for listing in part.values() for t in listing]
    length = max(b.max.X for b in boxes) - min(b.min.X for b in boxes)
    width = max(b.max.Y for b in boxes) - min(b.min.Y for b in boxes)

    # Largest opening in the outer face of the left gable
    gable = part["K21"][0]
    outer = min(level_faces(gable, 0), key=lambda e: e[0])[2]
    supply_air = max(abs(Face(w).area) for w in outer.inner_wires())

    # Wheel axis from the shaft, outer radius from the corners of the paddles
    axis = part["K12"][0].bounding_box().center()
    r_wheel = max(hypot(v.X - axis.X, v.Z - axis.Z) for s in part["K14"] for v in s.vertices())

    # Roof pitch from the largest face of the roof sheet
    n = max(part["K27"][0].faces(), key=lambda f: f.area).normal_at()
    return {"water_surface_m2": inner[0] * inner[1] / 1e6,
            "culture_depth_mm": depth,
            "freeboard_mm": margin - base - depth,
            "length_x_mm": length,
            "width_y_mm": width,
            "tank_rim_height_mm": margin,
            "mass_tank_with_baffle_kg": (tray.volume + part["K10"][0].volume) * RHO_1_4404 / 1e9,
            "air_inlet_brutto_mm2": supply_air,
            "paddle_ground_clearance_mm": axis.Z - r_wheel - base,
            "hood_slope_deg": degrees(atan2(abs(n.Y), abs(n.Z)))}


def drawing_dims(p: dict):
    g = Positions(p)
    xr, yv = g.frame_x, -FRAME_Y
    return {"": [
        {"view": "left", "start": [-xr, -540, 0], "end": [-xr, -540, g.z_margin], "direction": "v", "distance": 30},
        {"view": "in_front", "start": [-xr, yv, g.z_hood], "end": [-xr, yv, g.z_front], "direction": "v", "distance": 10},
        {"view": "in_front", "start": [-xr, yv, 0], "end": [-xr, yv, g.z_support], "direction": "v", "distance": 10},
        {"view": "in_front", "start": [-g.prop_x, yv, 0], "end": [0, yv, 0], "direction": "h", "distance": 10},
        {"view": "in_front", "start": [0, yv, 0], "end": [g.prop_x, yv, 0], "direction": "h", "distance": 10}]}


def cross_sections(p):
    g = Positions(p)
    text = f"Square tube {TUBE}x{TUBE}x{g.w:g} EN AW-6060 T66"

    def profile(u, v):
        """Dimensions for the tube with the lower left corner (u, v)."""
        return [{"start": [u, v], "end": [u + TUBE, v], "direction": "h", "distance": 8},
                {"start": [u, v], "end": [u, v + TUBE], "direction": "v", "distance": 8},
                {"start": [u + TUBE - g.w, v + TUBE], "end": [u + TUBE, v + TUBE], "direction": "h", "distance": -8}]
    return {"K01": {"axis": "x", "stock": text, "mass": profile(-FRAME_Y, g.z_lengthwise)},
            "K02": {"axis": "y", "stock": text, "mass": profile(-g.frame_x, g.z_crosswise)},
            "K03": {"axis": "z", "stock": text, "mass": profile(-g.frame_x, -FRAME_Y)}}


def interior_view(p):
    return ["K21.1", "K25.1", "K27.1", "K27.2", "K28.1", "K28.2", "K31.1", "K32.1"]


def detail_section(p):
    """Horizontal section at the height of the wheel axis through front bearing, coupling and cover."""
    g = Positions(p)
    return {"z": g.z_axis, "pane": [WHEEL_X - 100, WHEEL_X + 100, -660, -470],
            "mass": [{"start": [WHEEL_X - RECESS_B / 2, -HOOD_Y], "end": [WHEEL_X + RECESS_B / 2, -HOOD_Y], "direction": "h", "distance": 12},
                      {"start": [WHEEL_X + 30, -TANK_B / 2 - MARGIN], "end": [WHEEL_X + 30, -506], "direction": "v", "distance": 8}]}


def fem(p, part):
    """Tube frame with gusset plates on six firmly supported foot faces."""
    g = Positions(p)
    alu = {"e": 69000, "nu": 0.33, "yield_strength": 160}
    va = {"e": 200000, "nu": 0.3, "yield_strength": 200}
    k = [{"form": t, **alu} for n in ("K01", "K02", "K03") for t in part[n]]
    k += [{"form": t, **va} for t in part["K07"]]
    # Gusset plates without the screw holes, which would only refine the mesh unnecessarily
    k += [{"form": Pos(0, y0, 0) * gusset_plate_lengthwise(g, x, (x > 0) - (x < 0), False), **va}
          for y0 in (-FRAME_Y - THICK, FRAME_Y) for x in (-g.prop_x, 0, g.prop_x)]
    k += [{"form": gusset_plate_crosswise(g, s, t, False), **va} for s in (-1, 1) for t in (-1, 1)]
    large = 2000
    foot = [{"box": [-large, -large, -0.1, large, large, 0.1], "axes": "xyz"}]
    crosswise = [-large, -FRAME_Y - 1, g.z_support - 0.1, large, FRAME_Y + 1, g.z_support + 0.1]
    harvest = [0, -large, g.z_harvest - 0.1, large, -FRAME_Y + 1, g.z_harvest + 0.1]
    mesh = 3 * g.w
    equal = "Parts firmly connected, corner radii of the tubes and brackets neglected. Six foot faces fixed."
    return [{"name": "rack", "title": "Frame with tank full to the brim, 6600 N", "solid": k, "mesh": mesh, "fixed": foot,
             "last": [{"box": crosswise, "force": [0, 0, -6600]}], "assumption": equal},
            {"name": "harvest", "title": "Frame with load on the harvest station, 6000 N and 600 N",
             "solid": k + [{"form": t, **va} for t in part["K39"]], "mesh": mesh, "fixed": foot,
             "last": [{"box": crosswise, "force": [0, 0, -6000]}, {"box": harvest, "force": [0, 0, -600]}],
             "assumption": equal + " The harvest brackets are bonded to the side rail over the full face. The two M6 screws per bracket and the "
                        "lifting of the flange between them are not represented, the real stress there is higher."}]


def motion(p, part):
    g = Positions(p)
    # Paddle wheel: motor characteristic linear from 8 Nm at standstill to 3.2 Nm counter-torque at 25 rpm
    m_max, m_last, omega, lever = 8.0, 3.2, 25 * 2 * pi / 60, 100
    f = m_max / 2 / (lever / 1000)
    wheel = {"name": "wheel", "title": "Paddle wheel at 25 rpm with the hood closed", "elapsed": 3.2, "step": 0.001,
           "solid": [{"name": "paddle_wheel", "parts": ["K12.1", "K13.1", "K13.2", "K17.1"] + [f"K14.{i + 1}" for i in range(len(part["K14"]))],
                        "pivots": [{"kind": "turn", "axis": [0, 1, 0], "point": [WHEEL_X, WHEEL_Y, g.z_axis],
                                     "damping": (m_max - m_last) / omega, "stiffness": 0, "friction": m_last}]}],
           "forces": [{"solid": "paddle_wheel", "point": [WHEEL_X, WHEEL_Y, g.z_axis + s * lever], "force": [s * f, 0, 0], "co_rotating": True}
                       for s in (1, -1)],
           "assumption": "Water resistance as constant friction torque 3.2 Nm, motor with linear characteristic (8 Nm standstill)."}

    # Hood: the force of both gas springs rotates with the hood and has the size and direction of the closed position.
    # The drop of their moment during opening is represented by a torsion spring at the axis. It is calculated from the real spring moment
    # in the open position.
    (yu, zu), (yo, zo) = spring_points(g)
    a, b = (yu - AXIS_Y, zu - g.z_turn), (yo - AXIS_Y, zo - g.z_turn)

    def spring_force(deg):
        """Force (y, z) of both springs on the hood and their opening moment in Nm."""
        w = radians(deg)
        o = (b[0] * cos(w) + b[1] * sin(w), -b[0] * sin(w) + b[1] * cos(w))
        l = hypot(o[0] - a[0], o[1] - a[1])
        n = 2 * 150 * (1 + 0.42 * (700 - l) / 300)
        fy, fz = n * (o[0] - a[0]) / l, n * (o[1] - a[1]) / l
        return fy, fz, (fy * o[1] - fz * o[0]) / 1000
    onto = p["hood_opening"]
    # Brakes gas springs and guiding hand together, chosen so that the hood reaches the stop without a hard impact.
    # After letting go, at most about 47 Nm remain to be held, i.e. less than 50 N at the pull strap (0.98 m lever).
    damping, t_hand = 600, 18.0
    fy, fz, m0 = spring_force(0)
    stiff = (m0 - spring_force(onto)[2]) / radians(onto)
    hood_parts = [f"{n}.{i + 1}" for n in ("K21", "K22", "K23", "K24", "K25", "K26", "K27", "K28", "K29", "K31", "K32", "K34", "K36",
                                            "K47", "K48", "K49") for i in range(len(part[n]))]
    stroke = {"name": "hood", "title": "Hood opens with hand force and gas springs", "elapsed": 32.0, "step": 0.001,
           # Rotation about -x opens: the front edge (-y) rises
           "solid": [{"name": "hood", "parts": hood_parts,
                        "pivots": [{"kind": "turn", "axis": [-1, 0, 0], "point": [0, AXIS_Y, g.z_turn], "limits": [0, onto],
                                     "damping": damping, "stiffness": stiff, "friction": 0}]}],
           "forces": [{"solid": "hood", "point": [0, yo, zo], "force": [0, fy, fz], "co_rotating": True},
                       {"solid": "hood", "point": [0, -HOOD_Y - PC - 35, g.z_hood + 35], "force": [0, 0, 45], "co_rotating": True,
                        "end": t_hand}],
           "assumption": "Two gas springs 150 N, 42 % increase over 300 mm stroke, their moment linear between closed and open. Hand force 45 N at the handle "
                      f"to {t_hand:g} s. Slowly guided opening: damping {damping} Nms/wheel stands for damped gas springs and a hand "
                      "that brakes at the pull strap (assumption). If the hood drops into the stop unbraked, the bearing force is much higher. "
                      "Toggle latches released, gas springs shown in the closed position."}
    return [wheel, stroke]
