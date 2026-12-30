"""Remembers check results for bodies so that unchanged parts are not checked again.

Between two points of the parameter test and between two runs usually only part of the design changes. Validity and interference
of the other parts are then already known. The key is the complete binary content of the bodies including tolerances, for pairs
also their position relative to each other. If anything about it changes, it is recalculated. The export always checks the delivered model afresh.
"""
import contextlib
import ctypes
import gc
import hashlib
import json
import sys

GRENZE = 200_000   # entries in the file
known, new = {}, {}   # key: result. new only contains what was added since it was last collected
_solid = {}


def loading(file):
    if file and file.exists():
        try:
            known.update(json.loads(file.read_text(encoding="utf-8")))
        except ValueError:   # aborted while writing
            pass


def store(file):
    if len(known) > GRENZE:
        known.clear()
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(known), encoding="utf-8")
    tmp.replace(file)


def fetch() -> dict:
    d = dict(new)
    new.clear()
    return d


def remember(key: str, calculate):
    if key not in known:
        known[key] = new[key] = calculate()
    return known[key]


def begin():
    """Before every new model: the identifiers apply per body in memory, which is freed afterwards."""
    _solid.clear()


def release():
    """After a model: hand its memory back to the system. Otherwise every process of the parameter test keeps the peak of its largest case."""
    _solid.clear()
    gc.collect()
    if sys.platform == "linux":
        with contextlib.suppress(OSError, AttributeError):   # musl has no malloc_trim
            ctypes.CDLL("libc.so.6").malloc_trim(0)


def identifier(t) -> str:
    """Identifier of the shape without its position. Instances of the same part share it."""
    from nanocct.BinTools import BinTools, BinTools_FormatVersion
    from nanocct.TopLoc import TopLoc_Location
    form = t.wrapped.Located(TopLoc_Location())
    if form not in _solid:
        raw = BinTools.Write_s(form, False, False, BinTools_FormatVersion.BinTools_FormatVersion_CURRENT)
        _solid[form] = hashlib.blake2b(raw, digest_size=16).hexdigest()
    return _solid[form]


def pair(a, b) -> str:
    """Identifier of two shapes in their relative position. If both move together it stays the same."""
    m = a.wrapped.Location().Transformation().Inverted().Multiplied(b.wrapped.Location().Transformation())
    position = repr([round(m.Value(i, j), 7) + 0.0 for i in (1, 2, 3) for j in (1, 2, 3, 4)])
    return "k" + hashlib.blake2b((identifier(a) + identifier(b) + position).encode(), digest_size=16).hexdigest()


def one_core():
    """In the parameter test one process runs per core. Extra threads in every cut operation only cost time there."""
    from nanocct import BRepAlgoAPI as api
    for k in (api.BRepAlgoAPI_Cut, api.BRepAlgoAPI_Fuse, api.BRepAlgoAPI_Common):
        k.SetRunParallel = lambda self, an: None


def sections_remembering(code: str):
    """Only in the parameter test: cutting, fusing and intersecting with the same inputs is calculated once per process.

    Every hit is returned as its own copy of the stored data so that two cases share nothing. If the model uses Select to ask for the
    origin of edges, it is always calculated, because the origin belongs to the bodies of the first calculation."""
    from build123d.persistence import deserialize_shape
    from build123d.topology import Shape, SkipClean
    global _original
    _original = _original or Shape._bool_op
    if "Select" in code:
        Shape._bool_op = _original
        return
    from nanocct.BinTools import BinTools, BinTools_FormatVersion
    content = lambda x: (type(x), b"" if x.is_empty else hashlib.blake2b(  # noqa: E731
        BinTools.Write_s(x.wrapped, False, False, BinTools_FormatVersion.BinTools_FormatVersion_CURRENT), digest_size=16).digest())

    def _bool_op(self, args, tools, operation):
        args, tools = list(args), list(tools)
        k = (type(operation).__name__, SkipClean.clean, type(self), *map(content, args), "|", *map(content, tools))
        if k in _sections:
            pattern, data = _sections[k]
            res = pattern._placed(deserialize_shape(data))
        else:
            res = _original(self, args, tools, operation)
            if res.is_empty or res.children:
                return res
            data = BinTools.Write_s(res.wrapped, False, False, BinTools_FormatVersion.BinTools_FormatVersion_CURRENT)
            if len(_sections) >= SECTIONS_MAX or sum(_held) + len(data) > SECTIONS_BYTES:
                _sections.clear()
                _held.clear()
            _sections[k] = (res, data)
            _held.append(len(data))
            res = res._placed(deserialize_shape(data))   # the first time too, so that all cases continue with the same data
        args[0].copy_attributes_to(res, ["wrapped", "_NodeMixin__children"])
        return res

    Shape._bool_op = _bool_op


SECTIONS_MAX, SECTIONS_BYTES = 4000, 50_000_000   # per process, limits memory use. The bodies themselves need several times the stored bytes
_sections, _held, _original = {}, [], None
