"""Baby sock comfort temperature pod.

Design    B1 sealed pod (K01 base, K02 lid, K03 gasket with tethered USB plug, K07 windows, K09 screws),
          B2 electronics (K04 controller, K05 sensors, K06 power module, K08 pads), B3 sock pocket (K10).
Origin    x = 0, y = 0 on the pod mid-planes, z = 0 on the skin-side window face.
Axes      +x USB end and closed pocket end, -x insertion flap, -y controller row, +y battery row, +z away from skin.
Stack     floor (wall) | cavity | base rim | compressed gasket | lid. A skirt under the lid edge stands on the base
          wall as a hard stop, so the gasket compression is set by geometry and not by the screw torque.
Holding   Lid posts hold the controller and inner sensor down; a base post pushes the outer sensor against the lid window.
          Soft gap pads (1.0 mm free, 0.7 mm installed) keep both sensors under preload at the tolerance limits.
          A lid shelf presses on 10 x 10 mm soft foam laminated on the pouch, a second post stands on the protection
          board beside it, so nothing hard is close to the pouch when it swells. The windows go in from inside against a bevelled lip, so they cannot come out, and are
          bonded in the groove around them. Countersunk screws clamp the lid, their heads lie below the surface.
Wiring    K05 is one custom single-layer flex with both sensors, the two I2C pull-ups and the address straps. It runs under
          the controller to its edge pads, each pad occurs once. The controller stands on two bars in K01, the battery leads
          go to its BAT pads. They pass the cradle ribs in notches; a lid post keeps the battery connector down. For
          assembly flex and leads are soldered to the controller first, then the set goes in tilted, USB nose first.
Port      The cable overmould stops at the floor of an open recess 0.4 mm in front of the receptacle. USB_OVERHANG of the
          receptacle over its board is assumed and has to be measured on the purchased module, with the real cable.
Keying    One corner at +x +y is cut at 45 degrees on pod and pocket, so the pod fits the pocket in one of four orientations.
Gasket    build returns K03 as installed. free_seal(p) is the moulded shape with full thickness, it is on the K03 drawing.
          Above the tether K03 also fills the lid edge, where the rounding would leave a thin wedge of lid.
Edges     The vertical edges get edge_radius. The skin-side and lid edges get it as far as the printed wall, the plug
          flange and the sunk screw heads allow (r_lower, r_top in shared), never less than the 2 mm of A-16 at the
          parameter limits. Hollows stay MIN_PRINT_WALL inside the rounded exterior.
Pocket    K10 is drawn in the worn shape. A cover knit formed over the pod is sewn to the sock panel on three sides and is
          closed at +x over the USB port. At -x a flap is sewn to the panel, stands up in front of the opening and is
          tucked into a channel on the cover. The folded hem at its tip catches behind the folded mouth of the channel.
          To take the pod out, lift the mouth and pull the flap at the free strip in front of it. The skin side stays
          one smooth layer. The panel is a cut-out of the sock, which continues around it.
Threads   Screw holes in the base are core holes of 1.1 mm for thread-forming 1.4 mm screws. K09 is drawn with its core
          diameter inside the base, so the formed thread does not count as a collision.
Assumed   Dimensions in the constants below are design choices or unverified module dimensions.
"""
from functools import lru_cache
from itertools import product
from math import atan2, cos, degrees, hypot, inf, pi, radians, sin, sqrt
from build123d import (Align, Axis, Box, Circle, Cone, Cylinder, FilletPolyline, GeomType, Line, Part, Plane, Polyline, Pos, Rectangle,
                       Rot, Text, Vector, chamfer, extrude, fillet, make_face, section, sweep)

# --- purchased parts, dimensions from the specification (unverified until procurement) ---
CTRL = (21.0, 17.8, 5.0)       # K04 envelope
CTRL_PCB = 0.9                 # K04 board thickness, puts the USB-C shell on the specified port axis
USB_SHELL = (7.3, 9.0, 3.2)    # K04 receptacle length, width, height
USB_SHELL_WALL = 0.35          # K04 receptacle sheet thickness
SHIELD = 8.0                   # K04 square radio shield
PACK = (12.0, 4.0)             # K06 width, height (length is a parameter)
SENSOR_H = 1.6                 # K05 total height
SENSOR_CONTACT = (5.0, 0.8)    # K05 raised contact zone: square size, height
WINDOW = 8.0                   # K07 square size
PAD = (6.0, 1.0)               # K08 square size, free thickness of the soft gap pad
SCREW = (1.4, 6.0)             # K09 diameter, length
USB_PLUG_SHELL = 6.65          # metal shell length of a USB-C cable plug, assumed

# --- design choices ---
MIN_PRINT_WALL = 1.2           # smallest printed wall, A-14
GASKET_W = 1.0                 # gasket width = width of the base rim ledge
LEDGE_H = 1.2                  # height of the rim ledge
LIP = (1.0, 1.0)               # lid lip thickness, depth below the base rim
RIB = 1.0                      # cradle rib thickness
CTRL_STOP_H = 1.5              # controller stops above the floor
PACK_STOP_H = 1.5              # battery stops above the battery underside
SCREW_INSET = 2.0              # screw axis from the cavity wall
BOSS_R = 1.9                   # half width of the screw boss
BOSS_FLOOR = 1.0               # closed bottom under the screw hole, shields the electronics
TIP_GAP = 0.3                  # free hole depth under the screw tip
SCREW_PLAY = 0.1               # per side in lid and gasket
POST = 3.0                     # square hold-down posts under the lid
OUTER_POST_L = 6.0             # length of the base post under the outer sensor
TETHER = (4.0, 0.8)            # USB plug tether width, thickness (= groove depth)
PLUG_NOSE = (9.4, 3.6)         # plug nose and port opening width, height
USB_RECESS = (12.8, 7.0)       # recess for the cable overmould: width, height
PORT_PAD_HALF = USB_RECESS[0] / 2 + MIN_PRINT_WALL   # half width of the thickened wall behind the recess

# --- textile ---
POCKET_EASE = 2.0              # clear pocket length and width minus pod
COVER_T = 0.5                  # thin cover knit; fabric_thickness is the layer at the sensing window
FLAP_OVERLAP = 8.0
FLAP_W = 30.0
LAYER_GAP = 0.2                # visible gap between loose textile layers
SEAM_W = 2.5                   # sewn flange of the cover
CHANNEL_SEAM = 1.5             # side and end seams of the flap channel
FLAP_GRIP = 3.0                # flap left free in front of the channel mouth, to pull it out
MOUTH = 2.0                    # folded hem at the channel mouth, the flap hem catches behind it
COVER_R = (3.0, 2.0)           # inner radii of the cover: plan corners, top edge; pod edges are 2 mm or more
STITCH = (1.6, 2.8, 0.4, 0.15) # visible seam thread: length, pitch, width, height above the knit
PANEL_EXTRA = (12.0, 10.0)     # sock panel beyond the pod in x, y

SUBASSEMBLIES = {
    "B1": ["K01", "K02", "K03", "K07", "K09"],
    "B2": ["K04", "K05", "K06", "K08"],
    "B3": ["K10"],
}


# ---------------------------------------------------------------- helpers
def _box(x0, x1, y0, y1, z0, z1):
    """Box from its limits in mm."""
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3)


def _cbox(cx, cy, lx, ly, z0, z1):
    """Box centred on cx, cy with plan size lx, ly between z0 and z1."""
    return _box(cx - lx / 2, cx + lx / 2, cy - ly / 2, cy + ly / 2, z0, z1)




def _edge_offset(radius, wall, side=0.0):
    """Offset a cavity corner needs so MIN_PRINT_WALL remains behind an outer edge of this radius.

    side is the offset already present in the other direction.
    """
    t = radius - wall
    if t <= side:
        return 0.0
    reach = radius - MIN_PRINT_WALL
    return max(0.0, t - sqrt(max(0.0, reach ** 2 - (t - side) ** 2)))


# ---------------------------------------------------------------- shared dimensions
def shared(p):
    """All dimensions used by more than one subassembly."""
    d = {}
    L, W, H = p["pod_length"], p["pod_width"], p["pod_height"]
    w, c = p["wall"], p["fit_clearance"]
    d.update(L=L, W=W, H=H, w=w, c=c)
    # cavity and vertical stack
    d["xi"], d["yi"] = L / 2 - w, W / 2 - w
    d["z_lid"] = H - p["lid_thickness"]
    d["z_rim"] = d["z_lid"] - (p["seal_thickness"] - p["seal_compression"])
    d["ledge"] = w + GASKET_W                       # exterior face to inner ledge face
    # rows in y: side margin, controller seat, separator, battery bay, side margin
    seat_x, seat_y = CTRL[0] + 2 * c, CTRL[1] + 2 * c
    bay_l, bay_w = p["battery_length"] + 2 * c, PACK[0] + 2 * c
    spare = 2 * d["yi"] - seat_y - RIB - bay_w
    margin_c = min(spare, max(spare / 2, _edge_offset(p["edge_radius"], w)))
    if spare - margin_c < 0.05:                     # no sliver rail beside the battery
        margin_c = spare
    # Largest lower edge radius that keeps MIN_PRINT_WALL behind the controller's lower long edge.
    # It limits only the skin-side edge; B1 detailing uses it for the fillet.
    k = w - MIN_PRINT_WALL
    d["r_lower"] = min(p["edge_radius"], w + margin_c + k + sqrt(2 * k * (margin_c + k)),
                       _radius_for_drop(w, TETHER[1] - PLUG_EDGE),
                       _radius_for_drop(TETHER[1], w + CTRL[2] / 2 - PLUG_NOSE[1] / 2 - MIN_PRINT_WALL))   # wall below the port
    d["r_side"] = p["edge_radius"]
    # upper edge: at the rim of a screw head the surface may drop only as far as the head is sunk
    inset = w + SCREW_INSET
    to_side = d["r_side"] - sqrt(2) * (d["r_side"] - inset) if d["r_side"] > inset else inset
    d["r_top"] = min(p["edge_radius"], _radius_for_drop(to_side - HEAD[0] / 2, HEAD_SINK))
    # Above the plug tether the lid edge ends where the rounding leaves MIN_PRINT_WALL; from there on K03 fills the edge
    s = min(d["r_top"], p["lid_thickness"] - MIN_PRINT_WALL)
    d["x_tab"] = L / 2 - d["r_top"] + sqrt(d["r_top"] ** 2 - (d["r_top"] - s) ** 2)
    margin_b = spare - margin_c
    d["cy0"] = -d["yi"] + margin_c
    d["cy1"] = d["cy0"] + seat_y
    d["by0"] = d["cy1"] + RIB
    d["by1"] = d["by0"] + bay_w
    d["ctrl_y"] = (d["cy0"] + d["cy1"]) / 2
    d["pack_y"] = (d["by0"] + d["by1"]) / 2
    d["sep_y"] = d["cy1"] + RIB / 2
    # controller in x: the cable overmould stops at the recess floor x_stop, the receptacle front lies PLUG_GAP behind it
    d["x_stop"] = L / 2 - TETHER[1]
    d["usb_x"] = d["x_stop"] - PLUG_GAP
    d["cx1"] = d["usb_x"] - USB_OVERHANG + c
    d["cx0"] = d["cx1"] - seat_x
    d["ctrl_x"] = (d["cx0"] + d["cx1"]) / 2
    d["usb_z"] = w + CTRL[2] / 2
    # battery centred in x, so all bosses stay clear of its insertion path
    d["bx0"], d["bx1"] = -bay_l / 2, bay_l / 2
    d["pack_z"] = w + _edge_offset(d["r_lower"], w, margin_b)
    # sensing stacks
    tw, sb = p["window_thickness"], p["sensor_board_size"]
    d["tw"], d["sb"] = tw, sb
    d["win_in"] = (-L / 2 + 8, d["cy1"] - c - sb / 2)
    d["win_out"] = (0.0, d["sep_y"])                # above the separator post that supports the sensor
    d["pad_t"] = PAD[1] - PAD_SQUEEZE               # soft pad as installed
    d["sens_in_z"] = tw + d["pad_t"]                # contact face, body extends upwards
    d["sens_out_z"] = H - tw - d["pad_t"]           # contact face, body extends downwards
    # foam on the pouch, clear of the outer sensor and of the PCM
    d["foam_x"] = -p["battery_length"] / 2 + 0.5 + FOAM[0] / 2
    # screws
    sx, sy = d["xi"] - SCREW_INSET, d["yi"] - SCREW_INSET
    d["screws"] = [(ix * sx, iy * sy) for ix in (-1, 1) for iy in (-1, 1)]
    # behind the key corner the screw moves inwards until it is as far from the diagonal face as from a side face
    shift = max(0.0, (KEY + (sqrt(2) - 2) * inset) / 2)
    d["screws"][-1] = (sx - shift, sy - shift)
    d["tip_z"] = H - HEAD_SINK - SCREW[1]
    return d


def _corner_block(d, sx, sy, z0, z1, grow=0.0):
    """Block from the cavity corner to the inner side of a screw boss."""
    x_in, y_in = abs(sx) - BOSS_R - grow, abs(sy) - BOSS_R - grow
    xs, ys = sorted((x_in, d["xi"])), sorted((y_in, d["yi"]))
    if sx < 0:
        xs = [-xs[1], -xs[0]]
    if sy < 0:
        ys = [-ys[1], -ys[0]]
    return _box(*xs, *ys, z0, z1)


# ---------------------------------------------------------------- B1 enclosure
def _base(d):
    """K01: tray, rim ledge, cradles, bosses, port and window seat."""
    w, c, L = d["w"], d["c"], d["L"]
    ext = _exterior(d)
    b = ext - _cbox(0, 0, 2 * L, 2 * L, d["z_rim"], d["H"] + 1)
    # cavity with a full wall behind the rounded edges, plus the room of the two modules
    b -= _plan(d, w, w, d["H"]) & _core(d)
    b -= _box(d["cx0"], d["cx1"], d["cy0"], d["cy1"], w, d["z_rim"] + 1) & _core(d)
    b -= _box(d["bx0"], d["bx1"], d["by0"], d["by1"], d["pack_z"], d["z_rim"] + 1) & _core(d)
    add = _ring(d, w, GASKET_W, d["z_rim"] - LEDGE_H, d["z_rim"])
    # thickened wall around the port, also the +x controller stop
    # full height only as deep as the rim ledge, the stop face ends below the lid lip
    for x, z in ((max(d["xi"] - GASKET_W, d["cx1"]), d["z_rim"]), (d["cx1"], d["z_rim"] - LIP[1] - c)):
        add += _box(x, d["xi"], d["ctrl_y"] - PORT_PAD_HALF, d["ctrl_y"] + PORT_PAD_HALF, w, z)
    # controller cradle
    zc = w + CTRL_STOP_H
    add += _box(d["cx0"] - RIB, d["cx0"], -d["yi"], d["by0"], w, zc)
    if d["cy0"] + d["yi"] > 0.05:
        add += _box(d["cx0"] - RIB, d["cx1"], -d["yi"], d["cy0"], w, zc)
    # bars under the two board ends, the space between them takes the flex tails and battery leads
    r = _routing(d)
    for x in (d["cx0"], d["cx1"] - RIB):
        add += _box(x, x + RIB, d["cy0"], d["cy1"], w, r["board_z"])
    # battery cradle; the separator belongs to both rows
    zb = d["pack_z"] + PACK_STOP_H
    add += _box(min(d["bx0"], d["cx0"]) - RIB, d["xi"], d["cy1"], d["by0"], w, max(zb, zc))
    for x0 in (d["bx0"] - RIB, d["bx1"]):
        add += _box(x0, x0 + RIB, d["cy1"], d["yi"], w, zb)
    if d["yi"] - d["by1"] > 0.05:
        add += _box(d["bx0"] - RIB, d["bx1"] + RIB, d["by1"], d["yi"], w, zb)
    if d["pack_z"] - w > 0.05:
        for x in (d["bx0"] / 2, d["bx1"] / 2):
            add += _cbox(x, d["pack_y"], 2 * RIB, d["by1"] - d["by0"], w, d["pack_z"])
    # stops for the inner sensor board; the separator is the +y stop, the flex tail leaves beside the short +x stop
    x, y = d["win_in"]
    e, zs = d["sb"] / 2 + c, d["sens_in_z"] + SENSOR_H
    add += _box(-d["xi"], x - e, y - SENSOR_STOP / 2, y + SENSOR_STOP / 2, w, zs)
    add += _box(x + e, x + e + RIB, y - e, y - e + SENSOR_STOP, w, zs)
    add += _box(x - SENSOR_STOP / 2, x + SENSOR_STOP / 2, y - e - RIB, y - e, w, zs)
    # post that pushes the outer sensor against its window
    add += _cbox(*d["win_out"], OUTER_POST_L, RIB, w, d["sens_out_z"] - SENSOR_H)
    # bosses hang on the two walls, so the controller corner fits underneath
    for sx, sy in d["screws"]:
        add += _corner_block(d, sx, sy, d["tip_z"] - TIP_GAP - BOSS_FLOOR, d["z_rim"])
    # notches for the inner tail, the outer tail and the battery leads, open to the top for assembly
    add -= _box(d["cx0"] - RIB - 1, d["cx0"] + RIB + 1, r["inner_y"][0] - c, r["inner_y"][1] + c, w, d["H"])
    half = (LEAD[0] + LEAD[1]) / 2 + c
    for x0, x1 in ((r["outer_x"][0] - c, r["outer_x"][1] + c), (r["plug_x"] - half, r["plug_x"] + half)):
        add -= _box(x0, x1, d["cy1"] - 0.01, d["by0"] + 0.01, w, d["H"])
    b += add & ext
    for sx, sy in d["screws"]:
        b -= Pos(sx, sy, d["tip_z"] - TIP_GAP) * Cylinder(
            SCREW_CORE / 2, SCREW[1] + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))
    b -= _place_window(d, _window_seat(d, w + 0.01), False)
    # port, tether groove and the recess for plug flange and cable overmould. The recess runs through the lower edge, so no
    # feather edge remains below it; the free space under the flange takes the fingernail
    cy, uz, xg, xo = d["ctrl_y"], d["usb_z"], d["x_stop"], L / 2 + 1
    b -= _box(d["cx1"] - 0.01, xo, cy - PLUG_NOSE[0] / 2, cy + PLUG_NOSE[0] / 2, uz - PLUG_NOSE[1] / 2, uz + PLUG_NOSE[1] / 2)
    b -= _box(xg, xo, cy - USB_RECESS[0] / 2, cy + USB_RECESS[0] / 2, -1, uz + USB_RECESS[1] / 2)
    b -= _box(xg, xo, cy - TETHER[0] / 2, cy + TETHER[0] / 2, uz, d["z_rim"] + 1)
    return b


def _lid(d):
    """K02: plate, hard-stop skirt, locating lip, hold-down posts, sensor stops, outer window seat."""
    c, zl, zr, L = d["c"], d["z_lid"], d["z_rim"], d["L"]
    lid = _exterior(d) - _cbox(0, 0, 2 * L, 2 * L, -1, zr)
    lid -= _plan(d, d["w"], zr - 1, zl) & _core(d)
    lip = _ring(d, d["ledge"] + c, LIP[0], zr - LIP[1], zl)
    for sx, sy in d["screws"]:
        lip -= _corner_block(d, sx, sy, zr - LIP[1] - 1, zl, grow=c)
    lid += lip
    x, y = d["win_in"]
    lid += _cbox(x, y, POST, POST, d["sens_in_z"] + SENSOR_H, zl)
    lid += _cbox(_shield_x(d), d["ctrl_y"], POST, POST, d["w"] + CTRL[2] + c, zl)
    # shelf that presses softly on the foam of the pouch, and a post on the protection board outside the pouch
    zs, xs = d["pack_z"] + PACK[1] + FOAM[2], d["foam_x"] - FOAM[0] / 2
    lid += _cbox(d["foam_x"], d["pack_y"], FOAM[0], FOAM[0], zs, zs + FOAM_PLATE[0])
    lid += _box(xs, xs + FOAM_PLATE[1], d["pack_y"] - FOAM_PLATE[2] / 2, d["pack_y"] + FOAM_PLATE[2] / 2, zs, zl)
    pcm_post = _cbox(d["bx1"] - c - PCM[0] / 2, d["pack_y"] + (PCM[1] - POST) / 2, POST, POST, d["pack_z"] + PCM[3] + PCM[2] + c, zl)
    lid += pcm_post & _plan(d, d["ledge"] + c, 0, d["H"])           # clear of the rim ledge, also at the key corner
    r = _routing(d)
    lid += _cbox(r["plug_x"], r["plug_y1"] - CONNECTOR[1] / 2, POST, POST, d["w"] + CONNECTOR[2] + c, zl)
    # stops on the four sides of the outer sensor board
    x, y = d["win_out"]
    m, zs = d["sb"] / 2 + c + RIB / 2, d["sens_out_z"] - SENSOR_H
    for s in (-1, 1):
        lid += _cbox(x + s * m, y, RIB, SENSOR_STOP, zs, zl)
        lid += _cbox(x, y + s * m, SENSOR_STOP, RIB, zs, zl)
    lid -= _place_window(d, _window_seat(d, d["H"] - zl + 0.01), True)
    # recess for the sensor board if the lid is thick
    board_top = d["sens_out_z"] - SENSOR_CONTACT[1] + SCREW_PLAY
    if board_top > zl:
        lid -= _cbox(x, y, d["sb"] + 2 * c, d["sb"] + 2 * c, zl - 0.01, board_top)
        (x0, x1), (y0, y1), g = r["outer_x"], r["outer_y"], SCREW_PLAY
        lid -= _box(x, x1 + g, y0 - g, y1 + g, zl - 0.01, board_top)
        lid -= _box(x0 - g, x1 + g, y0 - g, d["sep_y"] + FLEX[1] + g, zl - 0.01, board_top)
    for sx, sy in d["screws"]:
        lid -= Pos(sx, sy, d["tip_z"]) * _screw_hole(d)
    # passage of the plug tether through the skirt, inwards to the lip so that the tether joins the ring at full height
    lid -= _box(d["xi"] - GASKET_W, L / 2 + 1, d["ctrl_y"] - TETHER[0] / 2, d["ctrl_y"] + TETHER[0] / 2, zr - 1, zl)
    lid -= _box(d["x_tab"], L / 2 + 1, d["ctrl_y"] - TETHER[0] / 2, d["ctrl_y"] + TETHER[0] / 2, zr - 1, d["H"] + 1)
    # engraved marking, only as deep as the lid keeps its wall
    z = max(d["H"] - MARK[1], zl + MIN_PRINT_WALL)
    if d["H"] - z > 0.05:
        lid -= [Pos(0, 0, z) * extrude(f, 1.0, dir=(0, 0, 1)) for f in _marking()]
    return lid


def _seal(d, squeeze=0.0):
    """K03: ring with screw eyelets, tether and USB plug, flush with the pod.

    squeeze = 0 is the installed shape, only for display and collision. The mould is cut to free_seal(p).
    With squeeze = seal_compression the ring is higher and the plug nose and sleeve are larger on every side by this amount.
    """
    zl, zr, q = d["z_lid"], d["z_rim"], squeeze
    s = _ring(d, d["w"], GASKET_W, zr, zl + q)
    for sx, sy in d["screws"]:
        s += _corner_block(d, sx, sy, zr, zl + q)
    s = s & _plan(d, d["w"], zr - 1, zl + 1) & (Pos(0, 0, q) * _core(d))
    for sx, sy in d["screws"]:
        s -= Pos(sx, sy, zl) * Cylinder(SCREW[0] / 2 + SCREW_PLAY, d["H"])
    cy, uz, xo, xg, xu = d["ctrl_y"], d["usb_z"], d["L"] / 2, d["x_stop"], d["usb_x"]
    plug = _box(d["xi"] - GASKET_W, xo, cy - TETHER[0] / 2, cy + TETHER[0] / 2, zr, zl)
    plug += _box(xg, xo, cy - TETHER[0] / 2, cy + TETHER[0] / 2, uz, zl)
    plug += _box(d["x_tab"], xo, cy - TETHER[0] / 2, cy + TETHER[0] / 2, zr, d["H"])       # fills the lid edge
    plug += _box(xg, xo, cy - USB_RECESS[0] / 2, cy + USB_RECESS[0] / 2, uz - PLUG_FLANGE_LOW, uz + USB_RECESS[1] / 2)
    # nose in the printed port, its end face lies on the front of the receptacle shell
    nose = _box(xu, xg, cy - PLUG_NOSE[0] / 2 - q, cy + PLUG_NOSE[0] / 2 + q, uz - PLUG_NOSE[1] / 2 - q, uz + PLUG_NOSE[1] / 2 + q)
    # sleeve inside the receptacle: holds the plug and is the second seal in front of the contacts
    length, g = PLUG_SLEEVE
    sleeve = _usb_bore(d, xu - length, xu, q)
    sleeve = chamfer(sleeve.edges().group_by(Axis.X)[0], NOSE_CHAMFER)
    sleeve -= _box(xu - length - 1, xu, cy - USB_TONGUE[1] / 2 - g, cy + USB_TONGUE[1] / 2 + g,
                   uz - USB_TONGUE[2] / 2 - g, uz + USB_TONGUE[2] / 2 + g)
    return s + (plug & _exterior(d)) + nose + sleeve


def b1_enclosure(p, d):
    """B1: K01, K02, K03, K07 (inner, outer), K09."""
    return {
        "K01": [_base(d)],
        "K02": [_lid(d)],
        "K03": [_seal(d)],
        "K07": [_place_window(d, _window(d), outer) for outer in (False, True)],
        "K09": [Pos(x, y, d["tip_z"]) * _screw(d) for x, y in d["screws"]],
    }


# ---------------------------------------------------------------- B2 electronics
def _shield_x(d):
    """x centre of the radio shield, directly behind the USB receptacle with 1 mm gap."""
    return d["usb_x"] - USB_SHELL[0] - 1.0 - SHIELD / 2


def _controller(d):
    """K04: board with castellated pads, USB-C receptacle sunk into the board and standing out in front, shield, antenna."""
    r = _routing(d)
    x, y, z = d["ctrl_x"], d["ctrl_y"], r["board_z"]
    x1, zt = d["usb_x"], z + CTRL_PCB
    k = _cbox(x, y, CTRL[0], CTRL[1], z, zt)
    k = fillet(k.edges().filter_by(Axis.Z), CTRL_CORNER)
    pitch, n, pad_r = CTRL_PIN
    for i, s in product(range(n), (-1, 1)):
        k -= Pos(x + (i - (n - 1) / 2) * pitch, y + s * CTRL[1] / 2, z) * Cylinder(pad_r, 4 * CTRL_PCB)
    # receptacle: rounded sheet-metal shell with contact tongue, open towards +x
    uz = d["usb_z"]
    shell = _cbox(x1 - USB_SHELL[0] / 2, y, USB_SHELL[0], USB_SHELL[1], uz - USB_SHELL[2] / 2, uz + USB_SHELL[2] / 2)
    shell = fillet(shell.edges().filter_by(Axis.X), USB_SHELL[2] / 3)
    tl, tw, tt = USB_TONGUE
    k = k - shell + (shell - _usb_bore(d, x1 - USB_SHELL[0] + 1, x1 + 1))
    k += _box(x1 - USB_SHELL[0] + 0.5, x1 - USB_SHELL[0] + 1 + tl, y - tw / 2, y + tw / 2, uz - tt / 2, uz + tt / 2)
    k += _cbox(_shield_x(d), y, SHIELD, SHIELD, zt, d["w"] + CTRL[2])
    al, aw, ah = ANTENNA
    return k + _cbox(x - CTRL[0] / 2 + al, y - CTRL[1] / 4, al, aw, zt, zt + ah)


def _sensor(d, xy, z, up):
    """K05: contact zone with the TMP117 at height z, board behind it; up = +1 body above the contact face, -1 below."""
    zm, ze = z + up * SENSOR_CONTACT[1], z + up * SENSOR_H
    s = _cbox(*xy, SENSOR_CONTACT[0], SENSOR_CONTACT[0], min(z, zm), max(z, zm))
    return s + _cbox(*xy, d["sb"], d["sb"], min(zm, ze), max(zm, ze))


def b2_electronics(p, d):
    """B2: K04, K05 (one flex with both sensors), K06, K08 (inner, outer, drawn compressed)."""
    H, tw = d["H"], d["tw"]
    return {
        "K04": [_controller(d)],
        "K05": [_sensor_flex(d)],
        "K06": [_power_module(p, d)],
        "K08": [_cbox(*d["win_in"], PAD[0], PAD[0], tw, d["sens_in_z"]),
                _cbox(*d["win_out"], PAD[0], PAD[0], d["sens_out_z"], H - tw)],
    }


# ---------------------------------------------------------------- B3 textile
def b3_pocket(p, d):
    """B3: K10 in the worn shape, see _pocket."""
    return {"K10": [_pocket(d["L"], d["W"], d["H"], p["fabric_thickness"])]}


# ---------------------------------------------------------------- assembly
def build(p):
    d = shared(p)
    parts = {**b1_enclosure(p, d), **b2_electronics(p, d), **b3_pocket(p, d)}
    return {k: parts[k] for k in sorted(parts)}


# ---------------------------------------------------------------- measuring
def _hits(shape, point, axis):
    """Sorted coordinates along axis ('x', 'y', 'z') where a line through point crosses the surface of shape."""
    i = "xyz".index(axis)
    direction = [0, 0, 0]
    direction[i] = 1
    found = shape.find_intersection_points(Axis(tuple(point), tuple(direction)))
    values = sorted(tuple(f[0])[i] for f in found)
    return [v for n, v in enumerate(values) if n == 0 or v - values[n - 1] > 1e-5]


def _gap(shape, point, axis):
    """(low, high) of the free space around point along axis."""
    h, v = _hits(shape, point, axis), point["xyz".index(axis)]
    return max(x for x in h if x < v), min(x for x in h if x > v)


def _centre(shape):
    return shape.bounding_box().center()


def metrics(p, part):
    d = shared(p)          # only used to choose where to measure
    base, lid, seal = part["K01"][0], part["K02"][0], part["K03"][0]
    ctrl, pack, pocket = part["K04"][0], part["K06"][0], part["K10"][0]
    win_in, win_out = part["K07"][0], part["K07"][1]
    shell = [s.bounding_box() for k in SUBASSEMBLIES["B1"] for s in part[k]]
    x0, x1 = min(b.min.X for b in shell), max(b.max.X for b in shell)
    y0, y1 = min(b.min.Y for b in shell), max(b.max.Y for b in shell)
    z1 = max(b.max.Z for b in shell)
    wb = win_in.bounding_box()
    m = {}

    # system level
    m["part_type_count"] = sum(1 for v in part.values() if v)
    # The product structure is not geometry: count the groups that have parts in the model
    m["subassembly_count"] = sum(1 for ks in SUBASSEMBLIES.values() if any(part.get(k) for k in ks))

    # main dimensions
    m["pod_length_mm"], m["pod_width_mm"] = x1 - x0, y1 - y0
    m["pod_height_mm"] = z1 - wb.min.Z
    xm = d["cx0"] - 3 * RIB                                  # section without boss, post or port
    wall = _hits(base, (xm, 0, d["z_rim"] - LEDGE_H - 0.3), "y")
    m["housing_wall_mm"] = wall[1] - wall[0]
    z_lip = d["z_rim"] - LIP[1] / 2
    m["lid_fit_clearance_mm"] = _hits(lid, (xm, 0, z_lip), "y")[0] - _hits(base, (xm, 0, z_lip), "y")[1]
    m["skin_window_thickness_mm"] = wb.size.Z
    m["skin_window_center_x_mm"] = _centre(win_in).X - (x0 + x1) / 2
    m["outer_window_center_x_mm"] = _centre(win_out).X - (x0 + x1) / 2
    cc, board = _centre(ctrl), _main_face(ctrl)
    z = board.min.Z + CTRL_PCB / 2                           # at board height, beside the notches for the tails
    lo, hi = _gap(base, (cc.X, cc.Y - (PORT_PAD_HALF + USB_RECESS[0] / 2) / 2, z), "x")
    m["controller_seat_x_mm"] = hi - lo
    lo, hi = _gap(base, (cc.X + CTRL[0] / 5, cc.Y, z), "y")
    m["controller_seat_y_mm"] = hi - lo
    pouch = _main_face(pack)
    bc = pouch.center()
    z = pouch.min.Z + PACK_STOP_H / 2
    lo, hi = _gap(base, (bc.X, bc.Y, z), "x")
    m["battery_bay_length_mm"] = hi - lo
    lo, hi = _gap(base, (bc.X, bc.Y, z), "y")
    m["battery_bay_width_mm"] = hi - lo
    x_port = (d["cx1"] + d["x_stop"]) / 2                    # inside the wall, between recess and stop face
    lo, hi = _gap(base, (x_port, cc.Y, cc.Z), "z")
    m["usb_port_center_z_mm"] = (lo + hi) / 2 - wb.min.Z
    lo, hi = _gap(pocket, (0, 0, d["H"] / 2), "x")
    m["pocket_clear_length_mm"] = hi - lo
    clear_x = hi - lo
    lo, hi = _gap(pocket, (0, 0, d["H"] / 2), "y")
    m["pocket_clear_width_mm"] = hi - lo
    m["pocket_minimum_ease_mm"] = round(min(clear_x - (x1 - x0), hi - lo - (y1 - y0)), 5)
    # flap in channel: common x length of the flap (first body on the line, then comes the end seam) and the strip above it
    z_flap, z_strip = _pocket_levels(d["H"])
    flap = _hits(pocket, (0, 0, z_flap + COVER_T / 2), "x")
    strip = _hits(pocket, (0, 0, z_strip + COVER_T / 2), "x")
    m["pocket_flap_overlap_mm"] = min(flap[1], strip[-1]) - max(flap[0], strip[0])
    # moulded free shape against the installed shape, both measured at the same place of the ring
    at = (xm, -d["yi"] + GASKET_W / 2, 0)
    ring, free = _hits(seal, at, "z"), _hits(free_seal(p), at, "z")
    m["seal_compression_mm"] = (free[-1] - free[0]) - (ring[-1] - ring[0])

    # A-10, A-21: USB. front = contact end of the receptacle, stop = where the largest overmould meets the housing
    front = ctrl.bounding_box().max.X
    stop = _cable_stop((base, lid), cc.Y, m["usb_port_center_z_mm"], front)
    m["usb_plug_insertion_depth_mm"] = USB_PLUG_SHELL - (stop - front)
    # The pod can only be worn in the orientation the key corner admits: in the others it stands out of the opening and the
    # flap does not reach its channel. In the right one the port points to the closed end, where the free length is the ease
    # plus the depth of the receptacle in the pod; minus the plug shell this must stay below zero.
    out = _standouts((base, lid), pocket, d["H"], (clear_x - (x1 - x0), hi - lo - (y1 - y0)))
    m["pod_orientation_fit_count"] = sum(1 for v in out if v < 0.5)
    m["wrong_orientation_min_standout_mm"] = round(min(out[1:]), 3)
    axis = [v for v in _hits(pocket, (0, cc.Y, m["usb_port_center_z_mm"]), "x") if v > x1]
    m["usb_connector_insertion_travel_worn_mm"] = (clear_x - (x1 - x0)) + (x1 - front) - USB_PLUG_SHELL if axis else USB_PLUG_SHELL
    # soft pads: free thickness minus the gap between window and sensor, at both ends of the stack tolerance
    flex = part["K05"][0]
    gaps = [_hits(flex, (*d["win_in"], 0), "z")[0] - wb.max.Z,
            win_out.bounding_box().min.Z - _hits(flex, (*d["win_out"], 0), "z")[-1]]
    m["sensor_pad_compression_min_mm"] = round(PAD[1] - max(gaps) - STACK_TOL, 5)
    m["sensor_pad_compression_max_mm"] = round(PAD[1] - min(gaps) + STACK_TOL, 5)
    # hard parts above the pouch: the foam shelf is the lowest
    m["battery_swelling_clearance_mm"] = round(_hits(lid, (d["foam_x"], bc.Y, 0), "z")[0] - (pouch.min.Z + PACK[1]), 5)
    m.update(_b2_metrics(part))
    m.update(_b1_metrics(p, d, part, (x1 - x0, y1 - y0, z1 - wb.min.Z), xm))
    return m


def drawing_dims(p):
    d = shared(p)
    x, y = d["L"] / 2, -d["W"] / 2
    (wx, wy), z = d["win_out"], d["H"]
    r = _routing(d)
    cx, cy, zb = d["ctrl_x"] + CTRL[0] / 2, d["ctrl_y"], r["board_z"]
    (ox0, ox1), px, py = r["outer_x"], p["battery_length"] / 2, d["pack_y"]
    xc, yc, z_flap = (d["L"] + POCKET_EASE) / 2, (d["W"] + POCKET_EASE) / 2, _pocket_levels(d["H"])[0]
    xs = -xc + FLAP_GRIP
    q, uz, (ix, iy), bevel = p["seal_compression"], d["usb_z"], d["win_in"], d["tw"] - BEVEL_LAND
    nb, nh = PLUG_NOSE[0] + 2 * q, PLUG_NOSE[1] + 2 * q
    return {
        "K10": [
            {"view": "in_front", "start": [-xc, 0, 0], "end": [xc, 0, 0], "direction": "h", "distance": -8},
            {"view": "in_front", "start": [xs, 0, z_flap], "end": [xs + FLAP_OVERLAP, 0, z_flap], "direction": "h", "distance": 10},
            {"view": "left", "start": [0, -yc, 0], "end": [0, yc, 0], "direction": "h", "distance": -8},
            {"view": "top", "start": [xs, -FLAP_W / 2, z_flap], "end": [xs, FLAP_W / 2, z_flap], "direction": "v", "distance": -14},
        ],
        "K04": [
            {"view": "in_front", "start": [cx, cy, zb], "end": [cx, cy, zb + CTRL_PCB], "direction": "v", "distance": 8},
            {"view": "top", "start": [cx, cy - USB_SHELL[1] / 2, zb], "end": [cx, cy + USB_SHELL[1] / 2, zb], "direction": "v", "distance": 8},
        ],
        "K05": [
            {"view": "top", "start": [d["win_in"][0] + d["sb"] / 2, r["inner_y"][0], zb], "end": [d["win_in"][0] + d["sb"] / 2, r["inner_y"][1], zb],
             "direction": "v", "distance": 8},
        ],
        "K06": [
            {"view": "top", "start": [-px, py + PACK[0] / 2, zb], "end": [px, py + PACK[0] / 2, zb], "direction": "h", "distance": 8},
        ],
        # K03: free size of the moulded part, the picture shows it installed
        "K03": [
            {"view": "in_front", "start": [-d["xi"], y, d["z_rim"]], "end": [-d["xi"], y, d["z_rim"] + p["seal_thickness"]],
             "direction": "v", "distance": -8},
            {"view": "left", "start": [x, cy - nb / 2, uz], "end": [x, cy + nb / 2, uz], "direction": "h", "distance": -8},
            {"view": "left", "start": [x, cy, uz - nh / 2], "end": [x, cy, uz + nh / 2], "direction": "v", "distance": 12},
        ],
        "K07": [
            {"view": "in_front", "start": [ix - WINDOW / 2 + bevel, iy, 0], "end": [ix + WINDOW / 2 - bevel, iy, 0], "direction": "h", "distance": -8},
            {"view": "in_front", "start": [ix - WINDOW / 2, iy, d["tw"]], "end": [ix + WINDOW / 2, iy, d["tw"]], "direction": "h", "distance": 8},
        ],
        "": [{"view": "in_front", "start": [x, y, d["z_lid"]], "end": [x, y, d["H"]], "direction": "v", "distance": 10}],
        "K01": [
            {"view": "in_front", "start": [-x, y, 0], "end": [-x, y, d["z_rim"]], "direction": "v", "distance": -8},
            {"view": "top", "start": [-x, 0, d["z_rim"]], "end": [-x + d["ledge"], 0, d["z_rim"]], "direction": "h", "distance": 8},
        ],
        "K02": [
            {"view": "top", "start": [wx - WINDOW / 2, wy, z], "end": [wx + WINDOW / 2, wy, z], "direction": "h", "distance": 8},
            {"view": "in_front", "start": [x, y, d["z_rim"]], "end": [x, y, d["H"]], "direction": "v", "distance": 8},
        ],
    }


def interior_view(p):
    """Lid and textile hide the electronics."""
    return ["K02.1", "K10.1"]


HEAD = (2.6, 0.1)              # K09 90 degree countersunk head: diameter, cylindrical land (unverified until procurement)


HEAD_SINK = 0.15               # screw head below the lid face, so nothing protrudes


DRIVE = (1.5, 0.3, 0.35)       # cross recess in the screw head: length, width, depth


BEVEL_LAND = 0.1               # K07 edge left square on the inner side, the rest is a 45 degree bevel


BLUNT = 0.2                    # blunt height of the printed window lip, the gap outside it takes the sealant


WINDOW_R = 1.0                 # K07 corner radius, larger than the deepest bevel


SENSOR_STOP = 3.0              # length of the ribs that locate the sensor boards




NOSE_CHAMFER = 0.3             # lead-in at the plug nose


PLUG_EDGE = 0.3                # thickness the plug flange keeps at the rounded skin-side edge


STRESS_AREA = 1.15             # mm2 per M1.4 screw, value given in A-13 (tables give 0.98 for M1.4 x 0.3)


PULL_LOAD = 20.0               # N separating the lid, A-13


CYLINDER_D = 31.7              # small-parts cylinder, A-11


PRINTER = (220.0, 220.0, 250.0)  # A-39


def _radius_for_drop(a, s):
    """Largest edge radius whose surface has dropped by at most s at the distance a from the side face."""
    return s + a + sqrt(2 * s * a)


@lru_cache(maxsize=32)
def _rounded(lx, ly, z0, z1, rv, rb, rt, key):
    """Box centred in plan with the key corner (leg key) and radii rv on the vertical, rb on the lower, rt on the upper edges."""
    b = _keyed(_cbox(0, 0, lx, ly, z0, z1), key)
    b = fillet(b.edges().filter_by(Axis.Z), rv)
    b = fillet(b.edges().group_by(Axis.Z)[0], rb)
    return fillet(b.edges().group_by(Axis.Z)[-1], rt)


def _exterior(d):
    """Closed outer shape of the pod, split at the base rim into K01 and K02."""
    return _rounded(d["L"], d["W"], 0, d["H"], d["r_side"], d["r_lower"], d["r_top"], KEY)


def _core(d):
    """Exterior moved inwards by MIN_PRINT_WALL. Hollows stay inside it, so rounded edges keep their wall."""
    t = MIN_PRINT_WALL
    return _rounded(d["L"] - 2 * t, d["W"] - 2 * t, t, d["H"] - t, d["r_side"] - t, d["r_lower"] - t, d["r_top"] - t,
                    _key_leg(t))


def _round_square(size, r, z0, z1):
    """Square plate centred on the origin with corner radius r."""
    return fillet(_cbox(0, 0, size, size, z0, z1).edges().filter_by(Axis.Z), r)


def _window(d):
    """K07, outer face at z = 0, body towards +z. The outer edge is bevelled 45 degrees: the plate goes in from
    inside and is larger there than the opening, so it cannot come out even if the sealant fails."""
    b = _round_square(WINDOW, WINDOW_R, 0, d["tw"])
    return chamfer(b.edges().group_by(Axis.Z)[0], d["tw"] - BEVEL_LAND)


def _window_seat(d, depth):
    """Tool for the seat of _window: blunt outer lip, bevel, straight opening to the inside as a sealant groove."""
    bevel = d["tw"] - BEVEL_LAND
    s = _window(d)
    s += _round_square(WINDOW - 2 * bevel + 2 * BLUNT, WINDOW_R - bevel + BLUNT, -1, BLUNT)
    return s + _round_square(WINDOW + 2 * d["c"], WINDOW_R + d["c"], bevel, depth)


def _place_window(d, shape, outer):
    """Moves a window or its seat to the skin side, or upside down into the lid."""
    if outer:
        return Pos(*d["win_out"], d["H"]) * Rot(180, 0, 0) * shape
    return Pos(*d["win_in"], 0) * shape


def _screw(d):
    """K09 with the tip at z = 0: countersunk, length over all, cross recess. The length that forms its thread in K01 is drawn
    at core diameter, because the thread crests displace the PA12 there. Outer diameter is SCREW[0] over the whole length."""
    r, length = SCREW[0] / 2, SCREW[1]
    cone = HEAD[0] / 2 - r
    low = (Align.CENTER, Align.CENTER, Align.MIN)
    grip = d["z_rim"] - d["tip_z"]
    s = Cylinder(SCREW_CORE / 2, grip + 0.01, align=low)
    s += Pos(0, 0, grip) * Cylinder(r, length - HEAD[1] - grip, align=low)
    s += Pos(0, 0, length - HEAD[1] - cone) * Cone(r, HEAD[0] / 2, cone, align=low)
    s += Pos(0, 0, length - HEAD[1]) * Cylinder(HEAD[0] / 2, HEAD[1], align=low)
    for lx, ly in (DRIVE[:2], DRIVE[1::-1]):
        s -= _cbox(0, 0, lx, ly, length - DRIVE[2], length + 1)
    return s


def _screw_hole(d):
    """Tool in the lid, z = 0 at the screw tip: clearance hole, 90 degree countersink, free space above the head."""
    r, length = SCREW[0] / 2, SCREW[1]
    cone = HEAD[0] / 2 - r
    low = (Align.CENTER, Align.CENTER, Align.MIN)
    t = Cylinder(r + SCREW_PLAY, length, align=low)
    t += Pos(0, 0, length - HEAD[1] - cone) * Cone(r, HEAD[0] / 2, cone, align=low)
    return t + Pos(0, 0, length - HEAD[1]) * Cylinder(HEAD[0] / 2 + SCREW_PLAY, d["H"], align=low)


def _minimum_wall(shell, d):
    """Smallest thickness of the closed housing (base and lid fused), measured by rays from its outside inwards.

    Sample points lie on all faces that look into the open, so also on the floor of the USB recess and of the marking. Rays
    run against the surface normal. Left out are the windows, the screw heads and the 1.0 mm locating lip seen through the
    tether passage: there K07, K09 and K03 close the housing.
    """
    centre = Vector(0, 0, d["H"] / 2)
    curved = (GeomType.CYLINDER, GeomType.SPHERE, GeomType.TORUS, GeomType.BSPLINE)
    steps = (0.0413, 0.2017, 0.3529, 0.5023, 0.6571, 0.8039, 0.9581)      # uneven, so no ray runs along an inner face
    found = []
    for f in shell.faces():
        if f.geom_type != GeomType.PLANE and f.geom_type not in curved:
            continue
        for u, v in product(steps, steps):
            pt = f.position_at(u, v)
            n, r = f.normal_at(pt), pt - centre
            if not f.is_inside(pt) or n.dot(r) < 0:
                continue                                     # beside the trimmed face or facing the middle
            if d["z_rim"] < pt.Z < d["z_lid"] and abs(pt.Y - d["ctrl_y"]) < TETHER[0] / 2 and pt.X < d["x_stop"] - 0.01:
                continue                                     # lid lip behind the tether passage, K03 fills the passage
            win = d["win_out"] if n.Z > 0 else d["win_in"]
            if abs(n.Z) > 0.5 and max(abs(pt.X - win[0]), abs(pt.Y - win[1])) < WINDOW / 2 + d["c"] + 0.01:
                continue
            if any(hypot(pt.X - x, pt.Y - y) < HEAD[0] / 2 + SCREW_PLAY + 0.01 for x, y in d["screws"]):
                continue                                     # inside the screw bore or its head recess, not an outer face
            if n.Z > 0.1 and any(hypot(pt.X - x, pt.Y - y) < HEAD[0] / 2 + MIN_PRINT_WALL for x, y in d["screws"]):
                continue
            hits = shell.find_intersection_points(Axis(tuple(pt), tuple(-n)))
            depth = [(Vector(*tuple(h[0])) - pt).dot(-n) for h in hits]
            if min(depth) < -0.01:
                continue                                     # something lies in front of it: inside of the housing
            found.append(min(t for t in depth if t > 0.01))
    # behind the tether groove, the deepest recess in the side wall
    x = _hits(shell, (0, d["ctrl_y"], d["z_rim"] - LIP[1] - d["c"] - 0.1), "x")
    found.append(x[-1] - x[-2])
    # below the port, where the recess cuts the rounded lower edge
    z = _hits(shell, (d["x_stop"] - 0.01, d["ctrl_y"], 0), "z")
    found.append(z[1] - z[0])
    return min(found)


def _cylinder_fit(solids, d):
    """1 if the closed pod fits into the small-parts cylinder in any orientation, otherwise 0.

    The cylinder is taken as endlessly long, which is stricter than the real gauge. For cylinder axes every 5 degrees over
    a quarter sphere (the pod outside is symmetrical about the diagonal plane only) the smallest circle around the projected
    pod is found.
    """
    pts = [v for s in solids for v in s.tessellate(0.05)[0]]
    signs = [s for s in product((-1, 0, 1), repeat=3) if any(s)]
    signs += [s for v in (-1, 0, 1) for s in ((1, 0.5, v), (0.5, 1, v))]      # both ends of the key corner
    far = [max(pts, key=lambda v: v.X * a / d["L"] + v.Y * b / d["W"] + v.Z * c / d["H"]) for a, b, c in signs]
    smallest = inf
    for i, k in product(range(19), range(36)):
        t, f = radians(5 * i), radians(5 * k)
        e1 = (-sin(f), cos(f), 0)
        e2 = (-cos(t) * cos(f), -cos(t) * sin(f), sin(t))
        flat = [(v.X * e1[0] + v.Y * e1[1], v.X * e2[0] + v.Y * e2[1] + v.Z * e2[2]) for v in far]
        x = sum(q[0] for q in flat) / len(flat)
        y = sum(q[1] for q in flat) / len(flat)
        for n in range(1, 100):                              # centre moves to the farthest point in shrinking steps
            q = max(flat, key=lambda q: hypot(q[0] - x, q[1] - y))
            x, y = x + (q[0] - x) / (n + 1), y + (q[1] - y) / (n + 1)
        smallest = min(smallest, 2 * max(hypot(q[0] - x, q[1] - y) for q in flat))
    return int(smallest <= CYLINDER_D)


def _outer_radii(shell, d, x):
    """Radii of the outer pod edges: lower and upper edges in the section at x, vertical edges below the bosses."""
    radii = []
    mid = d["H"] / 2
    for plane, c in ((Plane.YZ.offset(x), Vector(x, 0, mid)), (Plane.XY.offset(d["w"] + CTRL[2] / 2), None)):
        c = c or Vector(0, 0, d["w"] + CTRL[2] / 2)
        arcs = section(shell, plane).edges().filter_by(GeomType.CIRCLE)
        corners = {}
        for a in arcs:
            q = (a @ 0.5) - c
            u, v = (q.Y, q.Z) if plane.z_dir.X else (q.X, q.Y)
            key = (u > 0, v > 0)
            corners[key] = max(corners.get(key, (0, 0)), (abs(u) + abs(v), a.radius))
        # a sharp edge has no arc and counts as radius 0
        radii += [r for _, r in corners.values()] + [0.0] * (4 - len(corners))
    return radii


def _b1_metrics(p, d, part, size, x_clear):
    """Requirements of B1. size = closed pod in x, y, z; x_clear = x of a section without boss, port or window."""
    base, lid = part["K01"][0], part["K02"][0]
    shell = base + lid
    m = {
        "small_parts_cylinder_fit": _cylinder_fit([base, lid], d),
        "pod_dims_above_32_count": sum(1 for v in size if v > 32),
        # stress = load / (number of screws * stress area), load shared equally, no preload
        "calc_lid_screw_stress_mpa": PULL_LOAD / (len(part["K09"]) * STRESS_AREA),
        "minimum_housing_wall_mm": round(_minimum_wall(shell, d), 5),
        "minimum_outer_radius_mm": round(min(_outer_radii(shell, d, x_clear)), 5),
    }
    # lip zone of the lid against the whole base, includes the lip ends at the screw bosses
    lip = lid & _cbox(0, 0, d["L"], d["W"], d["z_rim"] - LIP[1] - 0.1, d["z_rim"] - 0.3)
    m["lid_locating_clearance_mm"] = round(lip.distance_to(base), 5)
    # free silicone shape against the closed groove and the printed port
    free = free_seal(p)
    y = -d["yi"] + 0.7 * GASKET_W                            # inside the lip, clear of the rounded gasket corner
    ring = _hits(free, (x_clear, y, 0), "z")
    lo, hi = _gap(shell, (x_clear, y, (d["z_rim"] + d["z_lid"]) / 2), "z")
    squeeze = [ring[-1] - ring[0] - (hi - lo)]
    x = d["x_stop"] - PLUG_GAP / 2
    axis = (x, d["ctrl_y"], d["usb_z"])
    for a in "yz":
        nose = _hits(free, axis, a)
        lo, hi = _gap(shell, axis, a)
        nose = [v for v in nose if lo - 1 < v < hi + 1]
        squeeze.append((nose[-1] - nose[0] - (hi - lo)) / 2)
    m["minimum_seal_compression_mm"] = round(min(squeeze), 5)
    # pull-out per screw: shear of the PA12 around the thread, F = pi * d * (Le - d) * 0.5 * tau. Le = screw length in the
    # base, less one diameter for lead-in and tip; 0.5 = share of the cylinder that the thread flanks load; printed PA12
    # tau = 20 MPa. A hole as wide as the screw carries nothing. Load 5 N per screw (20 N on four screws, A-13)
    force = []
    for s in part["K09"]:
        b = s.bounding_box()
        q = b.center()
        lo, hi = _gap(base, (q.X, q.Y, b.min.Z + 1), "x")
        rim = _hits(base, (q.X, q.Y - (BOSS_R + SCREW_CORE / 2) / 2, 0), "z")[-1]
        grip = rim - b.min.Z - SCREW[0]
        force.append(pi * SCREW[0] * grip * 0.5 * PA12_SHEAR if hi - lo < SCREW[0] - 0.15 else 0.0)
    m["calc_thread_pullout_n"] = min(force)
    m["calc_thread_pullout_safety"] = min(force) / (PULL_LOAD / len(force))
    fits = [all(a <= b for a, b in zip(sorted(s.bounding_box().size), PRINTER)) for s in (base, lid)]
    m["printed_parts_within_printer"] = int(all(fits))
    return m


def detail_section(p):
    """Horizontal section through the lid lip beside the USB port: side wall with ledge, lip and tether groove."""
    d = shared(p)
    x, o = d["L"] / 2, d["ledge"] + d["c"]
    y = d["ctrl_y"] + PORT_PAD_HALF + 2 * RIB
    return {
        "z": d["z_rim"] - LIP[1] / 2,
        "pane": [x - 3 * o, x + 1, d["ctrl_y"] - TETHER[0], y + 2 * RIB],
        "mass": [
            {"start": [x - d["ledge"], y], "end": [x, y], "direction": "h", "distance": 5},
            {"start": [x - o - LIP[0], y], "end": [x - o, y], "direction": "h", "distance": 5},
            {"start": [x, d["ctrl_y"] - TETHER[0] / 2], "end": [x, d["ctrl_y"] + TETHER[0] / 2], "direction": "v", "distance": 5},
        ],
    }


CTRL_UNDER = 0.6               # K04 free height under the board for the flex tails and battery leads


CTRL_PIN = (2.54, 7, 0.45)     # K04 castellated pads per long side: pitch, number, half-hole radius


CTRL_CORNER = 1.5              # K04 board corner radius


USB_TONGUE = (4.5, 6.7, 0.7)   # K04 contact tongue in the receptacle: length, width, thickness


ANTENNA = (1.6, 3.2, 1.0)      # K04 chip antenna at the end opposite USB (position unverified)


SDA_SCL = (-1, -2)             # K04 pads D4, D5 counted from the middle pad of the +y row, + towards USB (unverified)


VCC_GND = (1, 2)               # K04 pads 3V3, GND counted likewise in the -y row (unverified)


FLEX = (2.5, 0.15)             # K05 tail: width for four conductors, thickness


FLEX_FOLD = 0.4                # K05 fold radius on the tail centre line


LEAD = (0.5, 1.25)             # K06 leads: insulated diameter, pitch


LEAD_BEND = 0.5                # K06 bend radius on the lead centre line


PCM = (3.4, 11.0, 0.8, 0.9)    # K06 protection board: length inside the pack envelope, width, thickness, height above underside


PPTC = (1.6, 4.0, 1.2)         # K06 resettable fuse on the protection board


CUTOFF = (1.3, 3.8, 1.8)       # K06 thermal cut-off, lies against the pouch end face


CONNECTOR = (3.8, 4.6, 2.6)    # K06 mated two-pin connector: width, length, height (unverified)


CHARGE_MA = 50.0               # K04 default charge current, the 100 mA option is forbidden (A-23)


PACK_MAH = 100.0               # K06 rated capacity, independent of the module length


def _routing(d):
    """Ways of the flex tails and battery leads. They fix the notches in K01 and the relief in K02 as well.

    Both branches of K05 end in one layer directly under the pads of the controller.
    """
    r = {}
    fw, ft = FLEX
    pitch, _, pad_r = CTRL_PIN
    r["board_z"] = d["w"] + CTRL_UNDER
    r["edge_hi"], r["edge_lo"] = d["ctrl_y"] + CTRL[1] / 2, d["ctrl_y"] - CTRL[1] / 2
    r["z_tail"] = r["board_z"] - ft                                                # lower face of the flex
    # bus under the board: covers D4, D5 at the +y edge and reaches 3V3, GND at the -y edge
    r["bus_x"] = (d["ctrl_x"] + min(SDA_SCL) * pitch - 2 * pad_r, d["ctrl_x"] + max(SDA_SCL) * pitch + 2 * pad_r)
    r["foot_x1"] = d["ctrl_x"] + max(VCC_GND) * pitch + 2 * pad_r
    # inner tail leaves the sensor board towards +x, beside the short board stop
    y0 = d["win_in"][1] - d["sb"] / 2 + SENSOR_STOP
    r["inner_y"] = (y0, y0 + fw)
    # outer tail runs around the +x board stop in the lid and drops through the separator
    x0 = d["win_out"][0] + d["sb"] / 2 + 2 * d["c"] + RIB
    r["outer_x"] = (x0, x0 + fw)
    y0 = d["win_out"][1] - d["sb"] / 2
    r["outer_y"] = (y0, y0 + fw)
    # battery leads: beside the +x board support, connector in the free bay behind the battery stop
    r["plug_x"] = min((d["bx1"] + RIB + d["xi"]) / 2, d["cx1"] - RIB - d["c"] - (LEAD[0] + LEAD[1]) / 2)
    r["lead_x"] = (r["plug_x"] - LEAD[1] / 2, r["plug_x"] + LEAD[1] / 2)
    # solder points on the PCM; the outer lead keeps the fit clearance to the diagonal wall of the key corner
    diagonal = (d["L"] + d["W"]) / 2 - KEY - sqrt(2) * (d["w"] + LEAD[0] / 2 + d["c"])       # largest x + y of the lead axis
    y_out = min(d["pack_y"] + 1.5 * LEAD[1], diagonal - r["lead_x"][1])
    r["lead_y"] = (y_out - LEAD[1], y_out)
    r["plug_y1"] = r["lead_y"][0] - 2 * LEAD_BEND
    return r


def _strip(points, radius, profile, x_dir=None):
    """Sweeps a flat profile along a polyline with rounded corners. x_dir: width direction of a ribbon."""
    v = [Vector(*q) for q in points]
    # points without a change of direction have no corner to round, e.g. a tail without a step at wall = 1.4
    bent = [b for a, b, c in zip(v, v[1:], v[2:]) if (b - a).normalized().cross((c - b).normalized()).length > 1e-4]
    path = FilletPolyline(v[0], *bent, v[-1], radius=radius) if bent else Line(v[0], v[-1])
    start = Plane(path @ 0, z_dir=path % 0) if x_dir is None else Plane(path @ 0, x_dir=x_dir, z_dir=path % 0)
    return sweep(start * profile, path=path)








def _power_module(p, d):
    """K06: pouch with laminated soft foam (drawn compressed), protection board with PPTC and thermal cut-off, leads with
    connector to the BAT pads under K04. The foam belongs to the purchased module."""
    r, y, z = _routing(d), d["pack_y"], d["pack_z"]
    x0, x1 = -p["battery_length"] / 2, p["battery_length"] / 2
    xp = x1 - PCM[0]
    k = _box(x0, xp, y - PACK[0] / 2, y + PACK[0] / 2, z, z + PACK[1])
    k = fillet(k.edges().filter_by(Axis.X), PACK[1] / 4)
    k += _cbox(d["foam_x"], y, FOAM[0], FOAM[0], z + PACK[1] - 0.01, z + PACK[1] + FOAM[2])
    zb = z + PCM[3] + PCM[2]
    k += _box(xp - 0.01, x1, y - PCM[1] / 2, y + PCM[1] / 2, z + PCM[3], zb)
    yc = y - PCM[1] / 4                                   # both protection parts beside the leads
    k += _box(xp - 0.01, xp + CUTOFF[0], yc - CUTOFF[1] / 2, yc + CUTOFF[1] / 2, zb, zb + CUTOFF[2])
    k += _box(x1 - PPTC[0], x1, yc - PPTC[1] / 2, yc + PPTC[1] / 2, zb, zb + PPTC[2])
    # leads leave above the battery stop; one end is soldered to the PCM, the other under the controller
    cw, cl, ch = CONNECTOR
    y1, zc = r["plug_y1"], d["w"] + ch / 2
    k += _box(r["plug_x"] - cw / 2, r["plug_x"] + cw / 2, y1 - cl, y1, d["w"], d["w"] + ch)
    zl, zu = zb + 0.4 * LEAD[0], d["w"] + CTRL_UNDER / 2
    x_stop = d["bx1"] + RIB + LEAD_BEND                   # the bend starts behind the battery stop
    y_pad = d["ctrl_y"] + USB_SHELL[1] / 2 + LEAD[1]
    for x, ya in zip(r["lead_x"], r["lead_y"]):
        k += _strip([(x1 - PCM[0] / 2, ya, zl), (x_stop, ya, zl), (x, ya, zc), (x, y1 - 0.5, zc)], LEAD_BEND, Circle(LEAD[0] / 2))
        k += _strip([(x, y1 - cl + 0.5, zc), (x, y1 - cl - 0.2, zc), (x, d["sep_y"], zu), (x, y_pad, zu)],
                    LEAD_BEND / 2, Circle(LEAD[0] / 2))
        k += Pos(x, y_pad, zu) * Cylinder(0.7 * LEAD[0], r["board_z"] - zu, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return k


def _main_face(shape):
    """Bounding box of the lowest of the large horizontal faces: underside of the K04 board or the K06 pouch.
    Cables, connector and tails would falsify the bounding box of the whole part."""
    faces = shape.faces().filter_by(Axis.Z)
    largest = max(f.area for f in faces)
    return min((f for f in faces if f.area > 0.6 * largest), key=lambda f: f.center().Z).bounding_box()


def _b2_metrics(part):
    """Requirements of B2 that are not circuit or trial results."""
    # C-rate = charge current / rated capacity = 50 mA / 100 mAh, per power module fitted. Both are electrical ratings of
    # K04 (default charger setting) and K06, they cannot be measured on the geometry.
    return {"calc_charge_c_rate": CHARGE_MA * len(part["K04"]) / (PACK_MAH * len(part["K06"]))}


HEAT_W = {"controller": 2.2e-3, "sensor": 0.2e-3, "pack": 0.4e-3}   # W in normal operation, A-17


CONDUCTIVITY = {"fabric": 0.05, "window": 167.0, "pad": 3.0, "housing": 0.25, "module": 0.3, "pack": 0.5,
                "air": 0.05}   # W/(m K); air includes radiation in the cavity. Housing, module, pack, air assumed


CONTACT_H = 1000.0             # W/(m2 K) contact conductance on each side of a thermal pad


SKIN = (36.0, 10000.0)         # skin temperature in C and coupling in W/(m2 K), practically a fixed temperature


ROOM = (25.0, 5.0)             # room temperature in C and heat transfer outside in W/(m2 K)


SOURCE_T = -10000.0            # C, far away fictitious temperature that turns a margin into a prescribed heat flow


FABRIC_CASES = {"skin": (0.5, 0.9), "skin_thick": (1.2, 0.9), "skin_coarse": (0.5, 1.8), "skin_thick_coarse": (1.2, 1.8)}
# mm sock layer at both corners of A-17 and mesh size; the fine cases show the mesh convergence


def _heat_source(centre, size, power):
    """Hollow in a body whose walls give off power in W. Returns the cutting tool and the margin condition.

    The solver only knows margins q = alpha * (t - T) into the body. With t = SOURCE_T far below T and a small negative
    alpha, q is constant to about 0.1 %. All sources share the lowest t, so the solver reports t_outer_max_c as the hottest
    source wall. Without other sources that is the hottest place of the model, apart from the skin itself.
    """
    (x, y, z), (a, b, c) = centre, size
    area = 2 * (a * b + b * c + c * a) * 1e-6
    e = 0.01
    box = [x - a / 2 - e, y - b / 2 - e, z - c / 2 - e, x + a / 2 + e, y + b / 2 + e, z + c / 2 + e]
    return _cbox(x, y, a, b, z - c / 2, z + c / 2), {"box": box, "t": SOURCE_T, "alpha": power / area / (SOURCE_T - SKIN[0])}


def _skin_case(p, d, name, fabric, mesh):
    """Steady heat flow through pod and sock layer in normal operation, with simplified bodies at the real positions."""
    L, W, H, w, tw = d["L"], d["W"], d["H"], d["w"], d["tw"]
    r = _routing(d)
    windows = [_cbox(*d["win_in"], WINDOW, WINDOW, 0, tw), _cbox(*d["win_out"], WINDOW, WINDOW, H - tw, H)]
    pads = [_cbox(*d["win_in"], PAD[0], PAD[0], tw, d["sens_in_z"]), _cbox(*d["win_out"], PAD[0], PAD[0], d["sens_out_z"], H - tw)]
    sensors = [_sensor(d, d["win_in"], d["sens_in_z"], 1), _sensor(d, d["win_out"], d["sens_out_z"], -1)]
    zt = r["board_z"] + CTRL_PCB
    ctrl = _cbox(d["ctrl_x"], d["ctrl_y"], CTRL[0], CTRL[1], r["board_z"], zt)
    ctrl += _cbox(_shield_x(d), d["ctrl_y"], SHIELD, SHIELD, zt, w + CTRL[2])
    pack = _cbox(0, d["pack_y"], p["battery_length"], PACK[0], d["pack_z"], d["pack_z"] + PACK[1])
    # heat sources in the bodies
    inner = SENSOR_CONTACT[1] + (SENSOR_H - SENSOR_CONTACT[1]) / 2
    margin = []
    for i, (xy, z) in enumerate(((d["win_in"], d["sens_in_z"] + inner), (d["win_out"], d["sens_out_z"] - inner))):
        tool, m = _heat_source((*xy, z), (2, 2, 0.3), HEAT_W["sensor"])
        sensors[i] -= tool
        margin.append(m)
    tool, m = _heat_source((_shield_x(d), d["ctrl_y"], (zt + w + CTRL[2]) / 2), (SHIELD / 2, SHIELD / 2, 1), HEAT_W["controller"])
    ctrl -= tool
    margin.append(m)
    tool, m = _heat_source((0, d["pack_y"], d["pack_z"] + PACK[1] / 2), (p["battery_length"] / 2, PACK[0] / 2, 1), HEAT_W["pack"])
    pack -= tool
    margin.append(m)
    # housing, and the air that fills the rest of it
    room = _cbox(0, 0, 2 * d["xi"], 2 * d["yi"], w, d["z_lid"])
    room += _cbox(*d["win_in"], WINDOW, WINDOW, tw, w + 1) + _cbox(*d["win_out"], WINDOW, WINDOW, d["z_lid"] - 1, H - tw)
    housing = _cbox(0, 0, L, W, 0, H) - room - _cbox(*d["win_in"], WINDOW, WINDOW, -1, w) - _cbox(*d["win_out"], WINDOW, WINDOW, H - 1, H + 1)
    bars = [_box(x, x + RIB, d["cy0"], d["cy1"], w, r["board_z"]) for x in (d["cx0"], d["cx1"] - RIB)]
    air = room
    filled = [*pads, _sensor(d, d["win_in"], d["sens_in_z"], 1), _sensor(d, d["win_out"], d["sens_out_z"], -1), *bars,
              _cbox(d["ctrl_x"], d["ctrl_y"], CTRL[0], CTRL[1], r["board_z"], zt),
              _cbox(_shield_x(d), d["ctrl_y"], SHIELD, SHIELD, zt, w + CTRL[2]),
              _cbox(0, d["pack_y"], p["battery_length"], PACK[0], d["pack_z"], d["pack_z"] + PACK[1])]
    for body in filled:
        air -= body
    # pad with both contacts in series: t / lambda_eff = t / lambda + 2 / h
    lam = dict(CONDUCTIVITY)
    thick = d["pad_t"] / 1000
    lam["pad"] = thick / (thick / lam["pad"] + 2 / CONTACT_H)
    groups = {"fabric": [_cbox(0, 0, L, W, -fabric, 0)], "window": windows, "pad": pads, "housing": [housing, *bars],
              "module": [*sensors, ctrl], "pack": [pack], "air": air.solids()}
    x, y = L / 2, W / 2
    outside = [[-x, -y, H, x, y, H], [-x, -y, 0, -x, y, H], [x, -y, 0, x, y, H], [-x, -y, 0, x, -y, H], [-x, y, 0, x, y, H]]
    return {
        "name": name, "kind": "heat", "title": f"Skin-side temperature in normal operation, {fabric:g} mm sock layer, mesh {mesh:g} mm",
        "solid": [{"form": f, "lambda": lam[g]} for g, fs in groups.items() for f in fs], "mesh": mesh,
        "margin": [{"box": [-x, -y, -fabric, x, y, -fabric], "t": SKIN[0], "alpha": SKIN[1]},
                   {"box": outside, "t": ROOM[0], "alpha": ROOM[1]}, *margin],
        "assumption": "3 mW in total, full contact over the whole pod floor, key corner, cover knit, posts, tails and gasket left out, "
                      "normal operation only, no fault"}


def fem(p, part):
    """A-17 with the thinnest and the thickest sock layer, each with 1.8 and 0.9 mm mesh, independent of fabric_thickness.
    0.9 mm is the finest mesh the solver accepts here, it coarsens a requested 0.5 mm to that by itself.

    Hottest skin-side temperature = max(36 C skin, t_outer_max_c), because heat only enters at the skin and at the sources.
    t_inner_min_c is the coldest place of the skin contact, kb has no meaning here.
    """
    d = shared(p)
    return [_skin_case(p, d, name, t, mesh) for name, (t, mesh) in FABRIC_CASES.items()]


def _pocket_levels(H):
    """Undersides of the tucked flap and of the channel strip. The flap hem under the strip is two layers thick."""
    z_flap = H + COVER_T + LAYER_GAP
    return z_flap, z_flap + 2 * COVER_T + LAYER_GAP


def _tunnel(x_open, x1, y, z1, offset, rv, rt=0.0):
    """Body from z = 0 to z1 and x_open to x1, half width y, cut square at x_open, key corner at +x +y.
    offset = distance outside the pod outline, rv rounds the vertical corners at x1, rt the upper edge."""
    b = _keyed(_box(-3 * x1, x1, -y, y, 0, z1), _key_leg(-offset))
    b = fillet(b.edges().filter_by(Axis.Z), rv)
    if rt:
        b = fillet(b.edges().group_by(Axis.Z)[-1], rt)
    return b & _box(x_open, x1 + 1, -y - 1, y + 1, -1, z1 + 1)


def _stitches(path, z):
    """Seam threads along a path in the xy plane, half sunk into the knit whose upper face is at z."""
    length, pitch, width, height = STITCH
    n = int(path.length / pitch)
    out = []
    for i in range(n):
        u = (i + 0.5) / n
        point, along = path @ u, path % u
        out.append(Pos(point.X, point.Y, 0) * Rot(0, 0, degrees(atan2(along.Y, along.X)))
                   * _cbox(0, 0, length, width, z - height, z + height))
    return out


def _flap(xc, yw, H):
    """Flap of K10: foot sewn to the panel, end wall over the whole opening, tongue with folded hem at the tip."""
    t, g = COVER_T, LAYER_GAP
    z_flap, _ = _pocket_levels(H)
    x_tip = -xc + FLAP_GRIP + FLAP_OVERLAP
    r = 2 * g                                                  # inner fold radius, clears the edge of the cover
    outer = _box(-xc - t, x_tip, -yw, yw, 0, z_flap + t)
    outer = fillet(outer.edges().filter_by(Axis.Y).group_by(Axis.X)[0].sort_by(Axis.Z)[-1], r + t)
    inner = _box(-xc, x_tip + 1, -yw - 1, yw + 1, -1, z_flap)
    inner = fillet(inner.edges().filter_by(Axis.Y).group_by(Axis.X)[0].sort_by(Axis.Z)[-1], r)
    k = outer - inner
    # hem: tongue folded back from the tip up to the mouth of the channel
    k += _box(x_tip - FLAP_OVERLAP + MOUTH + g, x_tip, -yw, yw, z_flap, z_flap + 2 * t)
    # shoulders: the end wall follows the rounded cover edge with a 45 degree cut, so the pod corners stay covered,
    # then the free strip narrows to the width of the tongue in front of the channel
    y0, y1, y2 = FLAP_W / 2, yw - COVER_R[1] - t, yw + 1
    z0, z1, x0 = H + t, H + 10 * t, x_tip - FLAP_OVERLAP - g
    for s in (-1, 1):
        side = Polyline((s * y1, z0), (s * y2, z0 - (y2 - y1)), (s * y2, z1), (s * y1, z1), close=True)
        k -= extrude(make_face(Plane.YZ * side), 2 * xc, both=True)
        plan = Polyline((-xc, s * y1), (x0, s * y0), (x_tip + 1, s * y0), (x_tip + 1, s * y2), (-xc, s * y2), close=True)
        k -= extrude(make_face(Plane.XY.offset(z0) * plan), z1 - z0, dir=(0, 0, 1))
    foot = _box(-xc - t - SEAM_W, -xc, -yw, yw, 0, t)
    foot = fillet(foot.edges().filter_by(Axis.Z).group_by(Axis.X)[0], SEAM_W / 2)
    return k + foot


def _channel(xc, H):
    """Channel of K10: strip sewn to the cover on both sides and at the +x end, folded inwards at the mouth."""
    t, g = COVER_T, LAYER_GAP
    z_flap, z_strip = _pocket_levels(H)
    x0 = -xc + FLAP_GRIP
    x1, y = x0 + FLAP_OVERLAP + g, FLAP_W / 2 + g
    k = _box(x0, x1 + CHANNEL_SEAM, -y - CHANNEL_SEAM, y + CHANNEL_SEAM, H + t, z_strip + t)
    k = fillet(k.edges().filter_by(Axis.Z), CHANNEL_SEAM / 2)
    k -= _box(x0 - 1, x1, -y, y, H, z_strip)
    return k + _box(x0, x0 + MOUTH, -y, y, z_flap + t + g, z_strip + t)


@lru_cache(maxsize=16)
def _pocket(L, W, H, fabric):
    """K10: sock panel (the only layer under the window), cover closed at +x, flap in its channel at -x, seams."""
    t = COVER_T
    e = POCKET_EASE / 2
    xc, yc = L / 2 + e, W / 2 + e
    x_open = -xc + LAYER_GAP                                   # free edge of the insertion opening
    rv, rt = COVER_R
    panel = _cbox(0, 0, L + PANEL_EXTRA[0], W + PANEL_EXTRA[1], -fabric, 0)
    panel = fillet(panel.edges().filter_by(Axis.Z), rv + t + SEAM_W)
    cover = _tunnel(x_open, xc + t, yc + t, H + t, e + t, rv + t, rt + t)
    cover += _tunnel(x_open, xc + t + SEAM_W, yc + t + SEAM_W, t, e + t + SEAM_W, rv + t + SEAM_W)
    cover -= _tunnel(x_open - 1, xc, yc, H, e, rv, rt)
    k = panel + cover + _channel(xc, H) + _flap(xc, yc + t, H)
    # seams: cover on panel, flap foot on panel, channel on cover
    s, c = SEAM_W / 2, CHANNEL_SEAM / 2
    x, y, leg = xc + t + s, yc + t + s, _key_leg(-(e + t + s))
    threads = _stitches(FilletPolyline((x_open, -y), (x, -y), (x, y - leg), (x - leg, y), (x_open, y), radius=rv + t + s), t)
    threads += _stitches(Line((-x, -yc + s), (-x, yc - s)), t)
    x0, y = -xc + FLAP_GRIP, FLAP_W / 2 + LAYER_GAP + c
    x1 = x0 + FLAP_OVERLAP + LAYER_GAP + c
    z = _pocket_levels(H)[1] + t
    threads += _stitches(FilletPolyline((x0, -y), (x1, -y), (x1, y), (x0, y), radius=c), z)
    return k.fuse(*threads)


USB_OVERHANG = 1.2             # K04 receptacle beyond the front edge of the 21 mm board (assumed, measure before printing)


USB_OVERMOULD = (12.35, 6.5)   # largest usual USB-C cable overmould: width, height


PAD_SQUEEZE = 0.3              # designed compression of K08, takes up the tolerance of the printed stack


STACK_TOL = 0.2                # +/- mm of a sensing stack, ISO 2768-m for 12 mm


FOAM = (10.0, 1.5, 1.0)        # K06 soft PU foam laminated on the pouch: square size, free and installed thickness


FOAM_PLATE = (1.2, 2.5, 8.0)   # lid shelf above the foam: thickness, rib length in x, rib width in y


RESISTOR = (0.5, 1.0, 0.35)    # R1, R2 on K05, 0402 pull-ups: x, y, height


SCREW_CORE = 1.1               # core hole in K01, the M1.4 screw forms its thread in it


PA12_SHEAR = 20.0              # MPa shear strength of printed PA12, about half the tensile strength, assumed


PLUG_GAP = 0.4                 # receptacle front behind the recess floor where the cable overmould stops


PLUG_FLANGE_LOW = 2.5          # plug flange below the port axis; the recess below it stays free for the fingernail


PLUG_SLEEVE = (3.0, 0.2)       # plug sleeve inside the receptacle: length, clearance around the contact tongue


KEY = 8.0                      # leg of the 45 degree corner at +x +y that keys the pod in the pocket


MARK = (3.0, 0.3, -9.0)        # lid marking: letter height, greatest depth, y position


def _key_leg(inset):
    """Leg of the key corner of an outline that runs parallel inside the pod outline (negative inset: outside)."""
    return KEY - (2 - sqrt(2)) * inset


def _keyed(b, leg):
    """Cuts the vertical edge at +x +y of a box."""
    return chamfer(b.edges().filter_by(Axis.Z).sort_by(lambda e: e.center().X + e.center().Y)[-1], leg)


def _plan(d, inset, z0, z1):
    """Prism over the pod outline moved inwards by inset, with the key corner, without roundings."""
    return _keyed(_cbox(0, 0, d["L"] - 2 * inset, d["W"] - 2 * inset, z0, z1), _key_leg(inset))


def _ring(d, inset, t, z0, z1):
    """Ring parallel to the pod outline, outer face at inset, width t."""
    return _plan(d, inset, z0, z1) - _plan(d, inset + t, z0 - 1, z1 + 1)


@lru_cache(maxsize=4)
def _marking():
    """Outline of the lid marking at z = 0: arrow with FLAP towards the flap end, OUT for the side away from the skin."""
    h, _, y = MARK
    arrow = make_face(Polyline((-4.5 * h - h, y), (-4.5 * h, y - h / 2), (-4.5 * h, y + h / 2), close=True))
    return [*arrow.faces(), *(Pos(-2.9 * h, y) * Text("FLAP", font_size=h)).faces(),
            *(Pos(2.9 * h, y) * Text("OUT", font_size=h)).faces()]


def _usb_bore(d, x0, x1, grow=0.0):
    """Inside of the USB-C shell between x0 and x1, larger by grow on every side."""
    b, h = USB_SHELL[1] / 2 - USB_SHELL_WALL + grow, USB_SHELL[2] / 2 - USB_SHELL_WALL + grow
    k = _box(x0, x1, d["ctrl_y"] - b, d["ctrl_y"] + b, d["usb_z"] - h, d["usb_z"] + h)
    return fillet(k.edges().filter_by(Axis.X), USB_SHELL[2] / 3 - USB_SHELL_WALL + grow)


def free_seal(p):
    """K03 as it is moulded, without load. The mould and the free dimensions on the K03 drawing follow this shape."""
    return _seal(shared(p), p["seal_compression"])


def _sensor_flex(d):
    """K05: one custom flex circuit with both sensors.

    A single layer under the controller carries 3V3, GND, SDA and SCL to the castellated pads: D4, D5 at the +y edge and
    3V3, GND at the -y edge, because K04 has them on opposite sides. Every pad occurs once and is soldered from the
    open board edge. The ADD0 straps (inner to GND, outer to 3V3) are tracks beside the sensors, so four conductors are
    enough in each branch. R1 and R2 sit on the inner sensor board beside the contact zone.
    """
    r, (fw, ft) = _routing(d), FLEX
    z0, zb = r["z_tail"], r["z_tail"] + ft / 2
    # bus and foot under the controller
    k = _box(*r["bus_x"], r["edge_lo"], r["edge_hi"], z0, z0 + ft)
    k += _box(r["bus_x"][0], r["foot_x1"], r["edge_lo"], r["edge_lo"] + fw, z0, z0 + ft)
    # inner branch: steps through the -x controller stop
    wx, wy = d["win_in"]
    x0, y = wx + d["sb"] / 2, sum(r["inner_y"]) / 2
    za = d["sens_in_z"] + SENSOR_CONTACT[1] + ft / 2
    k += _strip([(x0 - 1, y, za), (x0 + FLEX_FOLD, y, za), (d["cx0"] - RIB - FLEX_FOLD, y, zb), (sum(r["bus_x"]) / 2, y, zb)],
                FLEX_FOLD, Rectangle(fw, ft), (0, 1, 0))
    k += _sensor(d, d["win_in"], d["sens_in_z"], 1)
    xr = wx - (SENSOR_CONTACT[0] + d["sb"]) / 4                      # middle of the free board margin
    for s in (-1, 1):
        k += _cbox(xr, wy + s * RESISTOR[1], RESISTOR[0], RESISTOR[1], za - ft / 2 - RESISTOR[2], za)
    # outer branch: drops through the separator and folds under the board
    (x0, x1), (y0, y1) = r["outer_x"], r["outer_y"]
    zt, x = d["sens_out_z"] - SENSOR_CONTACT[1], (x0 + x1) / 2
    k += _sensor(d, d["win_out"], d["sens_out_z"], -1)
    k += _box(d["win_out"][0], x1, y0, y1, zt - ft, zt)
    pts = [(x, y1 - 1, zt - ft / 2), (x, d["sep_y"], zt - ft / 2), (x, d["sep_y"], zb), (x, r["edge_hi"] - fw, zb)]
    k += _strip(pts, FLEX_FOLD, Rectangle(fw, ft), (1, 0, 0))
    return k + _box(r["bus_x"][0], x1, r["edge_hi"] - fw, r["edge_hi"], z0, z0 + ft)


def _cable_stop(solids, y, z, x_front):
    """x where the largest usual overmould stops on the housing when a cable is pushed straight in, plug K03 pulled out."""
    probe = _cbox(x_front + 5, y, 10, USB_OVERMOULD[0], z - USB_OVERMOULD[1] / 2, z + USB_OVERMOULD[1] / 2)
    hits = [(s & probe) for s in solids]
    return max([x_front] + [f.bounding_box().max.X for h in hits if h for f in h.faces()])


def _standouts(solids, pocket, H, ease):
    """How far the pod stands out of the unstretched pocket opening in each orientation: seated, turned 180 degrees about z, x, y.

    ease = measured play in x, y. The sewn corner is found along the plan diagonal: points of the seam lie on x + y = line.
    In the best case the pod is pushed to -y by half the play; the key corner then limits its x position.
    """
    hits = pocket.find_intersection_points(Axis((0, 0, H / 2), (1, 1, 0)))
    line = min(h[0].X + h[0].Y for h in hits if h[0].X > 0)
    pts = [v for s in solids for v in s.tessellate(0.05)[0]]
    out = []
    for a, b in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
        reach = max(a * v.X + b * v.Y for v in pts)
        dx = min(ease[0] / 2, line - reach + ease[1] / 2)
        out.append(max(0.0, -ease[0] / 2 - dx))
    return out
