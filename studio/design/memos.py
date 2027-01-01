"""Notes on the 3D model: the user clicks on a part and writes what should change. For every note the agent gets part, location and picture
and changes only what is affected. Afterwards the app shows which parts have really changed."""
import json
import math

import numpy as np

from .. import storage
from . import extract
from ..cad import image

AT_MOST = 12
SCENE = ("scene.json", "scene.bin")
EDGE = 0.05   # mm, smaller differences are numerical


def lies(raw: str, spec: dict) -> list[dict]:
    """Checks the notes from the browser. ValueError with a message for the user."""
    try:
        listing = json.loads(raw)
    except ValueError:
        raise ValueError("The notes are not readable.") from None
    if not isinstance(listing, list) or not 1 <= len(listing) <= AT_MOST:
        raise ValueError(f"Please send one to {AT_MOST} notes at a time.")
    known, out = {k["id"] for k in spec.get("components") or []} or {""}, []
    for nr, n in enumerate(listing, 1):
        n = n if isinstance(n, dict) else {}
        text, part, instance = str(n.get("text", "")).strip(), n.get("part"), n.get("instance")
        if part not in known or not isinstance(instance, int):
            raise ValueError(f"Note {nr}: this part does not exist.")
        if not 3 <= len(text) <= 600:
            raise ValueError(f"Note {nr}: please write 3 to 600 characters.")
        for input_field in ("point", "normal"):
            w = n.get(input_field)
            if not isinstance(w, list) or len(w) != 3 or not all(isinstance(x, (int, float)) and math.isfinite(x) and abs(x) < 1e6 for x in w):
                raise ValueError(f"Note {nr}: the location is invalid.")
        out.append({"nr": nr, "part": part, "instance": instance, "point": [round(x, 1) for x in n["point"]], "normal": [round(x, 3) for x in n["normal"]], "text": text})
    return out


def keep(v, listing):
    (v.folder / "memos.json").write_text(json.dumps({"memos": listing}, ensure_ascii=False, indent=1), encoding="utf-8")


def _names(spec):
    return {k["id"]: k["name"] for k in spec.get("components") or []}


def as_text(listing, spec) -> str:
    names = _names(spec)
    return "\n".join(f"{n['nr']}. {(n['part'] + ' ' + names.get(n['part'], '')).strip() or 'Design'}: {n['text']}" for n in listing)


def _area(n):
    axis = int(np.argmax(np.abs(n)))
    if abs(n[axis]) < 0.95:
        return "inclined or curved face"
    return ("right left rear front top bottom".split()[2 * axis + (n[axis] < 0)]) + " side"


def _image(folder, spec, n):
    """On the left the whole model, on the right the clicked piece alone, both marked at the location."""
    parts = image.load(folder, spec)
    only = [t for t in parts if t["id"] == f"{n['part']}.{n['instance']}"]
    if not only:
        return None
    marker = [(n["point"], str(n["nr"]))]
    oblique = ("front oblique", "rear oblique", "from below")
    side = max(oblique, key=lambda b: float(np.dot(image.CAMERA_VIEWS[b], n["normal"])))
    near = max((b for b in image.CAMERA_VIEWS if b not in oblique), key=lambda b: float(np.dot(image.CAMERA_VIEWS[b], n["normal"])))
    return image.several([(parts, side, {"markers": marker, "title": f"Note {n['nr']}, whole model, {side}"}),
                         (only, near, {"markers": marker, "title": f"Note {n['nr']}, only {n['part'] + '.' + str(n['instance']) if n['part'] else 'the design'}, {near}"})])


def order(v, intro) -> list[dict]:
    """Task for the code agent: notes with location and picture, plus the extract for the affected parts."""
    spec, listing = v.data("spec.json"), v.data("memos.json")["memos"]
    names, content, item_rows = _names(spec), [], []
    for n in listing:
        group = next((f", subassembly {b['id']} {b['name']}" for b in spec.get("subassemblies") or [] if n["part"] in b["components"]), "")
        item_rows.append(f"Note {n['nr']}\n- Part: {n['part']}.{n['instance']} {names.get(n['part'], 'Design')}{group}\n"
                      f"- Location: x = {n['point'][0]:g}, y = {n['point'][1]:g}, z = {n['point'][2]:g} mm, {_area(n['normal'])}\n- User request: {n['text']}")
        if v.predecessor and v.predecessor.has("scene.json") and (im := _image(storage.fetch(v.predecessor.folder, *SCENE), spec, n)):
            (v.folder / f"memo_{n['nr']}.png").write_bytes(image.png(im))
            content += image.content(im, f"Picture for note {n['nr']}, the mark shows the location")
    ks = sorted({n["part"] for n in listing} - {""})
    text = intro + "\n\n" + "\n\n".join(item_rows) + extract.for_whole(v, {}, None, ks)
    return [{"type": "text", "text": text}, *content]


def _features(folder):
    """{component: numbers per instance} from the mesh. If shape or position changes, they change."""
    out = {}
    for t in image.load(folder):
        d = t["d"]
        a = np.linalg.norm(np.cross(d[:, 1] - d[:, 0], d[:, 2] - d[:, 0]), axis=1) / 2
        s, total = d.mean(axis=1), max(a.sum(), 1e-9)
        p = d.reshape(-1, 3)
        out.setdefault(t["k"], []).append(np.concatenate([[math.sqrt(total)], p.min(0), p.max(0), a @ s / total, np.sqrt(a @ s**2 / total)]))
    return out


def compare(old, new) -> dict:
    """Which components have changed between two built models."""
    a, b = _features(old), _features(new)
    different = [k for k in b if k in a and (len(a[k]) != len(b[k]) or not np.allclose(a[k], b[k], rtol=0, atol=EDGE))]
    return {"changed": sorted(different), "new": sorted(set(b) - set(a)), "removed": sorted(set(a) - set(b)), "equal": len(set(a) & set(b)) - len(different)}


def evaluate(v):
    """Records what has changed and adds a section to the analysis."""
    data, spec = v.data("memos.json"), v.data("spec.json")
    reply = ((v.data("progress.json") or {}).get("memos") or {}).get("memos", "")
    if v.predecessor and v.predecessor.has("scene.json"):
        data["comparison"] = compare(storage.fetch(v.predecessor.folder, *SCENE), storage.fetch(v.folder, *SCENE))
    data["reply"] = reply
    (v.folder / "memos.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    title = f"## Change in version {v.number}"
    if title not in v.text("analysis.md"):
        with open(v.folder / "analysis.md", "a", encoding="utf-8") as f:
            f.write(f"\n\n{title}\n\nNotes on the model:\n\n{as_text(data['memos'], spec)}\n\n{reply}\n")
