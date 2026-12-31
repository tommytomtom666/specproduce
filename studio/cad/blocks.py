"""Building blocks: small Python functions on top of the base model, one per file under blocks/.

    from blocks import block, mm, count

    @block("Leash plate")
    def leash_plate(a, width=mm("Width of the plate", 40, 20, 60)):
        at = a.place("K03", side="+y", from_right=95, from_bottom=16)
        a.plate("Leash plate", at, width=width, height=20, thickness=4, material="Aluminium", density=2700)
        a.drill(at, d=6.5, count=2, spacing=width - 16)

model.py stays as it is. The name of the function is the switch of the block in the configurator, its arguments become the fields leash_plate_width and so on.
The first half of this file reads the code without running it, that is all the web server does. The second half runs it in the CAD process.
"""
import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

NAME = re.compile(r"[a-z][a-z0-9_]{1,30}")
AXES = {"x": ("left", "right"), "y": ("front", "rear"), "z": ("bottom", "top")}
SIDES = ("+x", "-x", "+y", "-y", "+z", "-z")
PARTS = ("plate", "add")   # calls that create a component
CALLS = ("place", "plate", "add", "drill", "cutout")
OWN = "Building block "   # marks what a block brought into the specification, followed by its name


class BlockError(ValueError):
    """line is the place in the file of the block."""
    def __init__(self, text, line=None):
        super().__init__(text)
        self.line = line


# ---------------------------------------------------------------- What a field of a block is
@dataclass(frozen=True)
class Field:
    label: str
    value: float
    min: float
    max: float
    integer: bool = False


def mm(label, value, min, max):  # noqa: A002
    """A dimension in mm that can be set in the configurator."""
    return Field(label, value, min, max)


def count(label, value, min, max):  # noqa: A002
    """A number of pieces that can be set in the configurator."""
    return Field(label, value, min, max, True)


def block(label, default=False, controls=()):
    """Makes the function below a building block with a switch in the configurator. controls names parts of the base model that model.py leaves out while the switch is off."""
    def mark(function):
        return function
    return mark


# ---------------------------------------------------------------- Reading without running
@dataclass
class Argument:
    name: str
    code: str
    value: object = None      # the number or text if it is written out
    field: str | None = None  # the field of the block it takes its value from


@dataclass
class Row:
    """One call at the top level of the function, such as a.drill(at, d=6.5)."""
    kind: str
    line: int
    code: str
    variable: str | None
    arguments: list[Argument]


@dataclass
class Block:
    name: str
    label: str
    default: bool
    purpose: str
    fields: dict[str, Field]
    parts: list[dict]
    rows: list[Row]
    controls: list[str] = field(default_factory=list)

    @property
    def parameters(self):
        return [self.name, *(f"{self.name}_{n}" for n in self.fields)]


def _literal(n, what, kind=(int, float)):
    try:
        x = ast.literal_eval(n)
    except ValueError:
        x = None
    if not isinstance(x, kind) or kind != bool and isinstance(x, bool):
        raise BlockError(f"{what} has to be written out here, a calculation is not possible", n.lineno)
    return x


def _call_name(n):
    return n.func.id if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) else ""


def _field(name, n):
    kind = _call_name(n)
    if kind not in ("mm", "count"):
        raise BlockError(f"The argument {name} needs a field such as mm(\"Width\", 40, 20, 60) or count(\"Number of holes\", 2, 1, 6)", n.lineno)
    given = dict(zip(("label", "value", "min", "max"), n.args)) | {k.arg: k.value for k in n.keywords}
    if set(given) != {"label", "value", "min", "max"}:
        raise BlockError(f"{kind}() needs a label, the value, the smallest and the largest value", n.lineno)
    f = Field(_literal(given["label"], "The label", str).strip(), *(float(_literal(given[k], "A limit")) for k in ("value", "min", "max")), kind == "count")
    if not f.label or not f.min <= f.value <= f.max:
        raise BlockError(f"{name}: a label is needed, and the value has to lie between the smallest and the largest value", n.lineno)
    if f.integer and any(x != int(x) for x in (f.value, f.min, f.max)):
        raise BlockError(f"{name}: count() only takes whole numbers", n.lineno)
    return f


def _method(n):
    return n.func.attr if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) else ""


POSITIONAL = {"place": ("part", "side"), "plate": ("name", "at", "width", "height", "thickness"), "add": ("name", "shape", "at"), "drill": ("at", "d"), "cutout": ("at", "width", "height")}


def arguments(call):
    return [*zip(POSITIONAL[_method(call)], call.args), *((k.arg, k.value) for k in call.keywords if k.arg)]


def _row(code, statement, call, fields):
    out = []
    for name, n in arguments(call):
        text = ast.get_source_segment(code, n) or ""
        try:
            value = ast.literal_eval(n)
        except ValueError:
            value = None
        out.append(Argument(name, text, value if isinstance(value, (int, float, str)) else None, n.id if isinstance(n, ast.Name) and n.id in fields else None))
    variable = statement.targets[0].id if isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Name) else None
    return Row(_method(call), call.lineno, ast.get_source_segment(code, call) or "", variable, out)


def function(tree):
    """The function of the block, the only one with @block."""
    found = [(n, d) for n in tree.body if isinstance(n, ast.FunctionDef) for d in n.decorator_list if _call_name(d) == "block"]
    if len(found) != 1:
        raise BlockError("The file needs exactly one function with @block(\"Name\") above it")
    return found[0]


def read(name: str, code: str) -> Block:
    """What the file declares. BlockError says what is missing and in which line."""
    if not NAME.fullmatch(name):
        raise BlockError("The name may only contain lowercase letters, digits and _ and must start with a letter")
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise BlockError(f"Syntax error in line {e.lineno}: {e.msg}", e.lineno) from None
    f, mark = function(tree)
    if f.name != name:
        raise BlockError(f"The function has to be called {name}, like the file", f.lineno)
    given = dict(zip(("label", "default", "controls"), mark.args)) | {k.arg: k.value for k in mark.keywords}
    if "label" not in given:
        raise BlockError("@block needs a name for the switch in the configurator", mark.lineno)
    label = _literal(given["label"], "The name", str).strip()
    if not 2 <= len(label) <= 40:
        raise BlockError("The name of a building block has 2 to 40 characters", mark.lineno)
    default = _literal(given["default"], "default", bool) if "default" in given else False
    controls = list(_literal(given["controls"], "controls", (list, tuple))) if "controls" in given else []
    if not all(isinstance(k, str) and re.fullmatch(r"K\d{2}", k) for k in controls):
        raise BlockError("controls lists parts of the base model such as [\"K10\"]", mark.lineno)
    a = f.args
    if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or not a.args or len(a.defaults) != len(a.args) - 1:
        raise BlockError("The function takes the assembly first, then only fields such as width=mm(\"Width\", 40, 20, 60)", f.lineno)
    fields = {x.arg: _field(x.arg, d) for x, d in zip(a.args[1:], a.defaults)}
    top = {id(c): s for s in f.body for c in [s.value if isinstance(s, (ast.Expr, ast.Assign)) else None] if isinstance(c, ast.Call)}
    parts, rows = [], []
    for n in ast.walk(f):
        kind = _method(n)
        if kind not in CALLS or n.func.value.id != a.args[0].arg:
            continue
        if id(n) in top:
            rows.append(_row(code, top[id(n)], n, fields))
        if kind in PARTS:
            if id(n) not in top:
                raise BlockError("A part has to be created outside of loops and conditions, so that it has its own line in the bill of materials", n.lineno)
            x = dict(arguments(n))
            if missing := [k for k in ("name", "material", "density") if k not in x]:
                raise BlockError(f"a.{kind} needs {', '.join(missing)}", n.lineno)
            p = {"name": _literal(x["name"], "The name of a part", str).strip(), "material": _literal(x["material"], "The material", str).strip(), "density": _literal(x["density"], "The density"), "line": n.lineno}
            if not 2 <= len(p["name"]) <= 40 or p["name"] in [q["name"] for q in parts] or not p["material"] or not 10 < p["density"] < 25000:
                raise BlockError("A part needs its own name of 2 to 40 characters, a material and its density in kg/m³", n.lineno)
            parts.append(p)
    rows.sort(key=lambda r: r.line)
    return Block(name, label, default, (ast.get_docstring(f) or ast.get_docstring(tree) or label).strip(), fields, parts, rows, controls)


def names(spec) -> list[str]:
    """Building blocks that the specification knows, in the order in which they are built."""
    return [a["source"][len(OWN):] for a in spec.get("requirements") or [] if str(a.get("source", "")).startswith(OWN)]


def owner(spec, parameter) -> str | None:
    """The building block a parameter belongs to."""
    return max((n for n in names(spec) if parameter == n or parameter.startswith(n + "_")), key=len, default=None)


def hiding(spec) -> list[dict]:
    """Fields of a block that is switched off have no effect, so the configurator does not show them. Same form as a rule of the rulebook."""
    out = []
    for n in names(spec):
        if own := [p["name"] for p in spec["parameter"] if p["name"] != n and owner(spec, p["name"]) == n]:
            out.append({"id": "", "name": n, "when": [{"quantity": n, "op": "==", "value": 0}], "then": [], "hide": own})
    return out


# ---------------------------------------------------------------- Running in the CAD process
@dataclass
class Place:
    """A point on a flat side of a part. The distances to the edges stay when the part grows."""
    part: str
    data: dict                 # as in hand.json: instance, area, u, v, depth_from
    point: object
    normal: object
    attached: list = field(default_factory=list)


class Assembly:
    """The finished base model with everything earlier blocks added. a.p holds the dimensions of the base model."""
    def __init__(self, parts, p, ids, metal_sheets, marks):
        self.parts, self.p, self._ids, self._sheets, self._marks, self._block = parts, dict(p), ids, metal_sheets, marks, ""
        self._plates = set()

    # ---- Places
    def place(self, part, side, depth_from=0, instance=1, **distances):
        """side is +x, -x, +y, -y, +z or -z. Distances: from_left, from_right, from_front, from_rear, from_bottom, from_top or centre_x, centre_y, centre_z."""
        import manual_work as m
        import numpy as np
        k = self._ids.get(part, part)
        if not self.parts.get(k):
            raise BlockError(f"There is no part {part} at these dimensions")
        if side not in SIDES:
            raise BlockError(f"side has to be one of {', '.join(SIDES)}")
        if not 1 <= instance <= len(self.parts[k]):
            raise BlockError(f"{part} exists only {len(self.parts[k])} times")
        axis, at = "xyz".index(side[1]), {}
        for i in m.cross_axes(axis):
            low, high = AXES["xyz"[i]]
            given = [(s, distances.pop(n)) for s, n in (("min", f"from_{low}"), ("max", f"from_{high}"), ("centre", f"centre_{'xyz'[i]}")) if n in distances]
            if len(given) > 1:
                raise BlockError(f"Only one distance along {'xyz'[i]} is possible")
            at[i] = {"start": given[0][0], "mm": float(given[0][1])} if given else {"start": "centre", "mm": 0.0}
        if distances:
            raise BlockError(f"{', '.join(distances)} does not lie in the side {side}")
        u, v = m.cross_axes(axis)
        n = np.zeros(3)
        n[axis] = 1 if side[0] == "+" else -1
        t, b = self.parts[k][instance - 1], m._box(self.parts[k][instance - 1])
        point = np.zeros(3)
        point[axis], point[u], point[v] = b[1 if n[axis] > 0 else 0][axis], m._anchor(b, u, at[u]), m._anchor(b, v, at[v])
        if walls := m._walls(t, point, n):   # down to the material, the side of a part need not be flat
            point = point - n * min((w[0] for w in walls), key=lambda x: abs(x - depth_from))
        else:
            point = point - n * depth_from
        return Place(k, {"instance": instance, "area": side, "u": at[u], "v": at[v], "depth_from": float(depth_from)}, point, n)

    # ---- Parts
    def add(self, name, shape, at=None, material="", density=0.0):
        """A new part. With a place: X points to the right, Y up and Z away from the face. Without one the shape is where it is in the assembly."""
        k = self._ids[name]
        if at is not None:
            from build123d import Location, Plane, Vector
            import numpy as np
            up = np.array([0.0, 0, 1]) if abs(at.normal[2]) < 0.5 else np.array([0.0, 1, 0])
            shape = Location(Plane(origin=Vector(*at.point), x_dir=Vector(*np.cross(up, at.normal)), z_dir=Vector(*at.normal))) * shape
            at.attached.append(k)
        if not shape.solids():
            raise BlockError(f"{name} is not a solid body")
        self.parts[k] = [shape]
        self._marks["parts"][k] = {"block": self._block, "line": self._line()}
        return name

    def plate(self, name, at, width, height, thickness, material="", density=0.0, corner=0.0):
        """A flat plate on a face, its centre at the place."""
        from build123d import Axis, Box, Pos, fillet
        if min(width, height, thickness) <= 0:
            raise BlockError(f"{name}: width, height and thickness have to be greater than zero")
        shape = Pos(0, 0, thickness / 2) * Box(width, height, thickness)
        if corner:
            shape = fillet(shape.edges().filter_by(Axis.Z), min(corner, 0.49 * min(width, height)))
        self._plates.add(self._ids[name])
        return self.add(name, shape, at)

    # ---- Material away
    def drill(self, at, d, count=1, spacing=0.0, along=None, through="wall"):
        """Round holes through the wall and through everything attached to this place. through: "wall", "everything" or a depth in mm."""
        self._holes({"kind": "hole", "d": float(d)}, at, count, spacing, along, through)

    def cutout(self, at, width, height, count=1, spacing=0.0, along=None, through="wall"):
        """Rectangular cut-outs, otherwise like drill. width lies along the first, height along the second axis of the side."""
        self._holes({"kind": "cutout", "b": float(width), "h": float(height)}, at, count, spacing, along, through)

    def _holes(self, a, at, count, spacing, along, through):
        import manual_work as m
        import numpy as np
        axis = "xyz".index(at.data["area"][1])
        u, v = m.cross_axes(axis)
        i = u if along is None else "xyz".find(along)
        if min(a.get("d", 1), a.get("b", 1), a.get("h", 1)) <= 0 or count < 1:
            raise BlockError("Holes need a size greater than zero")
        if i not in (u, v):
            raise BlockError(f"along has to be {'xyz'[u]} or {'xyz'[v]} on this side")
        a |= {"through": "depth", "depth": float(through)} if isinstance(through, (int, float)) else {"through": through}
        for nr in range(int(count)):
            shift = (nr - (count - 1) / 2) * spacing
            x = at.data | a
            for key, j in (("u", u), ("v", v)):
                if j == i:
                    x[key] = x[key] | {"mm": x[key]["mm"] + (-shift if x[key]["start"] == "max" else shift)}
            shapes = self.parts[at.part]
            try:
                self.parts[at.part] = m._cut(x, shapes, self._sheets.get(at.part))
            except m.DoesNotFit as e:
                raise BlockError(f"The {'hole' if a['kind'] == 'hole' else 'cut-out'} in {at.part} {e}") from None
            centre = at.point.copy()
            centre[i] += shift
            mark = {k: w for k, w in a.items() if k in ("d", "b", "h")} | {"axis": axis, "block": self._block, "line": self._line()}
            for k_nr, t in enumerate(shapes, 1):
                q = (np.eye(3), np.zeros(3)) if k_nr == at.data["instance"] else m.position(shapes[at.data["instance"] - 1], t)
                if q is not None and int(np.argmax(np.abs(q[0][:, axis]))) == axis:
                    self._marks["cuts"].append(mark | {"part": at.part, "instance": k_nr, "centre": [round(float(c), 3) for c in q[0] @ centre + q[1]]})
            for k in at.attached:   # through what sits on the face as well
                t, b = self.parts[k][0], m._box(self.parts[k][0])
                deep = float(np.abs((b[1] - b[0])[axis]))
                before = sum(s.volume for s in t.solids())
                new = t - m._solid(a, axis, centre + at.normal * deep / 2, deep + 0.1)
                area = np.pi * a["d"] ** 2 / 4 if a["kind"] == "hole" else a["b"] * a["h"]
                if before - sum(s.volume for s in new.solids()) < 0.99 * area * deep and k in self._plates or len(new.solids()) != len(t.solids()):
                    raise BlockError(f"The hole does not lie entirely within {self._name(k)}")
                self.parts[k] = [new]
                self._marks["cuts"].append(mark | {"part": k, "instance": 1, "centre": [round(float(c), 3) for c in centre]})

    def _name(self, k):
        return next((n for n, i in self._ids.items() if i == k), k)

    def _line(self):
        import sys
        f = sys._getframe(1)
        while f and not f.f_code.co_filename.endswith(f"{self._block}.py"):
            f = f.f_back
        return f.f_lineno if f else 0


def run(folder: Path, parts, p, spec, metal_sheets) -> dict:
    """Builds the blocks that are switched on into the parts, in the order of the specification. Returns where each hole and part comes from."""
    import importlib.util
    marks, ids = {"cuts": [], "parts": {}}, {k["name"]: k["id"] for k in spec.get("components") or []}
    a = Assembly(parts, p, ids, metal_sheets, marks)
    for name in names(spec):
        d = folder / "blocks" / f"{name}.py"
        b = read(name, d.read_text(encoding="utf-8"))
        if b.parts and "" in parts:
            raise BlockError("This design is a single part. A building block can drill it, but not add parts to it")
        for x in b.parts:
            if parts.get(ids[x["name"]]):
                raise BlockError(f"{x['name']} already exists in model.py")
            parts[ids[x["name"]]] = []   # dropped while the block is off
        if not p.get(name):
            if still := [k for k in b.controls if parts.get(k)]:
                raise BlockError(f"model.py still builds {', '.join(still)} although {b.label} is switched off. It has to leave the part out if p[\"{name}\"] is 0")
            continue
        ms = importlib.util.spec_from_file_location(f"block_{name}", d)
        module = importlib.util.module_from_spec(ms)
        ms.loader.exec_module(module)
        a._block = name
        getattr(module, name)(a, **{n: p[f"{name}_{n}"] for n in b.fields})
    return marks
