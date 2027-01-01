"""Joins the finished models of several projects to one assembly. Runs locked in like worker.py, but without any generated code.

Usage: python -I combine.py <folder>
job.json in the folder: {"name": "...", "number": "...", "members": [{"number": 1, "title": "...", "step": "1.step", "matrix": [[4 x 4]], "mass_kg": 300}]}.
Writes model.step, drawing.*, scene.* and combined.json with the interference between the projects. Inside a project the project itself has checked that.
"""
import datetime as dt
import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if __name__ == "__main__":
    import sandbox
    sandbox.lock_script(sys.argv[1])
import worker  # noqa: E402


def location(matrix):
    from build123d import Location, Plane
    column = lambda i: tuple(row[i] for row in matrix[:3])  # noqa: E731
    return Location(Plane(origin=column(3), x_dir=column(0), z_dir=column(2)))


def parts_of(path, place):
    """{component: [shapes]} in the coordinates of the assembly, with the numbers of the project."""
    from build123d import import_step
    whole, out = import_step(str(path)), {}
    for c in list(whole.children) or [whole]:
        k = (c.label or "").split(" ")[0] if whole.children else ""
        moved = place * c
        moved.label = c.label
        out.setdefault(k, []).append(moved)
    return out


def between(members):
    """Interference of parts of different projects, preselected by their bounding boxes."""
    rows = [(n, f"{k}.{i}" if k else "", t, t.bounding_box()) for n, parts in members.items() for k, v in parts.items() for i, t in enumerate(v, 1)]
    total, pairs, touching = 0.0, [], set()
    for at, (n, a, s, ba) in enumerate(rows):
        for m, b, t, bb in rows[at + 1:]:
            if n == m or any(getattr(ba.min, c) > getattr(bb.max, c) + 0.01 or getattr(bb.min, c) > getattr(ba.max, c) + 0.01 for c in "XYZ"):
                continue
            touching.add((n, m))
            v = worker.interference(s, t)
            if v > 1e-3:
                total += v
                pairs.append({"a": [n, a], "b": [m, b], "mm3": round(v, 1)})
    return total, sorted(pairs, key=lambda p: -p["mm3"]), sorted(touching)


def drawing(folder, job, members):
    from build123d import Compound
    from drawing import VIEWS, depth_image, sheet_page
    single = [(n, s) for n, parts in members.items() for v in parts.values() for t in v for s in t.solids()]
    whole = Compound(children=[t for parts in members.values() for v in parts.values() for t in v])
    size = whole.bounding_box().size
    view, best = "in_front" if size.X >= size.Y else "left", {}
    for (n, _), (m, site) in zip(single, depth_image([s for _, s in single], VIEWS[view]["dir"], VIEWS[view]["up"])):
        if m >= 3 and m > best.get(n, (0,))[0]:
            best[n] = (m, site)
    mass = sum(x["mass_kg"] for x in job["members"])
    meta = {"material": "see bill of materials", "stock": "-", "tolerance": "ISO 2768-mK", "mass": f"{mass:.1f} kg", "version": "-", "created": f"SpecProduce {dt.date.today():%Y-%m-%d}", "checked": "-", "status": "Draft",
            "project": "Combination"}
    sheet_page(whole, job["name"][:40], job["number"], meta, str(folder / "drawing"), occluded=False, item_list=[(str(n), site) for n, (_, site) in best.items()],
               bom=[[x["number"], 1, x["title"][:33], "", "Project", f"{x['mass_kg']:.3f}"] for x in job["members"]])


def main():
    folder = Path(sys.argv[1]).resolve()
    try:
        from build123d import Compound, export_step
        job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
        members = {x["number"]: parts_of(folder / x["step"], location(x["matrix"])) for x in job["members"]}
        worker.write_scene(folder, {f"{n}-{k}": v for n, parts in members.items() for k, v in parts.items()})
        total, pairs, touching = between(members)
        boxes = [t.bounding_box() for parts in members.values() for v in parts.values() for t in v]
        res = {"ok": True, "collision_mm3": round(total, 2), "pairs": pairs, "touching": touching, "size": [round(max(getattr(b.max, c) for b in boxes) - min(getattr(b.min, c) for b in boxes), 2) for c in "XYZ"], "export_error": []}

        def step():
            groups = []
            for x in job["members"]:
                group = Compound(label=f"{x['number']} {x['title']}", children=[t for v in members[x["number"]].values() for t in v])
                groups.append(group)
            export_step(Compound(label=job["name"], children=groups), str(folder / "model.step"))
        res["export_error"] += [f for f in (worker.trials("STEP", step), worker.trials("Drawing", lambda: drawing(folder, job, members))) if f]
    except Exception as e:
        res = {"ok": False, "error": "".join(traceback.format_exception_only(e))[-2000:]}
    (folder / "combined.tmp").write_text(json.dumps(res), encoding="utf-8")
    (folder / "combined.tmp").replace(folder / "combined.json")


if __name__ == "__main__":
    main()
