"""Manual changes that are applied to the model after build(p). They are stored as data in hand.json, not in the code.

That is why they survive new dimensions and new agent code. Types:
  hole       round through hole, position as distance to one side of the part
  cutout rectangular through cut-out, otherwise like hole
  file      a part edited externally (Inventor) replaces the generated one as long as its original shape is the same
Every change yields one row for the check. Whatever no longer fits is not applied but reported as violated.
"""
import itertools
import json

import numpy as np

XYZ = "XYZ"


class DoesNotFit(ValueError):
    pass


def _box(t):
    b = t.bounding_box()
    return np.array([list(b.min), list(b.max)], float)


def identifier(t):
    """Fingerprint of the shape in place: bounding box, volume, number of faces."""
    b = _box(t)
    return {"min": [round(x, 2) for x in b[0]], "max": [round(x, 2) for x in b[1]], "volume": round(sum(s.volume for s in t.solids()), 1), "faces": len(t.faces())}


def same_shape(a, b):
    """Bounding dimensions, volume and number of faces equal. The position may shift when the assembly next to it grows."""
    ga, gb = (np.array(k["max"]) - np.array(k["min"]) for k in (a, b))
    return np.allclose(ga, gb, atol=0.05) and abs(a["volume"] - b["volume"]) <= 1e-4 * a["volume"] + 0.5 and a["faces"] == b["faces"]


# ---------------------------------------------------------------- How is one instance placed relative to another?
def _points(t):
    return np.array([list(v.center()) for v in t.vertices()] + [list(f.center()) for f in t.faces()], float)


ROTATIONS = sorted((np.array([[s[i] if j == q[i] else 0 for j in range(3)] for i in range(3)], float) for q in itertools.permutations(range(3))
                    for s in itertools.product((1, -1), repeat=3)), key=lambda m: (np.linalg.det(m) < 0, -np.trace(m)))   # unchanged first, mirrored last


def position(a, b):
    """(M, v) with b = M·a + v for instances rotated or mirrored parallel to the axes, otherwise None."""
    pa, pb = _points(a), _points(b)
    if len(pa) != len(pb):
        return None
    ma, mb = _box(a).mean(0), _box(b).mean(0)
    pa, dest = pa - ma, pb - mb
    for m in ROTATIONS:
        q = pa @ m.T
        if np.allclose(np.sort(q, 0), np.sort(dest, 0), atol=0.05) and all(np.abs(dest - x).max(1).min() < 0.05 for x in q):
            return m, mb - m @ ma
    return None


def move(t, m, v):
    from build123d import Location, Plane, Vector
    if np.linalg.det(m) < 0:
        t, m = t.mirror(Plane.YZ), m @ np.diag([-1.0, 1, 1])
    site = Location(Plane(origin=Vector(*v), x_dir=Vector(*m[:, 0]), z_dir=Vector(*m[:, 2])))
    return site * t


# ---------------------------------------------------------------- Hole and cut-out
def _anchor(b, axis, w):
    return {"min": b[0][axis] + w["mm"], "centre": b.mean(0)[axis] + w["mm"], "max": b[1][axis] - w["mm"]}[w["start"]]


def _walls(t, point, n):
    """Material sections [(from, to)] along the hole axis, counted from the side of the bounding box."""
    from build123d import Edge, Vector
    deep = float(np.abs(np.dot(_box(t)[1] - _box(t)[0], n)))
    s = t.intersect(Edge.make_line(Vector(*(point + 5 * n)), Vector(*(point - (deep + 5) * n))))
    pieces = [e for x in (s if isinstance(s, (list, tuple)) else [s] if s is not None else []) for e in x.edges()]
    ab = lambda p: float(np.dot(np.array(list(p)) - point, -n))  # noqa: E731
    return sorted(tuple(sorted((ab(e @ 0), ab(e @ 1)))) for e in pieces if e.length > 1e-3)


def _solid(a, axis, centre, length):
    from build123d import Box, Cylinder, Pos, Rot
    if a["kind"] == "hole":
        return Pos(*centre) * {0: Rot(0, 90, 0), 1: Rot(90, 0, 0), 2: Rot(0, 0, 0)}[axis] * Cylinder(a["d"] / 2, length)
    mass, (u, v) = [length] * 3, cross_axes(axis)
    mass[u], mass[v] = a["b"], a["h"]
    return Pos(*centre) * Box(*mass)


def cross_axes(axis):
    """The two axes in the face: horizontal (u), vertical (v)."""
    return {0: (1, 2), 1: (0, 2), 2: (0, 1)}[axis]


def _cut(a, shapes, kt):
    nr = a.get("instance", 1)
    if nr > len(shapes):
        raise DoesNotFit(f"Instance {nr} no longer exists")
    t = shapes[nr - 1]
    axis, b = XYZ.index(a["area"][1].upper()), _box(t)
    n = np.zeros(3)
    n[axis] = 1 if a["area"][0] == "+" else -1
    point = np.zeros(3)
    point[axis] = b[1 if n[axis] > 0 else 0][axis]
    u, v = cross_axes(axis)
    point[u], point[v] = _anchor(b, u, a["u"]), _anchor(b, v, a["v"])
    walls = _walls(t, point, n)
    if not walls:
        raise DoesNotFit("hits no material at this point")
    if a["through"] != "everything":   # the wall that was clicked, it stays the nearest one with other dimensions too
        walls = [min(walls, key=lambda w: abs(w[0] - a.get("depth_from", 0)))]
    if a["through"] == "depth":
        walls = [(walls[0][0], min(walls[0][1], walls[0][0] + a["depth"]))]
    area = np.pi * a["d"] ** 2 / 4 if a["kind"] == "hole" else a["b"] * a["h"]
    sections = []
    for start, end in walls:
        # some excess at the front against coincident faces, at the back only for through cuts
        c = start - 0.05, end + (0.05 if a["through"] != "depth" else 0)
        sections.append((_solid(a, axis, point - n * sum(c) / 2, c[1] - c[0]), point - n * (start + end) / 2))
    if edge := a.get("edge"):   # a wish from a published configurator: the same cut, wider by the distance, has to lie in the material as well
        wide = a | ({"d": a["d"] + 2 * edge} if a["kind"] == "hole" else {"b": a["b"] + 2 * edge, "h": a["h"] + 2 * edge})
        wide_area = np.pi * wide["d"] ** 2 / 4 if a["kind"] == "hole" else wide["b"] * wide["h"]
        for start, end in walls:
            left = t - _solid(wide, axis, point - n * (start + end) / 2, end - start)
            if sum(s.volume for s in t.solids()) - sum(s.volume for s in left.solids()) < 0.995 * wide_area * (end - start):
                raise DoesNotFit(f"is closer than {edge:g} mm to an edge, a bend or another opening")
    new, previous = t, sum(s.volume for s in t.solids())
    for k, _ in sections:
        new = new - k
    travel, target = previous - sum(s.volume for s in new.solids()), area * sum(w[1] - w[0] for w in walls)
    if travel < 0.995 * target:
        raise DoesNotFit("is not entirely within the material, it cuts an edge, an existing hole or a bend")
    if len(new.solids()) != len(t.solids()):
        raise DoesNotFit("would split the part")
    positions = [(np.eye(3), np.zeros(3)) if i == nr - 1 else position(t, f) for i, f in enumerate(shapes)]
    if None in positions:
        raise DoesNotFit("the instances of this part are not identical or are not parallel to the axes")
    if kt:
        _in_blank(a, kt, t, sections, n)
    return [new if i == nr - 1 else move(new, *q) for i, q in enumerate(positions)]


def _in_blank(a, kt, t, sections, n):
    """Enters the cut-out into the bent part so that flat pattern, laser DXF and bending rules know it."""
    q = position(kt.part(), t)
    if q is None:
        raise DoesNotFit("the position of the blank cannot be determined")
    if a["through"] == "depth":
        raise DoesNotFit("sheet metal only allows through cuts, no depth")
    m, v = q
    nl = m.T @ n
    axis = XYZ.index(a["area"][1].upper())
    for _, p in sections:
        x, y, z = (float(c) for c in m.T @ (p - v))
        if abs(nl[2]) > 0.99 and z < kt.thickness:
            if a["kind"] == "hole":
                kt.holes = [*kt.holes, (x, y, a["d"])]
            else:
                world = np.zeros(3)
                world[cross_axes(axis)[0]], world[cross_axes(axis)[1]] = a["b"], a["h"]
                bx, by, _ = np.abs(m.T @ world)
                kt.cutouts = [*kt.cutouts, tuple(round(float(c), 4) for c in (x - bx / 2, y - by / 2, bx, by))]
        elif a["kind"] == "hole":
            side = ("left" if x < kt.width / 2 else "right") if abs(nl[0]) > 0.99 else "bottom" if y < kt.height / 2 else "top"
            kt.flange_holes = [*kt.flange_holes, (side, y if side in ("left", "right") else x, z, a["d"])]
        else:
            raise DoesNotFit("in sheet metal a cut-out is only possible in the base, not in a flange")


# ---------------------------------------------------------------- File from Inventor
def _replace(a, shapes, folder):
    from build123d import Compound, import_step
    now_time = identifier(shapes[0])
    if not same_shape(a["state"], now_time):
        raise DoesNotFit("the generated part now has a different shape than when it was edited. The generated part is used. "
                         "Please repeat the change on the new state and upload the file again")
    k = import_step(str(folder / "hand" / a["file"])).solids()
    if not k:
        raise DoesNotFit("the file contains no solid body")
    form = k[0] if len(k) == 1 else Compound(children=list(k))
    # The file uses the coordinates from back then, instance 1 may have moved since
    basis, out = np.array(now_time["min"]) - np.array(a["state"]["min"]), []
    for i, f in enumerate(shapes):
        q = (np.eye(3), np.zeros(3)) if i == 0 else position(shapes[0], f)
        if q is None:
            raise DoesNotFit("the instances of this part are not identical or are not parallel to the axes")
        out.append(move(form, q[0], q[0] @ basis + q[1]))
    return out


def text(a):
    was = {"hole": lambda: f"Hole Ø {a['d']:g} mm", "cutout": lambda: f"Cut-out {a['b']:g} × {a['h']:g} mm",
           "file": lambda: "Externally edited part"}[a["kind"]]()
    return f"Manual: {was}" + (f" in {a['part']}" if a["part"] else "") + (f", {a['remark']}" if a.get("remark") else "")


def apply_an(folder, parts, metal_sheets, only_sections=False):
    """Changes parts and metal_sheets in place. Returns (check rows, parts replaced by files)."""
    d = folder / "hand.json"
    item_rows, replaced = [], set()
    for a in json.loads(d.read_text(encoding="utf-8")) if d.exists() else []:
        if only_sections and a["kind"] == "file":
            continue
        z = {"id": a["id"], "kind": "F", "text": text(a), "status": "met", "hand": True}
        k = a["part"]
        try:
            if k not in parts:
                raise DoesNotFit("this part no longer exists")
            if a["kind"] == "file":
                parts[k] = _replace(a, parts[k], folder)
                replaced.add(k)
            else:
                parts[k] = _cut(a, parts[k], None if k in replaced else metal_sheets.get(k))
        except DoesNotFit as e:
            z |= {"status": "violated", "text": f"{z['text']}: {e}"}
        item_rows.append(z)
    return item_rows, replaced

