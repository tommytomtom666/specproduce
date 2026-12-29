"""Parts library in the CAD process. Model code gets uploaded parts with: from parts import load, data.

load("K07") is the body, data("K07") is the technical data of the article that the specification names for component K07. So the
code stays the same when one article is swapped for another. Instead of the component the article number works too: load("A-1001").

Every part is a folder parts/<article number>/ with part.md (details in the YAML header, free text below) and optionally model.step.
"""
import copy
import re
from pathlib import Path

import yaml

FOLDER = Path("parts")   # worker.py sets this to the version folder
NUMBER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}")
ARTICLE = {}             # component -> article number from spec.json, set by worker.py
_loaded = {}


def lies_md(text):
    """(details from the YAML header, text below it)"""
    m = re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)(.*)\Z", text.replace("\r\n", "\n"), re.S)
    if not m:
        return {}, text
    head = yaml.safe_load(m[1])
    return (head if isinstance(head, dict) else {}), m[2].strip()


def details(number):
    d = FOLDER / number / "part.md"
    return lies_md(d.read_text(encoding="utf-8"))[0] if NUMBER.fullmatch(number) and d.exists() else {}


class Data(dict):
    """Technical data of an article. If a value is missing, the message says where to enter it."""
    def __init__(self, number, values):
        super().__init__(values)
        self.number = number

    def __missing__(self, name):
        raise ValueError(f"Article {self.number}: technical value {name} is missing in the parts library")


def data(number):
    """Technical data of the article, e.g. data("K07")["hole_spacing_mm"]."""
    number = ARTICLE.get(number, number)
    return Data(number, details(number).get("data") or {})


def load(number):
    """The uploaded part in its own coordinates. Always a fresh copy."""
    number = ARTICLE.get(number, number)
    if not isinstance(number, str) or not NUMBER.fullmatch(number):
        raise ValueError(f"Invalid article number {number!r}")
    if number not in _loaded:
        d = FOLDER / number / "model.step"
        if not d.exists():
            raise ValueError(f"Article {number} has no STEP file in the parts library")
        from build123d import Compound, import_step
        solid = import_step(str(d)).solids()
        if not solid:
            raise ValueError(f"The STEP file of {number} contains no solid body")
        _loaded[number] = solid[0] if len(solid) == 1 else Compound(children=list(solid))
    return copy.copy(_loaded[number])


def survey(folder):
    """For the upload: dimensions and 3D mesh of a STEP file."""
    import json

    import worker
    global FOLDER
    FOLDER = folder.parent
    t = load(folder.name)
    b, k = t.bounding_box(), t.solids()
    if not all(s.volume > 0 for s in k):
        raise ValueError("The STEP file contains an invalid body")
    bores = {}
    for f in t.faces():
        if f.geom_type.name == "CYLINDER":
            bores[round(2 * f.radius, 2)] = bores.get(round(2 * f.radius, 2), 0) + 1
    worker.write_scene(folder, {"": [t]})
    res = {"envelope": [round(x, 2) for x in (b.size.X, b.size.Y, b.size.Z)], "min": [round(x, 2) for x in (b.min.X, b.min.Y, b.min.Z)],
           "volume_mm3": round(sum(s.volume for s in k), 1), "solid": len(k), "cylinder": dict(sorted(bores.items())[:20])}
    (folder / "geometry.json").write_text(json.dumps(res), encoding="utf-8")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sandbox
    sandbox.lock_script(sys.argv[1])
    survey(Path(sys.argv[1]).resolve())
