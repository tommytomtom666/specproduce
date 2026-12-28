"""Compares a rebuilt model with the uploaded STEP file, body by body.

If the version folder contains original/original.step, worker.py also builds the model with the dimensions of the original (original/values.json) and calls
check(). This way it stays proven that the code still matches the original exactly, even after new dimensions, rules and code changes.
"""
import json
import pickle

import numpy as np

CLEARANCE = 0.1   # mm, below this a face counts as matched
EXACT = 60    # at most this many measuring points per body and direction


def original(folder):
    from build123d import import_step
    solid = import_step(str(folder / "original" / "original.step")).solids()
    if not solid:
        raise ValueError("original.step contains no solid body")
    return list(solid)


def _box(s):
    b = s.bounding_box()
    return np.array([list(b.min), list(b.max)], float)


def _points(s):
    """Corners, edge midpoints and one point on every face. Thinned out evenly if there are very many."""
    from build123d import Vertex
    centres = [(f, f.position_at(0.5, 0.5)) for f in s.faces()]
    # For angled or perforated faces the centre lies beside the face, such points say nothing
    p = [v.center() for v in s.vertices()] + [e @ 0.5 for e in s.edges()] + [q for f, q in centres if f.distance_to(Vertex(*q)) < 1e-3]
    return [p[i] for i in np.linspace(0, len(p) - 1, EXACT).astype(int)] if len(p) > EXACT else p


def _distance(a, b):
    """Largest distance from the measuring points of a to the surface of b, and where it occurs."""
    from build123d import Vertex
    skin = b.faces()
    envelopes = [(np.array([list(f.bounding_box().min), list(f.bounding_box().max)]), f) for f in skin]
    severe, site = 0.0, None
    for p in _points(a):
        q, v, best = np.array(list(p)), Vertex(*p), np.inf
        # Faces by distance of their bounding box, those further away cannot be closer
        for d, _, f in sorted((float(np.linalg.norm(np.maximum(np.maximum(h[0] - q, q - h[1]), 0))), i, f) for i, (h, f) in enumerate(envelopes)):
            if d >= best:
                break
            best = min(best, v.distance_to(f))
            if best < 1e-6:
                break
        if best > severe:
            severe, site = best, [round(float(x), 1) for x in q]
    return severe, site


def assign(old, new):
    """[(i, j)] pairs with the smallest sum of bounding box offset and volume difference."""
    from scipy.optimize import linear_sum_assignment
    ba, bn = [_box(s) for s in old], [_box(s) for s in new]
    cost = np.array([[np.abs(a - b).max() + abs(x.volume - y.volume) ** (1 / 3) for b, y in zip(bn, new)] for a, x in zip(ba, old)])
    return [(int(i), int(j)) for i, j in zip(*linear_sum_assignment(cost))]


def compare(old, parts):
    """{highest: mm, missing: [...], too_much: [...], parts: {component: {...}}}"""
    new = [(k, i, s) for k, v in parts.items() for i, t in enumerate(v, 1) for s in t.solids()]
    pairs = assign(old, [s for *_, s in new])
    je = {}
    for i, j in pairs:
        k, nr, s = new[j]
        a = old[i]
        (d1, o1), (d2, o2) = _distance(a, s), _distance(s, a)
        d, site = max((d1, o1), (d2, o2), key=lambda x: x[0])
        z = je.setdefault(k, {"mm": 0.0, "site": None, "instance": nr, "volume_percent": 0.0, "piece": 0})
        z["piece"] += 1
        z["volume_percent"] = max(z["volume_percent"], round(100 * abs(s.volume - a.volume) / a.volume, 3))
        if d > z["mm"]:
            z.update(mm=round(d, 3), site=site, instance=nr)
    missing = [i for i in range(len(old)) if i not in {p[0] for p in pairs}]
    too_much = [f"{k}.{nr}" for j, (k, nr, _) in enumerate(new) if j not in {p[1] for p in pairs}]
    position = lambda s: " to ".join(str([round(float(x), 1) for x in z]) for z in _box(s))  # noqa: E731
    return {"solid_original": len(old), "solid_model": len(new), "parts": je, "missing": [position(old[i]) for i in missing], "too_much": too_much}


def check(folder, spec, build_version):
    """Check rows for measurement.json and the result in detail. build_version(values) returns {component: [shapes]} for the dimensions of the original."""
    values, exceptions = lies(folder, "values.json"), lies(folder, "exceptions.json")
    if "*" in exceptions:
        return [], None
    # If parameters are added later, the value with which they were introduced applies
    p = {x["name"]: values.get(x["name"], x["value"]) for x in spec["parameter"]}
    try:
        parts = build_version(p)
    except Exception as e:
        return [item_row("O-0", f"Buildable with the dimensions of the original: {type(e).__name__}: {e}"[:300], "violated")], None
    v = remember(folder, parts, lambda: compare(original(folder), parts))
    v["values"] = p
    names = {k["id"]: k["name"] for k in spec.get("components") or []}
    text = f"Same number of bodies as in the original ({v['solid_original']})"
    if v["missing"]:
        text += "; missing the body at " + ", ".join(v["missing"][:6])
    if v["too_much"]:
        text += "; without counterpart " + ", ".join(v["too_much"][:6])
    item_rows = [item_row("O-0", text, "violated" if v["missing"] or v["too_much"] else "met")]
    for k, z in sorted(v["parts"].items()):
        free = exceptions.get(k)
        limit = free["mm"] if free else CLEARANCE
        good = z["mm"] <= limit and (free or z["volume_percent"] <= 0.1)
        t = f"{names.get(k, 'Design')}: shape and position as in the original"
        if not good:
            t += f", worst point {z['site']} at {k or 'Instance'}.{z['instance']}, volume deviates by {z['volume_percent']:g} %"
        elif free:
            t += f", deviation up to {limit:g} mm permitted: {free['cause']}"
        item_rows.append(item_row(f"O-{k or 1}", t, "met" if good else "violated", k) | {"metric": f"original_{(k or 'part').lower()}_mm", "op": "<=", "target": limit, "actual": z["mm"]})
    return item_rows, v


def item_row(nr, text, status, k=""):
    z = {"id": nr, "text": text, "kind": "F", "status": status, "original": True, "level": "Part" if k else "System", "method": "measurement",
         "test": "Comparison with the uploaded STEP file"}
    return z | ({"reference": k} if k else {})


def lies(folder, name):
    d = folder / "original" / name
    return json.loads(d.read_text(encoding="utf-8")) if d.exists() else {}


def remember(folder, parts, calculate):
    """The comparison depends only on the shape. If it has not changed since last time, its result remains valid."""
    import hashlib
    trace = [[(k, round(s.volume, 3), round(s.area, 3), np.round(_box(s), 3).tolist(), np.round([list(x.center()) for x in s.faces()], 3).tolist())
             for t in v for s in t.solids()] for k, v in sorted(parts.items())]
    s, d = hashlib.sha256(pickle.dumps(trace)).hexdigest(), folder / "original" / "comparison.json"
    old = lies(folder, "comparison.json")
    if old.get("state") != s:
        old = calculate() | {"state": s}
        d.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    return old
