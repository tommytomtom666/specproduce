"""Octopus night light with baby monitor - parametric assembly.

Origin: on the shelf below the centre of the head. Z upwards, the face looks towards -y.
Arms at 22.5 deg + k * 45 deg, so one gap points exactly forwards and one exactly backwards.

Every arm narrows behind the body and ends in an upright disc with a spiral on its outer face. The discs lie beside the
arm axis: front and rear arms curl away from the camera and from the charging port.

Assumptions
- Screw shanks are drawn at core diameter, threads are not modelled. Inserts are plain tubes.
- Contact faces on the curved head shell have 0.05 mm of air so that contact is not counted as interference.
- Camera frame (cam_frame): origin at the centre plane x = 0 on the lens front plane, local x = x, local y = "up"
  along the camera board, local z = viewing direction, tilted down by cam_tilt.
  All depths in the camera module are given from the lens front plane, positive outwards.
- The Raspberry Pi sits at the same x as the camera (-10 mm), so the ribbon runs straight and the
  micro-USB side towards +x keeps room for angled plugs.
"""
from build123d import *
from functools import lru_cache
import math

ARMS = 8
FIT = 0.3        # clearance per side between printed parts
SKIN = 0.05      # air at contact faces on curved surfaces
CORE_PLAY = 0.1  # diameter play between bore and drawn screw core / insert

# kg/m3, as in the bill of materials, for the centre of gravity
DENSITY = {
    "K01": 1270, "K02": 1200, "K03": 7900, "K04": 8400, "K05": 7900, "K06": 1140, "K07": 1360, "K08": 1270,
    "K09": 7900, "K10": 1500, "K11": 1500, "K12": 1270, "K13": 1270, "K14": 1270, "K15": 1850, "K16": 8400,
    "K17": 1270, "K18": 1850, "K19": 1850, "K20": 1270, "K21": 7900, "K22": 7900, "K23": 1270, "K24": 1270,
    "K25": 1190, "K26": 1000, "K27": 1270, "K28": 1500, "K29": 8400, "K30": 7900, "K31": 7900, "K32": 1800,
    "K33": 3000, "K34": 1500, "K35": 1850, "K36": 2000, "K37": 1500, "K38": 2700, "K39": 1140, "K40": 7900,
    "K41": 2500, "K42": 1500, "K43": 150, "K44": 100, "K45": 1270}
PRINTED = ["K01", "K08", "K12", "K13", "K14", "K17", "K20", "K23", "K24", "K27", "K45"]


# ---------------------------------------------------------------- shared dimensions
class Dims:
    """Container for the shared dimensions."""


def dims(p):
    """All dimensions used by more than one subassembly, calculated from the parameters."""
    d = Dims()
    # base body
    d.foot_gap = 3                                   # rubber foot projects 3 mm
    d.r_out = p["neck_d"] / 2
    d.r_in = d.r_out - p["wall_body"]
    d.joint = p["split_z"]
    d.floor_top = d.foot_gap + p["wall_body"]
    d.seat = d.floor_top + 3                         # ribs 3 mm
    d.head_xy = [(sx * 41 / 2, sy * 100 / 2) for sx in (-1, 1) for sy in (-1, 1)]
    d.deck_xy = [(sx * 100 / 2, sy * 41 / 2) for sx in (-1, 1) for sy in (-1, 1)]
    d.arm_angles = [22.5 + k * 360 / ARMS for k in range(ARMS)]
    d.foot_r = (p["arm_span"] - p["curl_d"]) / 2
    # discs: +1 = counterclockwise beside the arm axis. Front pair and rear pair open away from each other
    d.arm_side = [1 if math.cos(math.radians(a)) * math.sin(math.radians(a)) < 0 else -1 for a in d.arm_angles]
    d.disc_y = 12                                    # sideways offset of the disc
    d.disc_x = math.sqrt(d.foot_r ** 2 - d.disc_y ** 2)
    d.disc_t = p["arm_w"] - 2                        # thickness of the disc
    turn = math.degrees(math.asin(d.disc_y / d.foot_r))
    d.foot_xy = [(d.foot_r * math.cos(math.radians(a + s * turn)), d.foot_r * math.sin(math.radians(a + s * turn)))
                 for a, s in zip(d.arm_angles, d.arm_side)]
    # battery and straps
    d.batt_x = -3                                    # offset leaves room for the plug at +x
    d.batt_top = d.seat + p["batt_h"]
    d.strap_z = d.batt_top + 1                       # 1 mm of foam
    d.strap_t = 4
    d.strap_xy = [(sx * 30, sy * (p["batt_w"] + 14) / 2) for sx in (-1, 1) for sy in (-1, 1)]
    d.plug_z, d.plug_y = d.seat + 10, 6              # plugs of the pack: output at -y, input at +y
    d.port_z, d.switch_z = 18, 40
    d.sw_s = 0.3 * p["switch_w"]                     # contact columns and rows of the switch
    d.sw_rows = (d.switch_z - p["switch_h"] / 4, d.switch_z + p["switch_h"] / 4)
    d.led_x = 12.5                                   # charge indicator beside the port
    d.pad_y = d.r_out - 1                            # flat pad in the rear wall
    d.inside_depth = 23                              # switch and port behind the pad
    # ventilation: slots narrower than a child's finger, floor slots along x between the ribs
    d.slot_w = 3
    d.floor_slot_l = 45
    d.floor_slot_y = [s * y for y in (3, 9, 15, 21, 27, 33) for s in (-1, 1)]
    d.wall_slot_l = 18
    d.wall_slot_hi = d.joint - 4                     # 1 mm below the deck, under the overhang of the head
    d.wall_slot_angles = [45 * k + math.degrees(6 * i / d.r_out) for k in range(ARMS) if k != 2 for i in range(-2, 3)]
    # deck stack, from the joint downwards
    d.deck_t = 3
    d.deck_bot = d.joint - d.deck_t
    d.deck_r = d.r_in - FIT
    d.spreader_bot = d.deck_bot - 1.5
    d.pi_top = d.spreader_bot - 3.5                  # sleeve and thermal pad
    d.pi_board_bot = d.pi_top - 1.4
    d.pi_bot = d.pi_top - 5.4
    d.pi_x = -10
    d.pi_xy = [(d.pi_x + sx * p["pi_hole_w"] / 2, sy * p["pi_hole_l"] / 2) for sx in (-1, 1) for sy in (-1, 1)]
    d.light_z = d.joint + 5
    d.lead_x = 10.5                                  # slot for the leads beside the ribbon slot
    d.led_r = p["led_board_d"] / 2
    d.light_xy = [((d.led_r + 6) * math.cos(math.radians(a)), (d.led_r + 6) * math.sin(math.radians(a)))
                  for a in (60, 180, 300)]
    # head ellipsoid: top at total_h, largest radius head_d/2, radius neck_d/2 at the joint
    d.a = p["head_d"] / 2
    k = math.sqrt(1 - (d.r_out / d.a) ** 2)
    d.zc = (d.joint + k * p["total_h"]) / (1 + k)
    d.c = p["total_h"] - d.zc
    d.t = p["wall_head"]
    # face
    d.mouth_z = p["cam_z"] + 32
    d.eye_x, d.eye_z = 36, p["cam_z"] + 42
    d.eye_d, d.eye_flange = 22, 27
    d.cheek_x, d.cheek_z = 54, p["cam_z"] + 24
    d.cheek_d, d.cheek_flange = 14, 19
    # camera module, depths w from the lens front plane, positive outwards
    d.cam_x = -10
    d.lens_r = d.a - 6
    d.w_front = 7.5                                  # bezel front
    d.w_wall = d.w_front - 2                         # back of the bezel front wall
    d.w_slider = d.w_wall - FIT - 1.5                # back of the slider leaf
    d.w_pane = d.w_slider - FIT                      # front of the pane
    d.w_back = d.w_pane - 2                          # back of the pane = back of the bezel = hood front
    d.w_boss = d.w_back - 1                          # bezel back at screws and LEDs
    d.open_w, d.open_h = 43, 20                      # opening in the bezel
    d.travel = 20
    d.shell_w, d.shell_lo, d.shell_hi = 60, -15.3, 15.0   # opening in the head shell
    d.bez_w, d.bez_lo, d.bez_hi = 68, -15.0, 18.0
    d.side_u = 27.4                                  # bezel screws
    d.led_u = 27.0                                   # infrared LEDs, flange 5.8 mm stays inside the shell opening
    d.bez_uv = [(su * d.side_u, sv * 8) for su in (-1, 1) for sv in (-1, 1)]
    d.w_seat = d.w_boss + 5 - 10                     # under the head of the M2.5 x 10
    d.cam_uv = [(d.cam_x + su * p["cam_hole_x"] / 2, sv * p["cam_hole_z"] / 2) for su in (-1, 1) for sv in (-1, 1)]
    d.w_board = -9.2                                 # front of the camera board
    d.board_t = 1.2
    return d


# ---------------------------------------------------------------- helpers
def box(x1, x2, y1, y2, z1, z2):
    """Box between limits."""
    return Pos((x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2) * Box(x2 - x1, y2 - y1, z2 - z1)


def cyl(x, y, z1, z2, dia):
    """Vertical cylinder between two heights."""
    return Pos(x, y, (z1 + z2) / 2) * Cylinder(dia / 2, z2 - z1)


def rounded(w, y1, y2, z1, z2, r):
    """Block of width w, centred in x, with rounded corners seen along z."""
    return Pos(0, (y1 + y2) / 2, z1) * extrude(RectangleRounded(w, y2 - y1, r), z2 - z1)


def screw(core, length, head_d, head_h, socket=0):
    """Screw: seat under the head at z = 0, shank towards +z. socket = width across flats of the hexagon socket."""
    s = cyl(0, 0, 0, length, core) + cyl(0, 0, -head_h, 0, head_d)
    if socket:
        s -= Pos(0, 0, -head_h - 1) * extrude(RegularPolygon(socket / 2, 6, major_radius=False), 1 + 0.55 * head_h)
    return s


def insert(dia, core, h):
    """Heat-set insert as a tube, z = 0 to h."""
    return cyl(0, 0, 0, h, dia) - cyl(0, 0, -1, h + 1, core + CORE_PLAY)


def wire(points, dia):
    """Cable as a chain of cylinders with balls in the corners."""
    out = None
    for a, b in zip(points[:-1], points[1:]):
        a, b = Vector(*a), Vector(*b)
        seg = Plane(origin=(a + b) / 2, z_dir=b - a) * Cylinder(dia / 2, (b - a).length)
        out = seg if out is None else out + seg
    for q in points[1:-1]:
        out += Pos(*q) * Sphere(dia / 2)
    return out


@lru_cache(maxsize=64)
def _ellipsoid(a, c, zc):
    # half profile on the +y side, so the seam lies at the back
    half = Plane.YZ * make_face([EllipticalCenterArc((0, zc), a, c, -90, arc_size=180), Line((0, zc + c), (0, zc - c))])
    # as splines: the full surface of revolution comes back broken from STEP and leaves gaps in the mesh
    return revolve(half, Axis.Z, 360).to_splines()


def ell(d, offset):
    """Head ellipsoid moved outwards (+) or inwards (-) by offset."""
    return _ellipsoid(d.a + offset, d.c + offset, d.zc)


def r_ell(d, offset, z):
    """Horizontal radius of the ellipsoid at height z."""
    return (d.a + offset) * math.sqrt(1 - ((z - d.zc) / (d.c + offset)) ** 2)


def cam_frame(p, d):
    t = math.radians(p["cam_tilt"])
    return Plane(origin=(0, -d.lens_r, p["cam_z"]), x_dir=(1, 0, 0), z_dir=(0, -math.cos(t), -math.sin(t)))


def face_frame(d, x, z):
    """Plane on the head surface at (x, z) on the face side, z along the surface normal."""
    y = -math.sqrt(r_ell(d, 0, z) ** 2 - x ** 2)
    n = Vector(x / d.a ** 2, y / d.a ** 2, (z - d.zc) / d.c ** 2)
    return Plane(origin=(x, y, z), z_dir=n)


def eye_frame(d, side):
    return face_frame(d, side * d.eye_x, d.eye_z)


def cheek_frame(d, side):
    return face_frame(d, side * d.cheek_x, d.cheek_z)


def mouth_shape(d, grow):
    """Smiling arc in the xz plane, enlarged by grow on all sides."""
    r, band, a0 = 17, 5, 35                           # centre line radius, band height, end angle below horizontal
    mid = (r + band / 2 + r * math.sin(math.radians(a0)) - band / 2) / 2
    arc = CenterArc((0, d.mouth_z + mid), r, 180 + a0, 180 - 2 * a0)
    return Plane.XZ * SlotArc(arc, band + 2 * grow)


def mouth_back(d):
    """y of the flat back of the mouth: 2 mm behind the shell at the upper flange corners."""
    return -(math.sqrt(r_ell(d, -d.t, d.mouth_z + 8) ** 2 - 18 ** 2) - 2)


# ---------------------------------------------------------------- B1 base body with arms
def arm(p, d):
    """One arm along +x with its disc on the +y side. Smooth body through three ellipses, the first inside the wall.
    Everything is cut flat at the print face; the disc by 0.15 of its diameter, so it prints without support."""
    z0, rc = d.foot_gap, p["curl_d"] / 2
    zc = z0 + 0.35 * p["curl_d"]
    w = p["arm_w"]
    x2 = d.disc_x - d.disc_t / 2                      # inner face of the disc
    # x, y, half width, half height, centre height
    rings = [(d.r_out - 9, 0, 0.64 * w, 19, z0 + 13.5),
             ((d.r_out + x2) / 2 + 2, 3, 0.46 * w, 11, z0 + 7.5),
             (x2 + 4, 0.75 * d.disc_y, 0.5 * w, 10.5, zc - 1.5)]
    body = loft([Plane(origin=(x, y, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * Ellipse(a, b) for x, y, a, b, z in rings])
    disc = Plane(origin=(d.disc_x, d.disc_y, zc), z_dir=(1, 0, 0)) * Cylinder(rc, d.disc_t)
    disc = fillet(disc.edges().filter_by(GeomType.CIRCLE), 4)
    return body + disc - box(0, 200, -60, 60, -60, z0)


def arms(p, d, one, indices):
    """The arm at the given indices, mirrored where its disc lies clockwise."""
    other = mirror(one, Plane.XZ)
    return [Rot(0, 0, d.arm_angles[i]) * (one if d.arm_side[i] > 0 else other) for i in indices]


def b1_base(p, d):
    z0 = d.foot_gap
    web = d.deck_bot - 6
    foot = cyl(0, 0, 0, z0 + 2, 10)
    foot = fillet(foot.edges().group_by(Axis.Z)[0], 0.8)
    foot -= [cyl(0, 0, -1, 3, 5.7), cyl(0, 0, -1, 6, 3.2)]        # sunk screw head never touches the shelf
    fscrew = Pos(0, 0, 3) * screw(2.5, 8, 5.5, 2, socket=2)
    washer = cyl(0, 0, 0, 0.8, 7) - cyl(0, 0, -1, 2, 2.7)
    return {
        "K01": base_body(p, d, range(ARMS)),
        "K02": [Pos(x, y, 0) * foot for x, y in d.foot_xy],
        "K03": [Pos(x, y, 0) * fscrew for x, y in d.foot_xy],
        "K04": [Pos(x, y, d.strap_z - 6) * insert(4.6, 2.5, 6) for x, y in d.strap_xy],
        "K05": [Pos(x, y, web) * screw(2.5, 16, 5.5, 3, socket=2.5) for x, y in d.head_xy],
        "K06": [Pos(x, y, d.deck_bot - 1) * washer for x, y in d.head_xy],
    }


# ---------------------------------------------------------------- B2 power supply
def b2_power(p, d):
    strap = extrude(RectangleRounded(20, p["batt_w"] + 24, 9.99), d.strap_t)
    strap = chamfer(strap.edges().group_by(Axis.Z)[-1], 0.8)
    straps, foam = [], []
    for sx in (-1, 1):
        s = Pos(sx * 30, 0, d.strap_z) * strap
        s -= [cyl(x, y, d.strap_z - 1, d.strap_z + d.strap_t + 1, 3.4) for x, y in d.strap_xy if x * sx > 0]
        straps.append(s)
        # foam glued under the strap, between it and the pack
        foam.append(box(sx * 30 - 9, sx * 30 + 9, -p["batt_w"] / 2 + 3, p["batt_w"] / 2 - 3, d.batt_top, d.strap_z))
    # window for the temperature sensor and its lead, so that the strap presses it onto the pack
    # thermal cut-outs, stuck to the pack with heat-conducting tape, terminals at both ends
    cut_out = box(-4, 4, -7.5, 7.5, d.batt_top, d.batt_top + 4)
    cut_out = fillet(cut_out.edges().filter_by(Axis.Z), 1.5)
    cut_out += box(-1.5, 1.5, -10, 10, d.batt_top + 1.5, d.batt_top + 2.5)
    y = d.pad_y                                       # indicator, glued into its hole from inside
    led = Pos(d.led_x, y - 4, d.port_z) * Rot(90, 0, 0) * Cylinder(2, 6)
    led += Pos(d.led_x, y - 1, d.port_z) * Rot(90, 0, 0) * Cylinder(1.5, 1) + Pos(d.led_x, y - 0.5, d.port_z) * Sphere(1.5)
    return {
        "K07": battery_pack(p, d), "K08": straps,
        "K09": [Pos(x, y, d.strap_z + d.strap_t) * Rot(180, 0, 0) * screw(2.5, 10, 5.5, 3, socket=2.5) for x, y in d.strap_xy],
        "K10": rear_switch(p, d), "K11": rear_port(p, d), "K33": cable_set(p, d) + head_leads(p, d),
        "K34": box(-19.5, -14.5, -2.5, 2.5, d.batt_top, d.batt_top + 4),
        "K35": power_board(d),
        "K36": [Pos(x, 0, 0) * cut_out for x in (-10, 10)],
        "K37": led, "K43": foam,
    }


# ---------------------------------------------------------------- B3 head shell with face
def shell_opening(d, grow=0.0, w1=-20, w2=20):
    """Opening for the camera module in the head shell, in the camera frame."""
    return rounded(d.shell_w + 2 * grow, d.shell_lo - grow, d.shell_hi + grow, w1, w2, 8 + grow)


def b3_head(p, d):
    out = {"K12": head_shell(p, d), "K14": eyes(d), "K45": cheeks(d)}
    out.update(mouth_and_mic(p, d))
    out["K16"] = [Pos(x, y, d.joint) * insert(4.6, 2.5, 6) for x, y in d.head_xy + d.deck_xy]
    return out


def mic_screws(p, d):
    """(x, z) of the two microphone screws, in the upper corners of the board, clear of the sound channels."""
    return [(s * (p["mic_w"] / 2 - 2.2), d.mouth_z + p["mic_h"] / 2 - 2.2) for s in (-1, 1)]


# ---------------------------------------------------------------- B4 electronics deck with light
def heat_spreader(d):
    """Plate without holes."""
    return box(-42, 42, -36, 44, d.spreader_bot, d.deck_bot) & cyl(0, 0, d.spreader_bot - 1, d.deck_bot + 1, 2 * (d.r_in - 10))


def b4_deck(p, d):
    lz, lr = d.light_z, d.led_r
    deck = cyl(0, 0, d.deck_bot, d.joint, 2 * d.deck_r)
    deck += [Rot(0, 0, a) * box(lr - 3, lr + 10, -4, 4, d.joint - 1, lz) for a in (60, 180, 300)]
    deck += [cyl(x, y, d.joint - 1, d.joint + 3, 7) for x, y in d.pi_xy]
    cuts = [cyl(x, y, d.deck_bot - 1, d.joint + 1, 3.4) for x, y in d.head_xy + d.deck_xy]
    cuts += [cyl(x, y, d.deck_bot + 1.5, lz + 1, 2 + CORE_PLAY) for x, y in d.light_xy]
    cuts += [cyl(x, y, d.deck_bot - 1, d.joint + 2.8, 2 + CORE_PLAY) for x, y in d.pi_xy]
    cuts += [box(d.cam_x - 8.5, d.cam_x + 8.5, -42, -38, d.deck_bot - 1, d.joint + 1)]   # ribbon slot
    cuts += [box(d.lead_x - 4, d.lead_x + 4, -42, -38, d.deck_bot - 1, d.joint + 1)]           # leads of microphone and lights
    deck -= cuts

    # Pi hangs with its components downwards, camera connector to the front (-y)
    b0, b1 = d.pi_board_bot, d.pi_top
    pi = box(d.pi_x - 15, d.pi_x + 15, -32.5, 32.5, b0, b1)
    pi += box(d.pi_x - 12, d.pi_x + 15, -22, 17, d.pi_bot, b0)
    pi += box(d.pi_x - 8.5, d.pi_x + 8.5, -32.5, -27.5, b0 - 2, b0) - [cyl(x, y, b0 - 3, b1, 5) for x, y in d.pi_xy]
    pi -= [cyl(x, y, b0 - 1, b1 + 1, 2.7) for x, y in d.pi_xy]
    # corners rounded off: 10 mm of distance to the wall, otherwise the aluminium makes a hot spot on the outside
    spreader = heat_spreader(d)   # behind the ribbon slot, in front of the rear columns
    spreader -= [cyl(x, y, d.spreader_bot - 1, d.deck_bot + 1, 2.9) for x, y in d.pi_xy]
    sleeve = cyl(0, 0, 0, 3.5, 5) - cyl(0, 0, -1, 5, 2.7)

    light = cyl(0, 0, lz, lz + 1.6, 2 * lr) + \
        (cyl(0, 0, lz + 1.6, lz + 4, 2 * lr - 9) - cyl(0, 0, lz + 1.6, lz + 5, 2 * lr - 19))
    # cup over the light board, inner lip holds the board down, outer flange for the screws
    ri = lr + 0.5
    # upper part as a 45 degree cone, so that only a small roof has to be bridged when it prints on its flange
    cone = lambda r, z1, z2: Pos(0, 0, (z1 + z2) / 2) * Cone(r, r - (z2 - z1), z2 - z1)
    cup = cyl(0, 0, lz, lz + 12, 2 * ri + 4) + cone(ri + 2, lz + 12, lz + 22) + cyl(0, 0, lz, lz + 2, 2 * lr + 20)
    cup -= [cyl(0, 0, lz + 3.6, lz + 11.1, 2 * ri) + cone(ri, lz + 11.1, lz + 20), cyl(0, 0, lz + 1, lz + 4, 2 * lr - 2),
            cyl(0, 0, lz - 1, lz + 1.6 + SKIN, 2 * ri)]
    cup -= [cyl(x, y, lz - 1, lz + 3, 2.9) for x, y in d.light_xy]
    # room for the screw heads next to the cup wall
    cup -= [cyl(x, y, lz + 2, lz + 5, 4.7) for x, y in d.light_xy]
    return {
        "K17": deck, "K18": pi, "K19": light, "K20": cup,
        "K21": [Pos(x, y, d.deck_bot) * screw(2.5, 8, 5.5, 3) for x, y in d.deck_xy],
        "K22": [Pos(x, y, lz + 2) * Rot(180, 0, 0) * screw(2, 8, 4.5, 2) for x, y in d.light_xy],
        "K38": spreader,
        "K39": [Pos(x, y, d.pi_top) * sleeve for x, y in d.pi_xy],
        "K40": [Pos(x, y, b0) * screw(2, 12, 4.5, 2) for x, y in d.pi_xy],
        "K41": box(d.pi_x - 10, d.pi_x + 10, -22.5, 22.5, b1, d.spreader_bot),
        "K42": box(d.pi_x - 5.5, d.pi_x + 5.5, 20, 35, b0 - 1, b0),
    }


# ---------------------------------------------------------------- B5 camera module
def b5_camera(p, d):
    f = cam_frame(p, d)
    inv = f.location.inverse()
    outer = inv * ell(d, SKIN)            # head surfaces in the camera frame
    inner = inv * ell(d, -d.t - SKIN)
    deep = inv * ell(d, -d.t - 2.5)

    # bezel: rounded block in front of the head, inside the shell opening a plug down to w_back
    bezel = rounded(d.bez_w, d.bez_lo, d.bez_hi, -16, d.w_front, 8)
    bezel = fillet(bezel.faces().sort_by(Axis.Z)[-1].edges(), 2)
    side = box(d.shell_w / 2 - 4.8, d.shell_w / 2, -11.5, 11.5, d.w_boss, d.w_front)
    side += mirror(side, Plane.YZ)
    plug = shell_opening(d, -FIT, d.w_back, d.w_front + 1) + (side & shell_opening(d, -FIT, d.w_boss, d.w_front))
    bezel -= outer - plug
    bezel -= shell_opening(d, 0, -20, d.w_back) - side       # the opening behind the plug belongs to the hood
    cuts = [box(-d.open_w / 2, d.open_w / 2, -d.open_h / 2, d.open_h / 2, -20, 20)]
    ph, pw = d.open_h / 2 + 2 + FIT, d.open_w / 2 + FIT
    cuts += [box(-pw, pw, -ph, ph, d.w_pane - 0.1, d.w_wall)]                 # slider channel
    cuts += [box(-23.2, 23.2, -12.7, 12.7, -20, d.w_pane)]                     # pane pocket
    cuts += [cyl(u, v, d.w_boss - 1, d.w_boss + 5, 4 + CORE_PLAY) for u, v in d.bez_uv]
    cuts += [cyl(s * d.led_u, 0, -20, 20, 5.2) for s in (-1, 1)]
    bezel -= cuts

    # slider leaf with grip ridge at its +x edge
    x0 = -d.open_w / 2 + d.travel * p["shutter_open"]
    slider = box(x0, x0 + 23, -12, 12, d.w_slider, d.w_slider + 1.5) + \
        box(x0 + 19.5, x0 + 22, -8, 8, d.w_slider + 1, d.w_front + 1.5)
    pane = box(-23, 23, -12.5, 12.5, d.w_back, d.w_pane)

    # camera: board, lens housing, lens, ribbon connector at the back
    wb = d.w_board
    cam = box(d.cam_x - 12.5, d.cam_x + 12.5, -12, 12, wb - d.board_t, wb)
    cam += box(d.cam_x - 5.75, d.cam_x + 5.75, -5.75, 5.75, wb, -4) + cyl(d.cam_x, 0, -4, 0, 9)
    cam += box(d.cam_x - 8.5, d.cam_x + 8.5, -11.9, -9, wb - d.board_t - 2, wb - d.board_t)
    cam -= [cyl(u, v, wb - 3, wb + 1, 2.2) for u, v in d.cam_uv]

    # hood: box around the camera, rim against the inside of the shell, pads for the bezel screws
    w_in, w_rear = wb - d.board_t - 4.6, wb - d.board_t - 6.6
    hood = box(-24.8, 24.8, -14.5, 14.5, w_rear, d.w_back - SKIN)
    keep_out = shell_opening(d, 0, d.w_back - SKIN, 30)      # space of the bezel plug
    rim = rounded(d.bez_w, -d.bez_hi, d.bez_hi, -20, 12, 8)
    web = box(-24.8, 24.8, -d.bez_hi, -14, -2, 12)           # joins the lower rim to the box
    hood += ((rim & inner) - deep - shell_opening(d, 0, -1, 30)) + ((web & inner) - keep_out)
    pads = [box(min(s * 24, s * 29.7), max(s * 24, s * 29.7), v - 3, v + 3, d.w_seat, d.w_boss - FIT)
            for s in (-1, 1) for v in (-8, 8)]
    hood += [q & shell_opening(d, -FIT) for q in pads]
    hood -= box(-22.8, 22.8, -12.3, 12.3, w_in, 20)
    hood += [cyl(u, v, w_in - 1, wb - d.board_t, 5) for u, v in d.cam_uv]
    cuts = [cyl(u, v, w_in - 0.5, wb, 1.6 + CORE_PLAY) for u, v in d.cam_uv]
    cuts += [cyl(u, v, d.w_seat - 1, d.w_boss + 1, 2.9) for u, v in d.bez_uv]
    cuts += [cyl(u, v, -25, d.w_seat, 5.3) for u, v in d.bez_uv]
    cuts += [cyl(s * d.led_u, 0, -25, d.w_boss + 1, 4.4) for s in (-1, 1)]
    wr = wb - d.board_t - 2                                  # back of the camera connector
    cuts += [box(d.cam_x - 8.4, d.cam_x + 8.4, -30, -11, wr - 1.2, wr + 0.6)]
    # vents in the roof of the hood, inclined towards the front: the lamp behind and below shines only on their walls
    cuts += [Pos(d.cam_x + 12, 13.4, w) * Rot(-45, 0, 0) * Box(18, 9, 1.6) for w in (-12.5, -9.5, -6.5)]
    hood -= cuts

    led = cyl(0, 0, d.w_boss, d.w_front - 0.5, 5) + cyl(0, 0, d.w_boss - 1, d.w_boss, 5.8) + \
        cyl(0, 0, d.w_boss - 3.3, d.w_boss - 1, 3)
    # room for the LED flange in the hood
    hood -= [cyl(s * d.led_u, 0, d.w_boss - 1.5, d.w_boss + 1, 6.2) for s in (-1, 1)]

    # ribbon: from the camera connector down through the hood and the deck slot to the Pi
    def yz(v, w):
        q = f.from_local_coords(Vector(0, v, w))
        return (q.Y, q.Z)
    z_pi = d.pi_board_bot - 1
    path = Polyline(yz(-9, wr - 0.3), yz(-17, wr - 0.3), (-40, d.joint + 10), (-40, z_pi), (-32.8, z_pi))
    strip = make_face(offset(path, 0.25, kind=Kind.INTERSECTION, side=Side.BOTH).edges())
    ribbon = Pos(d.cam_x, 0, 0) * extrude(Plane.YZ * strip, 8, both=True)

    mic_y = mouth_back(d) + 1.6
    m2 = screw(1.6, 6, 3.8, 1.6)
    return {
        "K23": f * bezel, "K24": f * slider, "K25": f * pane, "K26": f * cam, "K27": f * hood,
        "K28": [f * Pos(s * d.led_u, 0, 0) * led for s in (-1, 1)],
        "K29": [f * Pos(u, v, d.w_boss) * insert(4, 2, 5) for u, v in d.bez_uv],
        "K30": [f * Pos(u, v, d.w_seat) * screw(2, 10, 4.5, 2.5) for u, v in d.bez_uv],
        "K31": [f * Pos(u, v, wb) * Rot(180, 0, 0) * m2 for u, v in d.cam_uv] +
               [Pos(x, mic_y, z) * Rot(90, 0, 0) * m2 for x, z in mic_screws(p, d)],
        "K32": ribbon,
    }


def build(p):
    d = dims(p)
    out = {}
    for group in (b1_base, b2_power, b3_head, b4_deck, b5_camera):
        out.update(group(p, d))
    return {k: v if isinstance(v, list) else [v] for k, v in sorted(out.items())}


# ---------------------------------------------------------------- measuring
def hits(shape, origin, direction):
    """Sorted distances from origin along a ray at which it crosses the surface of shape."""
    o, n = Vector(*origin), Vector(*direction).normalized()
    ts = sorted((q[0] - o).dot(n) for q in shape.find_intersection_points(Axis(o, n)))
    out = []
    for t in ts:
        if t > 1e-6 and (not out or t - out[-1] > 1e-4):
            out.append(t)
    return out


def walls(shape, origin, direction):
    """Thicknesses of the material a ray crosses, origin outside the material."""
    h = hits(shape, origin, direction)
    return [b - a for a, b in zip(h[::2], h[1::2])]


def corner_radius(shape, corner, direction):
    """Radius of a rounded 90 degree edge: the ray along the bisector meets the arc r * (sqrt(2) - 1) behind the corner."""
    n = Vector(*direction).normalized()
    o = Vector(*corner) - n * 5
    return max(0.0, (hits(shape, tuple(o), tuple(n))[0] - 5) / (math.sqrt(2) - 1))


def centre(s):
    return s.bounding_box().center()


def span(parts, axis):
    """Largest centre distance along Vector X, Y or Z."""
    v = [centre(s).dot(Vector(*{"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis])) for s in parts]
    return max(v) - min(v)


def lens_front(cam):
    """Centre of the foremost flat face of the camera, the lens front."""
    return min((f for f in cam.faces().filter_by(GeomType.PLANE)), key=lambda f: f.center().Y).center()


def main_dims(p, part, d):
    """Main dimensions, measured on the parts. p only places the probes."""
    bb = {k: v[0].bounding_box() for k, v in part.items() if v}
    lens = lens_front(part["K26"][0])
    y_probe = -math.sqrt((d.a - d.t / 2) ** 2 - 30 ** 2)
    x_open = [hits(part["K12"][0], (0, y_probe, p["cam_z"]), (s, 0, 0))[0] for s in (-1, 1)]
    slot = hits(part["K17"][0], (d.cam_x, 0, d.joint - 1), (0, -1, 0))
    return {
        "joint_z": bb["K12"].min.Z,
        "screw_pitch_x": span(part["K05"], "X"), "screw_pitch_y": span(part["K05"], "Y"),
        "deck_screw_pitch_x": span(part["K21"], "X"), "deck_screw_pitch_y": span(part["K21"], "Y"),
        "base_inner_d": sum(hits(part["K01"][0], (0, 0, d.joint - 1), (s, 0, 0))[0] for s in (-1, 1)),
        "deck_outer_d": bb["K17"].size.X,
        "battery_seat_z": bb["K07"].min.Z,
        "strap_post_pitch_x": span(part["K04"], "X"), "strap_post_pitch_y": span(part["K04"], "Y"),
        "pi_strap_gap": bb["K18"].min.Z - max(s.bounding_box().max.Z for s in part["K08"]),
        "port_axis_z": centre(part["K11"][0]).Z, "switch_axis_z": centre(part["K10"][0]).Z,
        "camera_axis_z": lens.Z, "camera_lens_r": -lens.Y,
        "mouth_axis_z": centre(part["K13"][0]).Z,
        "camera_opening_w": sum(x_open),
        "ribbon_slot_y": (slot[0] + slot[1]) / 2,
        "foot_circle_d": 2 * sum(math.hypot(centre(s).X, centre(s).Y) for s in part["K02"]) / len(part["K02"]),
    }


def fits(p, part, d):
    """(clearances, overlaps) of deck, eyes, mouth and slider, measured with rays."""
    head, bezel, slider, mouth = part["K12"][0], part["K23"][0], part["K24"][0], part["K13"][0]
    clear = [hits(part["K01"][0], (0, 0, d.joint - 1), (1, 0, 0))[0] - part["K17"][0].bounding_box().size.X / 2]
    over = []
    for f, eye in [(eye_frame(d, s), q) for s, q in zip((-1, 1), part["K14"])] + \
                  [(cheek_frame(d, s), q) for s, q in zip((-1, 1), part["K45"])]:
        at = lambda w: tuple(f.from_local_coords(Vector(0, 0, w)))
        hole = hits(head, at(-d.t / 2), tuple(f.x_dir))[0]
        clear.append(hole - hits(eye, at(-d.t / 2), tuple(f.x_dir))[-1])
        over.append(hits(eye, at(-d.t - 2), tuple(f.x_dir))[-1] - hole)
    # mouth: upwards through the lowest point of the arc, once in the shell and once behind it
    z_low = d.mouth_z - 5
    y_hole = -(r_ell(d, 0, z_low) - 1)
    y_flange = mouth_back(d) - 2                      # in front of the foam recess
    hole = hits(head, (0, y_hole, z_low), (0, 0, -1))[0]
    clear.append(hole - hits(mouth, (0, y_hole, z_low), (0, 0, -1))[-1])
    over.append(hits(mouth, (0, y_flange, z_low), (0, 0, -1))[-1] - hole)
    # slider in the bezel, measured along the board direction in the middle of the leaf
    f = cam_frame(p, d)
    u = -d.open_w / 2 + 10 + d.travel * p["shutter_open"]
    for s in (-1, 1):
        n = tuple(f.y_dir * s)
        leaf = tuple(f.from_local_coords(Vector(u, 0, d.w_slider + 0.75)))
        front = tuple(f.from_local_coords(Vector(u, 0, d.w_wall + 1)))
        edge = hits(slider, leaf, n)[-1]
        clear.append(hits(bezel, leaf, n)[0] - edge)
        over.append(edge - hits(bezel, front, n)[0])
    return clear, over


def wall_probes(p, part, d):
    """Wall thicknesses at characteristic places of every printed part except the slider."""
    f = cam_frame(p, d)
    at = lambda u, v, w: tuple(f.from_local_coords(Vector(u, v, w)))
    nx, nz = tuple(f.x_dir), tuple(f.z_dir)
    base, head = part["K01"][0], part["K12"][0]
    t = walls(base, (0, 0, 32), (1, 0, 0)) + walls(base, (0, 6, 0), (0, 0, 1))          # wall, floor
    t += walls(base, (20.5 - 6, 50, 32), (1, 0, 0))[:2]                                 # screw column
    t += walls(head, (0, 0, d.zc), (0, 1, 0)) + walls(head, (1, 1, d.zc), (0, 0, 1))   # beside the pole
    (x, y), r = d.deck_xy[-1], math.hypot(*d.deck_xy[-1])
    t += walls(head, (x, y, d.zc), (0, 0, -1))[:1]                                      # roof of a boss
    t += walls(head, (x + 9 * y / r, y - 9 * x / r, d.joint + 3), (-y, x, 0))[:2]       # sides of a boss
    t += walls(part["K17"][0], (0, 0, 0), (0, 0, 1))
    t += walls(part["K08"][0], (-30, 0, 0), (0, 0, 1))
    t += walls(part["K20"][0], (0, 0, d.light_z + 10), (0, 0, 1)) + walls(part["K20"][0], (0, 0, d.light_z + 10), (1, 0, 0))
    t += walls(part["K23"][0], at(5, d.open_h / 2 + 1.5, -10), nz)                      # bezel front wall
    t += walls(part["K27"][0], at(-40, 0, d.w_board - 0.5), nx)                         # hood sides
    t += walls(part["K27"][0], at(10, 0, -40), nz)                                      # hood rear wall
    return t


def outer_radii(p, part, d):
    """Radii of the accessible outer edges: body underside, arm sides, bezel front edge.
    The head shell has no free edge: its rim meets the base body flush, its openings are filled."""
    base = part["K01"][0]
    out = [corner_radius(base, (d.r_out, 0, d.foot_gap), (-1, 0, 1))]
    # upper rim of the outer face of every disc
    zc = d.foot_gap + 0.35 * p["curl_d"]
    for (x, y), a in zip(d.foot_xy, d.arm_angles):
        er = Vector(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        q = Vector(x, y, zc + p["curl_d"] / 2) + er * (d.disc_t / 2)
        out.append(corner_radius(base, tuple(q), tuple(er * -1 - Vector(0, 0, 1))))
    f = cam_frame(p, d)
    for s in (-1, 1):
        out.append(corner_radius(part["K23"][0], tuple(f.from_local_coords(Vector(s * d.bez_w / 2, 0, d.w_front))),
                                 tuple(f.x_dir * -s - f.z_dir)))
    return out


def centre_of_gravity(part):
    """(mass in kg, centre) from volumes and densities, printed parts solid."""
    m, c = 0.0, Vector(0, 0, 0)
    for k, lst in part.items():
        for s in lst:
            mi = s.volume * DENSITY.get(k, 1000) * 1e-9
            m += mi
            c += s.center(CenterOf.MASS) * mi
    return m, c / m


def covered_halt_temp(part, d):
    """Battery temperature under a blanket after shutdown, two-zone balance at 25 deg C, vents closed.
    0.4 W residual power in the Pi, 59 % of it below the deck. Blanket 0.3 m2K/W. The pack loses 15 % / 85 %."""
    loss = 0.4 / 0.85 - 0.4
    t1, _ = two_zones(0.59 * 0.4 + loss, 0.41 * 0.4, zones(part, d, 0, 0.3))
    return 25 + t1 + pack_rise(part, loss)


def view_metrics(p, part):
    """Field of view of the lens on a 1200 x 600 mm mattress whose long side faces the device."""
    lens = lens_front(part["K26"][0])
    t, drop = math.radians(p["cam_tilt"]), p["mount_drop"]
    hor, ver = [], []
    for dist in (p["cot_distance"], p["cot_distance"] + 600):
        for x in (-600, 600):
            depth = dist * math.cos(t) + drop * math.sin(t)
            down = drop * math.cos(t) - dist * math.sin(t)
            hor.append(math.degrees(math.atan2(abs(x - lens.X), depth)))
            ver.append(math.degrees(math.atan2(abs(down), depth)))
    # line lens - near mattress edge crosses the shelf plane at lens height * distance / drop in front of the lens
    front = min(part["K01"][0].bounding_box().min.Y, 0)
    setback = lens.Z * p["cot_distance"] / drop - (lens.Y - front)
    return 51 - max(hor), 33.5 - max(ver), setback


def metrics(p, part):
    d = dims(p)
    m = main_dims(p, part, d)

    # A-04: capacity * 3.7 V * 0.85 / sum of the powers
    power = p["p_pi"] + p["p_stream"] + p["p_light"] + p["p_ir"] + p["p_mic"]
    m["calc_runtime_h"] = p["batt_ah"] * 3.7 * 0.85 / power
    m["calc_covered_halt_temp_c"] = covered_halt_temp(part, d)

    # A-16, A-17: polygon through the foot centres
    mass, cog = centre_of_gravity(part)
    feet = sorted(((centre(s).X, centre(s).Y) for s in part["K02"]), key=lambda q: math.atan2(q[1], q[0]))
    edge = min(((b[0] - a[0]) * (cog.Y - a[1]) - (b[1] - a[1]) * (cog.X - a[0])) / math.hypot(b[0] - a[0], b[1] - a[1])
               for a, b in zip(feet, feet[1:] + feet[:1]))
    m["calc_tip_angle_deg"] = math.degrees(math.atan2(edge, cog.Z))
    m["calc_tip_force_n"] = mass * 9.81 * edge / part["K12"][0].bounding_box().max.Z

    m["calc_fov_margin_h_deg"], m["calc_fov_margin_v_deg"], m["calc_shelf_setback_mm"] = view_metrics(p, part)

    clear, over = fits(p, part, d)
    m["print_clearance_min_mm"] = min(clear)
    m["retention_overlap_min_mm"] = min(over)
    m["wall_min_mm"] = min(wall_probes(p, part, d))
    m["outer_edge_radius_min_mm"] = min(outer_radii(p, part, d))

    # A-34: installed size, sorted against the sorted build volume; camera parts are smaller when not tilted
    room = (220, 220, 250)
    m["print_margin_min_mm"] = min((r - s) / 2 for k in PRINTED for q in part[k]
                                   for r, s in zip(room, sorted(q.bounding_box().size)))
    # A-36: largest flat face of every printed part, on which it is printed
    m["print_face_min_mm2"] = min(max(f.area for f in q.faces().filter_by(GeomType.PLANE)) for k in PRINTED for q in part[k])

    # A-49: inserts 250 N each against 100 N of pull on the head
    m["calc_head_screw_safety"] = len(part["K05"]) * 250 / 100
    # A-51: deck screws at 10 g (deck with everything on it), bezel screws and one foot screw at 50 N
    on_deck = ["K17", "K18", "K19", "K20", "K22", "K38", "K39", "K40", "K41", "K42"]
    deck_n = centre_of_gravity({k: part[k] for k in on_deck})[0] * 9.81 * 10
    m["sound_hole_d_mm"] = sound_hole_d(part, d)         # A-53
    m.update(base_metrics(p, part, d))
    m.update(power_metrics(p, part, d, m))
    m.update(electronics_metrics(p, part, d))
    m.update(camera_metrics(p, part, d))
    m["calc_small_screw_safety"] = min(len(part["K21"]) * 250 / deck_n, len(part["K30"]) * 150 / 50, 200 / 50)
    return m


def drawing_dims(p):
    d = dims(p)
    lo = d.wall_slot_hi - d.wall_slot_l
    return {
        "": [{"view": "in_front", "start": [-d.r_out, -d.r_out, 0], "end": [-d.r_out, -d.r_out, d.joint],
              "direction": "v", "distance": -30}],
        # slots of the front arm gap: height above the print face and length; body diameter
        "K01": [{"view": "in_front", "start": [0, -d.r_out, d.foot_gap], "end": [0, -d.r_out, lo], "direction": "v", "distance": 8},
                {"view": "in_front", "start": [0, -d.r_out, lo], "end": [0, -d.r_out, d.wall_slot_hi], "direction": "v",
                 "distance": 8},
                {"view": "in_front", "start": [-d.r_out, 0, d.joint], "end": [d.r_out, 0, d.joint], "direction": "h",
                 "distance": 8}],
        # width of the camera opening, camera axis, mouth centre and eye centre above the rim
        "K12": [{"view": "in_front", "start": [-d.shell_w / 2, -d.lens_r, p["cam_z"]],
                 "end": [d.shell_w / 2, -d.lens_r, p["cam_z"]], "direction": "h", "distance": 6},
                {"view": "in_front", "start": [-d.a, 0, d.joint], "end": [-d.a, 0, p["cam_z"]], "direction": "v",
                 "distance": -8},
                {"view": "in_front", "start": [-d.a, 0, d.joint], "end": [-d.a, 0, d.mouth_z], "direction": "v",
                 "distance": -16},
                {"view": "in_front", "start": [-d.a, 0, d.joint], "end": [-d.a, 0, d.eye_z], "direction": "v",
                 "distance": -24}],
    }


# safety notes on the underside: (x of the text line, text), read from below with +x pointing up
NOTES = [(50, "AT LEAST 1 m FROM COT"), (43, "FRONT ARMS MAX. 50 mm"), (36, "BEHIND SHELF EDGE"), (29, "NOT A TOY"),
         (-31, "DO NOT COVER"), (-39, "CHARGE WITH 5 V ONLY"), (-46, "OUTSIDE SLEEPING TIME")]
NOTE_SIZE, NOTE_DEPTH = 5, 0.6


@lru_cache(maxsize=4)
def note_tool(z0):
    """Cutting bodies of the engraving, NOTE_DEPTH deep into the print face at height z0."""
    out = []
    for x, text in NOTES:
        plane = Plane(origin=(x, 0, z0 - 1), x_dir=(0, 1, 0), z_dir=(0, 0, -1))
        for f in (plane * Text(text, NOTE_SIZE, font_style=FontStyle.BOLD)).faces():
            out.append(extrude(f, NOTE_DEPTH + 1, dir=(0, 0, 1)))
    return out


def spiral_groove(p, d):
    """Groove in the outer face of the disc of the arm along +x, 2 mm wide and 1.8 mm deep. It winds from the 4 mm edge
    rounding to the centre."""
    half, depth = 1.0, 1.8
    zc = d.foot_gap + 0.35 * p["curl_d"]
    r0, r_end, turn, n = p["curl_d"] / 2 - 4.6, 1.8, 560, 28
    inner, outer = [], []
    for i in range(n + 1):
        a, q = math.radians(200 - turn * i / n), r0 - (r0 - r_end) * i / n
        for lst, o in ((inner, -half), (outer, half)):
            lst.append(((q + o) * math.cos(a), (q + o) * math.sin(a)))
    face = make_face([Spline(*inner), Line(inner[-1], outer[-1]), Spline(*outer), Line(outer[0], inner[0])])
    ends = [Pos((u[0] + v[0]) / 2, (u[1] + v[1]) / 2) * Circle(half) for u, v in ((inner[0], outer[0]), (inner[-1], outer[-1]))]
    at = Plane(origin=(d.disc_x + d.disc_t / 2 - depth, d.disc_y, zc), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    return extrude(at * (face + ends), depth + 1)


def vent_tools(d):
    """Cutting bodies of all ventilation slots, ends rounded."""
    floor = extrude(SlotOverall(d.floor_slot_l, d.slot_w), d.floor_top - d.foot_gap + 1.5)
    cuts = [Pos(0, y, d.foot_gap - 1) * floor for y in d.floor_slot_y]
    # upright slot, extruded along +x through the wall
    plane = Plane(origin=(d.r_in - 1, 0, d.wall_slot_hi - d.wall_slot_l / 2), x_dir=(0, 0, 1), z_dir=(1, 0, 0))
    upright = extrude(plane * SlotOverall(d.wall_slot_l, d.slot_w), d.r_out - d.r_in + 2)
    return cuts + [Rot(0, 0, a) * upright for a in d.wall_slot_angles]


def base_inside(p, d):
    """Everything that stands on the floor: ribs, stops of the pack, holder of the power board, posts and columns."""
    z = d.floor_top - 1                               # 1 mm into the floor
    out = [box(d.batt_x - 40, d.batt_x + 40, y - 1.25, y + 1.25, z, d.seat) for y in (-24, -12, 0, 12, 24)]
    # stops around the pack, 0.5 mm of play, low enough for the angled plug
    x1, x2, y1 = d.batt_x - p["batt_l"] / 2 - 0.5, d.batt_x + p["batt_l"] / 2 + 0.5, p["batt_w"] / 2 + 0.5
    for s in (-1, 1):
        ya, yb = sorted((s * 10, s * 20))
        out += [box(x1 - 2.5, x1, ya, yb, z, d.seat + 4), box(x2, x2 + 2.5, ya, yb, z, d.seat + 4)]
    for x, y in d.strap_xy:                           # side stops grow out of the strap posts
        ya, yb = sorted((math.copysign(y1, y), y))
        out.append(box(x - 5, x + 5, ya, yb, z, d.seat + 4))
    # tray for the power board (26 x 8 mm, centre y = -50) between the two front screw columns, 0.3 mm of play
    h = d.floor_top + 6
    out += [box(-10, 10, -50 - 4 - FIT - 2, -50 - 4 - FIT, z, h), box(-10, 10, -50 + 4 + FIT, -50 + 4 + FIT + 2, z, h)]
    out += [box(min(s * (13 + FIT), s * 17), max(s * (13 + FIT), s * 17), -52, -48, z, h) for s in (-1, 1)]
    out += [cyl(x, y, z, d.strap_z, 10) for x, y in d.strap_xy]
    out += [cyl(x, y, d.foot_gap, d.deck_bot, 11) for x, y in d.head_xy]
    # web between column and wall, 4 mm wide: without it the slender columns bend under a load on an arm
    for x, y in d.head_xy:
        r = math.hypot(x, y)
        out.append(Rot(0, 0, math.degrees(math.atan2(y, x))) * box(r + 4, d.r_in + 1, -2, 2, z, d.deck_bot - 0.5))
    return out


def base_body(p, d, indices, decor=True):
    """Base body with the arms of the given indices. decor=False leaves out spiral grooves and engraving (for the FEM)."""
    z0 = d.foot_gap
    shell = cyl(0, 0, z0, d.joint, 2 * d.r_out)
    shell = fillet(shell.edges().group_by(Axis.Z)[0], 4)
    one = arm(p, d)
    if decor:
        one -= spiral_groove(p, d)
    # recess of the rubber foot and core hole of the thread-forming screw 3 x 10
    one -= [cyl(d.disc_x, d.disc_y, z0 - 1, z0 + 2, 10.2), cyl(d.disc_x, d.disc_y, z0, z0 + 9, 2.5 + CORE_PLAY)]
    body = shell + arms(p, d, one, indices)
    cavity = cyl(0, 0, d.floor_top, d.joint + 1, 2 * d.r_in)
    lead_in = 0.6                                     # chamfer at the rim guides the deck
    cavity += Pos(0, 0, d.joint - lead_in / 2) * Cone(d.r_in, d.r_in + lead_in, lead_in)
    body -= cavity
    body += base_inside(p, d)
    web = d.deck_bot - 6
    # heat-set inserts M3 for the battery straps
    cuts = [cyl(x, y, d.strap_z - 7, d.strap_z + 1, 4.6 + CORE_PLAY) for x, y in d.strap_xy]
    # head screws: access from below, clearance hole in the web, pocket for the retaining washer
    for x, y in d.head_xy:
        cuts += [cyl(x, y, z0 - 1, web, 7), cyl(x, y, web - 1, d.deck_bot + 1, 3.4),
                 cyl(x, y, d.deck_bot - 1, d.deck_bot + 1, 7.5)]
    # flat pad and openings for switch and port, hole for the charge indicator
    pad_lo, pad_hi = d.port_z - p["port_h"] / 2 - 2, d.switch_z + p["switch_h"] / 2 + 2
    cuts += [box(-12, 12, d.pad_y, d.r_out + 1, pad_lo, pad_hi)]
    for w, h, z in ((p["switch_w"], p["switch_h"], d.switch_z), (p["port_w"], p["port_h"], d.port_z)):
        cuts += [box(-w / 2 - 0.2, w / 2 + 0.2, d.r_in - 3, d.r_out + 1, z - h / 2 - 0.2, z + h / 2 + 0.2)]
    cuts += [Pos(12.5, d.r_out, d.port_z) * Rot(90, 0, 0) * Cylinder(2.1, 20)]
    body -= cuts + vent_tools(d)
    if decor:
        body -= note_tool(z0)
    return body


def floor_slots(base, d):
    """(area, width) of every elongated opening in a horizontal section through the floor above the engraving."""
    z = base.bounding_box().min.Z + (NOTE_DEPTH + d.floor_top - d.foot_gap) / 2
    out = []
    for f in section(base, section_by=Plane.XY.offset(z)).faces():
        for w in f.inner_wires():
            size = w.bounding_box().size
            if max(size.X, size.Y) > 1.5 * min(size.X, size.Y):   # round bores are filled by screws and feet
                out.append((abs(Face(w).area), min(size.X, size.Y)))
    return out


def wall_slots(base):
    """(area, width) of every upright slot in the wall, from the two half cylinders at its ends (radius, axis height)."""
    ends = {}
    for f in base.faces().filter_by(GeomType.CYLINDER):
        ax, c = f.axis_of_rotation, f.center()
        n, q = ax.direction, ax.position
        if abs(n.Z) < 1e-6 and abs(q.X * n.Y - q.Y * n.X) < 0.01:   # horizontal axis through the centre line
            ends.setdefault(round(math.degrees(math.atan2(c.Y, c.X)), 1), []).append((q.Z, f.radius))
    out = []
    for e in ends.values():
        z, r = [q[0] for q in e], e[0][1]
        if max(z) - min(z) > r:
            out.append(((max(z) - min(z)) * 2 * r + math.pi * r ** 2, 2 * r))
    return out


def base_metrics(p, part, d):
    """Arms, ventilation and feet, measured on the base body and the rubber feet."""
    base = part["K01"][0]
    # everything outside the wall: one piece per arm, neighbours in order of their angle
    outside = base - cyl(0, 0, -1, d.joint + 1, 2 * (d.r_out + 0.3))
    limbs = sorted((q for q in outside.solids() if q.volume > 500), key=lambda q: math.atan2(q.center().Y, q.center().X))
    inlet, outlet = floor_slots(base, d), wall_slots(base)
    low = [s.bounding_box().min.Z for s in part["K02"]]
    return {
        "arm_count": len(limbs),
        "arm_gap_min_mm": min(a.distance_to(b) for a, b in zip(limbs, limbs[1:] + limbs[:1])),
        "vent_inlet_area_mm2": sum(a for a, _ in inlet),
        "vent_outlet_area_mm2": sum(a for a, _ in outlet),
        "vent_slot_width_max_mm": max(w for _, w in inlet + outlet),
        "foot_plane_deviation_mm": max(low) - min(low),
    }


def fem(p, part):
    """Arm strength and heat in the base body: heat with half the ventilation (worst case), heat_full with all of it."""
    v = vent_conductance(p, part, dims(p))
    return [fem_arm(p), fem_heat(p, part, "heat", v / 2), fem_heat(p, part, "heat_full", v)]


def rear_part(d, w, h, z, depth):
    """Housing for a cut-out w x h in the rear wall: frame outside, body inside, two snap lugs behind the wall."""
    s = box(-w / 2 - 1, w / 2 + 1, d.pad_y, d.pad_y + 1, z - h / 2 - 1, z + h / 2 + 1)
    s = fillet(s.edges().filter_by(Axis.Y), 1)
    s += box(-w / 2, w / 2, d.pad_y - depth, d.pad_y, z - h / 2, z + h / 2)
    y = math.sqrt(d.r_in ** 2 - (w / 2 + 1) ** 2) - 0.1        # inside of the round wall at the outer edge of the lug
    return s + [box(min(a, b), max(a, b), y - 2.5, y, z - 1.5, z + 1.5) for a, b in ((-w / 2 - 0.9, 0), (0, w / 2 + 0.9))]


def rear_switch(p, d):
    """Changeover rocker switch: two poles (rows), three contacts each (columns)."""
    w, h, y = p["switch_w"], p["switch_h"], d.pad_y
    s = rear_part(d, w, h, d.switch_z, 14)
    a, b = w / 2 - 1.5, h / 2 - 1.5                             # pocket for the rocker
    s -= box(-a, a, y - 4, y + 2, d.switch_z - b, d.switch_z + b)
    a, b = a - 0.3, b - 0.3
    rocker = make_face(Polyline((-a, y - 4.5), (a, y - 4.5), (a, y - 2), (0, y - 1.2), (-a, y + 0.9), close=True))
    s += Pos(0, 0, d.switch_z - b) * extrude(rocker, 2 * b, dir=(0, 0, 1))
    for z in d.sw_rows:
        s += [box(x - 1, x + 1, y - d.inside_depth, y - 13, z - 0.4, z + 0.4) for x in (-d.sw_s, 0, d.sw_s)]
    return s


def rear_port(p, d):
    """USB-C panel socket with strain relief at the back."""
    w, h, y, z = p["port_w"], p["port_h"], d.pad_y, d.port_z
    s = rear_part(d, w, h, z, 16)
    s += box(-min(w - 2, 8) / 2, min(w - 2, 8) / 2, y - d.inside_depth, y - 15, z - (h - 1) / 2, z + (h - 1) / 2)
    sw, sh = min(8.9, w - 1), min(3.2, h - 0.8)                 # opening of the USB-C socket
    s -= extrude(Plane(origin=(0, y + 2, z), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * RectangleRounded(sw, sh, sh / 2 - 0.05), 8.5)
    return s + box(-sw / 2 + 1.2, sw / 2 - 1.2, y - 7, y - 1, z - 0.35, z + 0.35)


def battery_pack(p, d):
    """Pack with rounded edges and two sockets at the +x end: output at -y, charging input at +y."""
    x1, x2 = d.batt_x - p["batt_l"] / 2, d.batt_x + p["batt_l"] / 2
    pack = box(x1, x2, -p["batt_w"] / 2, p["batt_w"] / 2, d.seat, d.batt_top)
    pack = fillet(pack.edges().filter_by(Axis.Z), 4)
    pack = fillet(pack.edges().group_by(Axis.Z)[0] + pack.edges().group_by(Axis.Z)[-1], 1)
    return pack - [box(x2 - 6, x2 + 1, y - 4.6, y + 4.6, d.plug_z - 1.7, d.plug_z + 1.7) for y in (-d.plug_y, d.plug_y)]


def power_board(d):
    """Charging board 26 x 20 mm, upright in the tray of the base body. Parts on both sides touch the tray walls.
    One drop of silicone in the tray secures it upwards."""
    y, z = -50, d.floor_top
    b = box(-13, 13, y - 0.8, y + 0.8, z, z + 20)
    b += box(-9, -1, y - 4, y, z + 1, z + 7) + box(2, 9, y - 4, y, z + 1, z + 7)     # inductor, capacitor
    b += box(-6, 6, y, y + 4, z + 1, z + 7)                                          # charging circuit with cooling pad
    return b + box(-6, 6, y, y + 4, z + 13.5, z + 18.5)                              # connector for the leads


def cable_set(p, d):
    """All leads as one component. Two-core leads 2.4 mm, sensor and indicator leads 1 mm.
    Pole 1 of the switch: pack output - cut-out +x - switch - connector - Pi. Pole 2: charging port - power board -
    switch - cut-out -x - pack input. Either pole 1 or pole 2 is closed, never both.
    The slack of 150 mm for lifting off the head is not drawn, it lies between pack and power board."""
    x2 = d.batt_x + p["batt_l"] / 2
    top, zl, w2 = d.batt_top, d.plug_z, 2.4
    zc = top + 2                                      # leads on the pack, middle of the cut-outs
    zh = d.strap_z + d.strap_t + w2 / 2 + 0.1         # leads above the straps
    lane = p["batt_w"] / 2 + w2                       # leads beside the pack
    y_sw, y_t = d.pad_y - d.inside_depth - 0.1, d.pad_y - d.inside_depth - 3     # behind switch and port
    lo, hi = d.sw_rows
    s = d.sw_s
    y_b, z_b = -45.9, d.floor_top + 16                # connector of the power board
    # angled plugs at the pack
    out = [box(x2 + 0.1, x2 + 11, y - 5, y + 5, zl - 4, zl + 4) + box(x2 - 5, x2 + 0.2, y - 4.3, y + 4.3, zl - 1.4, zl + 1.4)
           for y in (-d.plug_y, d.plug_y)]
    xa, xf, yp = x2 + 4, x2 + 8.5, d.plug_y
    # pole 1
    out.append(wire([(xa, -yp, zl + 3.9), (xa, -yp, zh), (17.5, -yp, zh), (17.5, -14, zh), (10, -14, zc), (10, -10.1, zc)], w2))
    out.append(wire([(10, 10.1, zc), (10, lane, zc), (s, y_t, hi), (s, y_sw, hi)], w2))
    x_usb, zu, zp = d.pi_x + 15, d.pi_board_bot - 1.5, d.pi_board_bot + 0.9
    out.append(wire([(0, y_sw, hi), (0, y_t, hi), (0, y_t, zp), (17.5, y_t, zp), (17.5, -12, zp), (17.5, -12, zu),
                     (x_usb + 9, -12, zu)], w2)
               + box(x_usb + 0.1, x_usb + 10, -16, -8, zu - 2, zu + 2)             # micro-USB plug of the Pi
               + box(13.5, 21.5, 6, 18, zp - 2.5, zp + 2.5))                       # plug connector, opened with the head
    # pole 2
    out.append(wire([(-3, y_sw, d.port_z), (-3, lane, d.port_z), (-3, lane, zc), (-3, -lane, zc), (-3, -lane, z_b), (-3, y_b, z_b)], w2))
    out.append(wire([(3, y_b, z_b), (3, -lane, z_b), (3, -lane, zc), (3, lane, zc), (0, y_t, lo), (0, y_sw, lo)], w2))
    out.append(wire([(-s, y_sw, lo), (-s, y_t, lo), (-10, lane, zc), (-10, 10.1, zc)], w2))
    out.append(wire([(-10, -10.1, zc), (-10, -25, zc), (-10, -25, zh), (xf, -25, zh), (xf, yp, zh), (xf, yp, zl + 3.9)], w2))
    # temperature sensor to the pin header of the Pi, charge indicator to the power board
    out.append(wire([(-17, 0, top + 4.05), (-17, 0, zh), (d.pi_x - 13.7, 0, zh),
                     (d.pi_x - 13.7, 0, d.pi_board_bot - 0.05)], 1))
    out.append(wire([(d.led_x, d.pad_y - 7.1, d.port_z), (d.led_x, lane, d.port_z), (0, lane, d.port_z), (0, lane, top + 0.6),
                     (0, -lane, top + 0.6), (0, -lane, z_b), (0, y_b, z_b)], 1))
    return Part() + out


def head_leads(p, d):
    """Leads of microphone, infrared LEDs and light board, 1 mm. All pass the lead slot in the deck to the pin header."""
    f = cam_frame(p, d)
    at = lambda u, v, w: tuple(f.from_local_coords(Vector(u, v, w)))
    zu, low, x = d.pi_board_bot - 1.5, d.joint + 1.5, d.lead_x
    header = d.pi_x - 13.7
    mic_y = mouth_back(d) + 5.05
    out = [wire([(0, mic_y, d.mouth_z), (0, -42, d.mouth_z - 4), (x - 2, -42, d.mouth_z - 14), (x - 2, -40, d.joint + 8), (x - 2, -40, zu),
                 (x - 2, -42.7, zu), (header - 1.6, -42.7, zu), (header - 1.6, -20, zu), (header, -20, zu), (header, -20, d.pi_board_bot - 0.05)], 1),
           wire([(4, -14, d.light_z - 0.05), (4, -14, low), (7.2, -24, low), (x, -37, low), (x + 2, -40, low), (x + 2, -40, zu - 1.2),
                 (x + 2, -43.8, zu - 1.2), (header - 1.6, -43.8, zu - 1.2), (header - 1.6, -16, zu - 1.2), (header, -16, zu), (header, -16, d.pi_board_bot - 0.05)], 1)]
    for s in (-1, 1):
        u = s * d.led_u
        out.append(wire([at(u, 0, d.w_boss - 3.35), at(u, 0, -22), (s * 29, -39, low), (s * 29, -12, low), (s * 20, -6.5, low),
                         (s * 20, -6.5, d.light_z - 0.05)], 1))
    return Part() + out


def zones(part, d, vent, r_more=0.0):
    """Conductances in W/K of the two air zones, areas measured on the parts: below the deck to the room, head to the
    room, between both. U = 3.4 / 3.45 / 2.9 W/m2K for wall, head and deck beside the heat spreader, floor 0.016 W/K,
    vent in W/K, r_more = additional outer resistance in m2K/W (blanket)."""
    base = 2 * hits(part["K01"][0], (0, 0, d.joint - 1), (1, 0, 0))[-1]
    a_wall = math.pi * base * part["K01"][0].bounding_box().size.Z * 1e-6
    a_head = max(f.area for f in part["K12"][0].faces()) * 1e-6
    a_plate = part["K38"][0].volume / part["K38"][0].bounding_box().size.Z
    a_deck = (math.pi / 4 * part["K17"][0].bounding_box().size.X ** 2 - a_plate) * 1e-6
    return a_wall / (1 / 3.4 + r_more) + 0.016 + vent, a_head / (1 / 3.45 + r_more), 2.9 * a_deck


def two_zones(q1, q2, g):
    """Excess air temperatures (K) below the deck and in the head for the heat q1, q2 in W.
    q1 = g1 T1 + gd (T1 - T2), q2 = g2 T2 + gd (T2 - T1)"""
    g1, g2, gd = g
    n = (g1 + gd) * (g2 + gd) - gd ** 2
    return (q1 * (g2 + gd) + q2 * gd) / n, (q2 * (g1 + gd) + q1 * gd) / n


def pack_rise(part, loss):
    """Excess of the pack over the air around it: 6 W/m2K on its surface without the area under the foam strips."""
    covered = sum(s.bounding_box().size.X * s.bounding_box().size.Y for s in part["K43"])
    return loss / (6 * (part["K07"][0].area - covered) * 1e-6)


def heat_sources(p):
    """(Pi, microphone and sensor, pack, rest of the head) in W. 0.3 W of the stream power arise in the camera,
    the pack loses 15 % of what it delivers / 0.85."""
    use = p["p_pi"] + p["p_stream"] + p["p_light"] + p["p_ir"] + p["p_mic"]
    cam = min(0.3, p["p_stream"])
    return p["p_pi"] + p["p_stream"] - cam, p["p_mic"], use / 0.85 - use, cam + p["p_light"] + p["p_ir"]


def power_metrics(p, part, d, m):
    """Current, temperatures, plug space, access and straps of the power supply. m holds the metrics so far."""
    out = {}
    # A-05: Pi peak 1.4 A plus the other consumers at 5 V
    out["calc_supply_current_a"] = 1.4 + (p["p_stream"] + p["p_light"] + p["p_ir"] + p["p_mic"]) / 5
    # A-08: 59 % of the Pi heat stays below the deck
    vent = vent_conductance(p, part, d)
    pi, small, loss, head = heat_sources(p)
    g = zones(part, d, vent)
    out["calc_battery_temp_c"] = 25 + two_zones(0.59 * pi + small + loss, 0.41 * pi + head, g)[0] + pack_rise(part, loss)
    # A-09: 15 % of the charging power as loss in the pack, everything else off
    loss = 0.15 * p["charge_power"]
    out["calc_charge_battery_temp_c"] = 25 + two_zones(loss, 0, g)[0] + pack_rise(part, loss)
    # A-46: from the end face of the pack to the wall at the height of the plugs
    base, x2 = part["K01"][0], part["K07"][0].bounding_box().max.X
    out["battery_plug_space_mm"] = min(hits(base, (x2, y, d.plug_z), (1, 0, 0))[0] for y in (-12, -6, 0, 6, 12))
    # A-47: free width between the two rear arms at the height of the port, from the wall to the arm tips
    z = centre(part["K11"][0]).Z
    wide = []
    for k in range(12):
        y = d.r_out + 1 + k * (p["arm_span"] / 2 - d.r_out) / 12
        h = [hits(base, (0, y, z), (s, 0, 0)) for s in (-1, 1)]
        if all(h):
            wide.append(h[0][0] + h[1][0])
    out["rear_access_width_mm"] = min(wide)
    # A-50: ten times the weight of the pack. Screws: inserts 250 N each. Strap: half the load in the middle of a
    # beam between the screws, 45 MPa
    load = part["K07"][0].volume * 1e-9 * DENSITY["K07"] * 9.81 * 10
    s = part["K08"][0].bounding_box().size
    bend = load / len(part["K08"]) * span(part["K09"], "Y") / 4 / (s.X * s.Z ** 2 / 6)
    out["calc_battery_strap_safety"] = min(len(part["K09"]) * 250 / load, 45 / bend)
    return out


def fem_arm(p):
    """Case arm: 50 N at two opposite arm tips, one downwards and one sideways, so one case covers both directions.
    The arms are far apart and the columns between them are fixed, so they hardly influence each other."""
    d = dims(p)
    zc = d.foot_gap + 0.35 * p["curl_d"]
    body = base_body(p, d, (0, ARMS // 2), decor=False)
    last = []
    for i, down in ((0, True), (ARMS // 2, False)):
        a, (fx, fy) = d.arm_angles[i], d.foot_xy[i]
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        x, y = fx + c * d.disc_t / 2, fy + s * d.disc_t / 2      # middle of the outer face of the disc
        # small load pad, projects 0.5 mm so that the force has a face of its own
        body += Pos(x, y, 0) * Rot(0, 0, a) * box(-3, 0.5, -4, 4, zc - 4, zc + 4)
        last.append({"box": [x - 6, y - 6, zc - 5, x + 6, y + 6, zc + 5],
                     "force": [0, 0, -50] if down else [-50 * s, 50 * c, 0]})
    return {
        "name": "arm", "title": "Arms under 50 N at the tip, downwards and sideways",
        "solid": [{"form": body, "e": 2000, "nu": 0.38, "yield_strength": 45}],
        "mesh": 5,
        "fixed": [{"box": [x - 6, y - 6, d.deck_bot - 1.1, x + 6, y + 6, d.deck_bot + 0.1], "axes": "xyz"} for x, y in d.head_xy],
        "last": last,
        "assumption": "PETG solid, E = 2000 MPa. Held only at the top of the four screw columns where the head is clamped, "
                      "no support by feet or deck. Wall, floor and vent slots modelled, the six unloaded arms, the spiral "
                      "grooves and the engraving left out."}


def vent_conductance(p, part, d):
    """W/K carried away by the vents: 0.09 W/K at 757 mm2 of free area (analysis), scaled with the measured area.
    Gap under the floor, inlets and outlets in series."""
    base = part["K01"][0]
    gap = 2 * math.pi * d.r_out * base.bounding_box().min.Z
    inlet, outlet = (sum(a for a, _ in q) for q in (floor_slots(base, d), wall_slots(base)))
    return 0.09 / 757 / math.sqrt(1 / gap ** 2 + 1 / inlet ** 2 + 1 / outlet ** 2)


def fem_heat(p, part, name, vent):
    """Heat conduction in the base body with pack, Pi, heat spreader and deck, vents with vent W/K.
    The solver knows no volume sources. A source is therefore a cavity in the body, its faces get the heat flow as a film
    against 10000 K with a tiny coefficient (error below 0.3 %). The head is the room above the deck at the air
    temperature of the two-zone balance."""
    d = dims(p)
    pi_w, small, loss, head = heat_sources(p)
    t_head = 25 + two_zones(0.59 * pi_w + small + loss, 0.41 * pi_w + head, zones(part, d, vent))[1]
    n = 24                                            # flat outer faces, so that a box catches each one alone
    shell = Pos(0, 0, d.foot_gap) * extrude(RegularPolygon(d.r_out, n, major_radius=False), d.joint - d.foot_gap)
    shell -= cyl(0, 0, d.floor_top, d.joint + 1, 2 * d.r_in)
    deck = cyl(0, 0, d.deck_bot, d.joint, 2 * d.r_in)
    spreader = heat_spreader(d)
    pack = box(d.batt_x - p["batt_l"] / 2, d.batt_x + p["batt_l"] / 2, -p["batt_w"] / 2, p["batt_w"] / 2, d.seat, d.batt_top)
    pi = box(d.pi_x - 15, d.pi_x + 15, -32.5, 32.5, d.pi_bot, d.spreader_bot)
    zb, zp = (d.seat + d.batt_top) / 2, (d.pi_bot + d.spreader_bot) / 2
    # source in the pack: six slim upright rods, so that heat can still pass through the pack between them
    rods = [[x - 2, y - 2, zb - 7, x + 2, y + 2, zb + 7] for x in (d.batt_x + k * p["batt_l"] / 3 for k in (-1, 0, 1))
            for y in (-p["batt_w"] / 4, p["batt_w"] / 4)]
    # small measuring cavity just below the top of the pack under the Pi, where it is hottest (checked with an independent
    # finite-volume calculation). The highest temperature marks it as "inner"
    xs = (d.batt_x + d.pi_x) / 2
    spot = [xs - 2, -2, d.batt_top - 3, xs + 2, 2, d.batt_top - 1]
    chip = [d.pi_x - 10, -20, zp - 2, d.pi_x + 10, 20, zp + 2]
    bx = lambda b: box(b[0], b[3], b[1], b[4], b[2], b[5])
    # vents as eight cooled columns in the free air around the pack
    rv, zv = 5, (d.seat + 3, d.deck_bot - 4)
    at = [(sx * 54, 0) for sx in (-1, 1)] + [(x, sy * 47) for x in (-25, 0, 25) for sy in (-1, 1)]
    cold = [cyl(x, y, *zv, 2 * rv) for x, y in at]
    air = cyl(0, 0, d.floor_top, d.deck_bot, 2 * d.r_in) - [pack, pi, spreader] - cold
    pack = pack - [bx(b) for b in rods] - bx(spot)
    pi = pi - bx(chip)
    a_v = sum(c.area for c in cold) * 1e-6
    # vent W/K refer to the mean air temperature. The air around a column (cell radius rc) already has a resistance of its
    # own, for evenly spread heat: (b^4 ln(b/a) / (b^2-a^2)^2 - (3b^2-a^2) / (4(b^2-a^2))) / (2 pi lambda l). It is
    # deducted, so that air and film together give the stated value
    lv = zv[1] - zv[0]
    rc = math.sqrt(air.volume / len(at) / lv / math.pi + rv ** 2)
    k = rc ** 2 - rv ** 2
    r_air = (rc ** 4 * math.log(rc / rv) / k ** 2 - (3 * rc ** 2 - rv ** 2) / (4 * k)) / (2 * math.pi * 0.12 * lv * 1e-3)
    film = 1 / (1 / vent - r_air / len(at))           # W/K of all columns together
    grow = lambda b, e=0.1: [v - e for v in b[:3]] + [v + e for v in b[3:]]
    hot = 10000
    a_rods, a_chip = sum(bx(b).area for b in rods) * 1e-6, bx(chip).area * 1e-6
    side = []
    for f in shell.faces().filter_by(lambda f: f.geom_type == GeomType.PLANE and abs(f.normal_at().Z) < 0.1):
        b = f.bounding_box()
        side.append(grow([*b.min, *b.max]))
    r = d.r_in + 0.2
    return {
        "name": name, "kind": "heat", "title": f"Base body in operation, vents {1000 * vent:.0f} mW/K", "mesh": 6,
        "solid": [{"form": shell, "lambda": 0.2}, {"form": deck, "lambda": 0.2}, {"form": spreader, "lambda": 200},
                  {"form": pack, "lambda": 1.0}, {"form": pi, "lambda": 2.0}, {"form": air, "lambda": 0.12}],
        "margin": [
            {"box": side, "t": 25, "alpha": 9},
            {"box": [-80, -80, d.foot_gap - 0.1, 80, 80, d.foot_gap + 0.1], "t": 25, "alpha": 1.2},
            {"box": [[x - rv - 0.1, y - rv - 0.1, zv[0] - 0.1, x + rv + 0.1, y + rv + 0.1, zv[1] + 0.1] for x, y in at],
             "t": 25.01, "alpha": film / a_v},        # 0.01 K apart, so that "outer" is the housing only
            {"box": [-r, -r, d.joint - 0.1, r, r, d.joint + 0.1], "t": t_head, "alpha": 6},
            {"box": grow(chip), "t": hot, "alpha": (pi_w + small) / a_chip / (hot - 60)},
            {"box": [grow(b) for b in rods], "t": hot, "alpha": loss / a_rods / (hot - 40)},
            {"box": grow(spot), "t": hot + 1, "alpha": 1e-6}],
        "assumption": "Room 25 °C, outside 9 W/(m² K), floor over the 3 mm gap 1.2 W/(m² K), inner air as a solid with "
                      f"0.12 W/(m K), head air {t_head:.1f} °C from the two-zone balance, pack 1 W/(m K). Vents as eight cooled "
                      "columns, resistance of the air around them deducted. Arms, posts, straps and slots left out. "
                      "Inner temperature = top of the pack under the Pi, its hottest spot, outer = wall and floor."}


def head_shell(p, d):
    """Translucent shell with eight insert bosses. Prints on its rim, the bosses start on the print bed."""
    above = box(-d.a - 5, d.a + 5, -d.a - 5, d.a + 5, d.joint, p["total_h"] + 5)
    head = (ell(d, 0) - ell(d, -d.t)) & above
    # hole 1.2 mm deeper than the insert for displaced plastic and the screw tip, 2 mm of roof above it
    hole_h = 6 + 1.2
    boss_h = hole_h + 2
    rb = math.hypot(*d.head_xy[0])
    boss = cyl(rb, 0, d.joint, d.joint + boss_h, 10) + box(rb, d.r_out + 5, -5, 5, d.joint, d.joint + boss_h)
    bosses = [(Rot(0, 0, math.degrees(math.atan2(y, x))) * boss) & ell(d, -d.t / 2) for x, y in d.head_xy + d.deck_xy]
    head += bosses
    cuts = [cyl(x, y, d.joint - 1, d.joint + hole_h, 4.6 + CORE_PLAY) for x, y in d.head_xy + d.deck_xy]
    cuts += [cyl(x, y, d.joint - 1, d.joint + 0.4, 5.4) for x, y in d.head_xy + d.deck_xy]   # takes the melted rim
    cuts += [cam_frame(p, d) * shell_opening(d)]
    cuts += [eye_frame(d, s) * Cylinder(d.eye_d / 2 + FIT, 20) for s in (-1, 1)]
    cuts += [cheek_frame(d, s) * Cylinder(d.cheek_d / 2 + FIT, 20) for s in (-1, 1)]
    cuts += [extrude(mouth_shape(d, FIT), d.a + 10)]        # towards -y
    return head - cuts


def button(d, frame, dia, flange, crown):
    """Domed disc in a hole of the head shell with a flange behind it, flat back as print face. The dome ends flush
    with the shell, so no edge projects. Held outwards by the flange, inwards by a dot of glue."""
    back = -(d.t + (flange / 2) ** 2 / (2 * (d.a - d.t)) + 2)
    drop = (dia / 2) ** 2 / (2 * d.a)                 # crown = height over the shell, drop = fall of the shell to the disc edge
    r = ((dia / 2) ** 2 + (crown + drop) ** 2) / (2 * (crown + drop))
    rim = (frame * cyl(0, 0, back, 5, flange)) & ell(d, -d.t - SKIN)
    return rim + frame * (cyl(0, 0, back, 8, dia) & (Pos(0, 0, crown - r) * Sphere(r)))


def eyes(d):
    """Black eyes. Two shallow recesses each, filled with white acrylic paint, are the sparkle, on the same side in both."""
    out = []
    for s in (-1, 1):
        f, e = eye_frame(d, s), None
        e = button(d, f, d.eye_d, d.eye_flange, 1.8)
        for u, v, dia in ((-3.6, 3.8, 6), (3.4, -3.6, 3)):
            at = f.from_local_coords(Vector(0, 0, 0)) + Vector(1, 0, 0) * u + Vector(0, 0, 1) * v
            fr = face_frame(d, at.X, at.Z)
            # recess 0.6 mm deep: dome height at this distance from the centre is about 1.8 - 1.6 mm
            h = 1.8 - (u * u + v * v) / (2 * 27)
            e -= fr * cyl(0, 0, h - 0.6, 5, dia)
        out.append(e)
    return out


def cheeks(d):
    return [button(d, cheek_frame(d, s), d.cheek_d, d.cheek_flange, 0.8) for s in (-1, 1)]


def mouth_and_mic(p, d):
    """Mouth flush with the shell, flange and pad inside, flat back as print face. Five sound channels fan out from
    a chamber in the back to the smile. The foam ring around the chamber seals against the microphone board."""
    yb, mw, mh = mouth_back(d), p["mic_w"], p["mic_h"]
    behind = box(-40, 40, -d.a - 10, yb, d.mouth_z - 30, d.mouth_z + 30)
    flange = extrude(mouth_shape(d, 2), d.a + 10) + \
        box(-mw / 2, mw / 2, -d.a - 10, yb, d.mouth_z - mh / 2, d.mouth_z + mh / 2)
    mouth = (flange & ell(d, -d.t - SKIN) & behind) + (extrude(mouth_shape(d, 0), d.a + 10) & ell(d, 0) & behind)

    ring_od, ring_id, ring_t = 7, 4, 1                 # foam compressed from 1.5 mm to 1 mm
    zr = d.mouth_z - mh / 2 + ring_od / 2 + 0.5        # ring stays inside the edge of the board
    along = lambda x, z, y1, y2, dia: Pos(x, (y1 + y2) / 2, z) * Rot(90, 0, 0) * Cylinder(dia / 2, y2 - y1)
    y_ring, y_cham = yb - ring_t, yb - ring_t - 2
    cuts = [along(x, z, yb - 5, yb + 5, 1.6 + CORE_PLAY) for x, z in mic_screws(p, d)]   # M2, thread-forming
    cuts += [along(0, zr, y_ring, yb + 5, ring_od), along(0, zr, y_cham, yb + 5, ring_id)]
    r_arc = 17                                         # centre line of the smile, see mouth_shape
    z_arc = d.mouth_z + r_arc * (1 + math.sin(math.radians(35))) / 2
    for k in range(-2, 3):
        x = 3 * k                                      # pitch at the front, inside they meet in the chamber
        z = z_arc - math.sqrt(r_arc ** 2 - x ** 2)
        a = Vector(0.2 * x, y_cham + 0.5, zr)
        b = Vector(x, -r_ell(d, 0, z), z)
        n = (b - a).normalized()
        cuts.append(Plane(origin=a, z_dir=n) * cyl(0, 0, 0, (b - a).length + 3, SOUND_D))
    mouth -= cuts

    # board with the microphone port facing the chamber, component can at the back
    mic = box(-mw / 2, mw / 2, yb, yb + 1.6, d.mouth_z - mh / 2, d.mouth_z + mh / 2) + \
        box(-mw / 2 + 4.5, mw / 2 - 4.5, yb + 1.6, yb + 5, d.mouth_z - mh / 2 + 2, d.mouth_z + mh / 2 - 2)
    mic -= [along(x, z, yb - 5, yb + 5, 2.2) for x, z in mic_screws(p, d)]
    mic -= along(0, zr, yb - 1, yb + 1.6, 1)
    return {"K13": mouth, "K15": mic, "K44": along(0, zr, y_ring, yb, ring_od) - along(0, zr, y_ring - 1, yb + 1, ring_id)}


SOUND_D = 1.5    # sound channels in the mouth, prints open with a 0.4 mm nozzle


def sound_hole_d(part, d):
    """Largest diameter of the sound channels: cylinder faces under 4 mm that reach the front half of the mouth.
    The microphone screw holes and the chamber end before it."""
    if not part.get("K13"):
        return 0
    mouth = part["K13"][0]
    bb = mouth.bounding_box()
    return max((2 * f.radius for f in mouth.faces().filter_by(GeomType.CYLINDER)
                if f.radius < 2 and f.bounding_box().min.Y < bb.min.Y + 1.5), default=0)


def electronics_metrics(p, part, d):
    """A-59: board to air and through the deck, areas of heat spreader and board from the parts. Film coefficients from the
    analysis: free plate 7, board 10, through the deck 5.5 W/m2K. 1.5 K in the thermal pad, 10 K from board to processor."""
    pi, small, loss, head = heat_sources(p)
    below = two_zones(0.59 * pi + small + loss, 0.41 * pi + head, zones(part, d, vent_conductance(p, part, d)))[0]
    top = lambda s: max(f.area for f in s.faces().filter_by(GeomType.PLANE) if abs(f.normal_at().Z) > 0.9) * 1e-6
    plate, board = top(part["K38"][0]), 65 * 30e-6
    g = 7 * (plate - board) + 10 * board + 5.5 * plate
    return {"calc_pi_temp_c": 25 + below + pi / g + 1.5 + 10}


def view_cone(p, d, w1, w2, half=1.5):
    """Field of view between two depths in front of the lens: 102 x 67 degrees, entrance pupil 3 mm."""
    f, tu, tv = cam_frame(p, d), math.tan(math.radians(51)), math.tan(math.radians(33.5))
    q = [Pos(d.cam_x, 0, w) * Rectangle(2 * (half + w * tu), 2 * (half + w * tv)) for w in (w1, w2)]
    return f * loft(q)


def camera_metrics(p, part, d):
    """View, slider, infrared light, temperature and tool access of the camera module."""
    out, f = {}, cam_frame(p, d)
    vol = lambda s: s.volume if s else 0.0
    # A-24: everything opaque inside the field of view up to 80 mm in front of the lens
    cone = view_cone(p, d, 0.05, 80)
    out["view_cone_blocked_mm3"] = sum(vol(cone & q) for k in ("K01", "K02", "K12", "K23", "K24", "K27", "K28") for q in part[k])
    # share of the field of view that the slider covers, thin slice in the middle of the leaf
    slab = view_cone(p, d, d.w_slider + 0.7, d.w_slider + 0.8)
    out["shutter_cover_pct"] = round(100 * vol(slab & part["K24"][0]) / slab.volume, 3)
    # A-26: two LEDs with 30 mW each in a cone of 35 degrees at 0.3 W, far mattress corner, cosine of the incidence
    sr = 2 * math.pi * (1 - math.cos(math.radians(35)))
    side = max(abs(centre(q).X) for q in part["K28"])
    r = Vector(600 + side, p["cot_distance"] + 600, p["mount_drop"]).length
    out["calc_ir_irradiance_mw_m2"] = len(part["K28"]) * 30 * p["p_ir"] / 0.3 / sr / (r * 1e-3) ** 2 * p["mount_drop"] / r
    # A-11: camera 0.3 W and infrared LEDs 0.15 W. Air in the head and room outside in the middle of both, see camera_temp
    out["calc_camera_temp_c"] = camera_temp(p, part, d)
    # A-48: free length behind each bezel screw, deck removed
    back = tuple(f.z_dir * -1)
    free = []
    for q in part["K30"]:
        c = f.to_local_coords(centre(q))
        o = tuple(f.from_local_coords(Vector(c.X, c.Y, d.w_seat - 2.6)))
        h = [t for k in ("K12", "K13", "K14", "K15", "K45", "K27") for s in part[k] for t in hits(s, o, back)[:1]]
        free.append(min(h, default=0))
    out["camera_tool_space_mm"] = min(free)
    return out


def camera_temp(p, part, d):
    """Heat balance of the closed module. Bezel front to the room, hood box to the air in the head: film 8 W/m2K on each
    side (radiation 5, convection 3), 2 mm of PETG with 0.2 W/mK. Hood vents: chimney flow through the measured slots."""
    pi, small, loss, head = heat_sources(p)
    t_head = two_zones(0.59 * pi + small + loss, 0.41 * pi + head, zones(part, d, vent_conductance(p, part, d)))[1]
    f = cam_frame(p, d)
    bezel, hood = part["K23"][0], part["K27"][0]
    a_front = max(q.area for q in bezel.faces().filter_by(GeomType.PLANE)) * 1e-6 + d.open_w * d.open_h * 1e-6
    # outer walls of the hood: section through the box behind the rim times its depth, plus the rear wall
    local = f.location.inverse() * hood
    ring = max(section(local, section_by=Plane.XY.offset(d.w_board - 3)).faces(), key=lambda q: q.area).outer_wire()
    depth = d.w_back - local.bounding_box().min.Z
    a_hood = (ring.length * depth + Face(ring).area) * 1e-6
    u = 1 / (1 / 8 + 0.002 / 0.2 + 1 / 8)
    g1, g2 = u * a_front, u * a_hood
    q = min(0.3, p["p_stream"]) + 0.15 * p["p_ir"] / 0.3
    return 25 + (q + g2 * t_head) / (g1 + g2)


def interior_view(p):
    """The second assembly drawing leaves out the head with its face."""
    return ["K12.1", "K13.1", "K14.1", "K14.2", "K45.1", "K45.2"]


def detail_section(p):
    """Horizontal section through the camera module at the height of the lens."""
    d = dims(p)
    return {"z": p["cam_z"], "pane": [-46, 46, -84, -40],
            "mass": [{"start": [-d.shell_w / 2, -d.lens_r], "end": [d.shell_w / 2, -d.lens_r], "direction": "h", "distance": 14}]}
