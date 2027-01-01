"""Copies selected results of the bundled examples out of the app into studio/example/*/output/.

First let the app build the examples (python manage.py example), then:
    SPECPRODUCE_DATA=<data folder> python docs/examples/outputs.py [folder ...]
Afterwards run pages.py. The large files (scene, STL, all part files) stay out on purpose,
the app creates them again at any time.
"""
import base64
import gzip
import json
import os
import shutil
import sqlite3
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "studio/cad"), str(ROOT)]
import worker  # noqa: E402

DATA = Path(os.environ["SPECPRODUCE_DATA"])


def version_in_force(title):
    """Folder of the newest finished version of the example with this title."""
    found = [f.parent for f in DATA.glob("projects/*/designs/*/v*/measurement.json")
             if json.loads((f.parent / "spec.json").read_text(encoding="utf-8"))["designation"] == title]
    with sqlite3.connect(DATA / "db.sqlite3") as db:   # variants for orders and combinations are no state of the design
        aside = {tuple(x) for x in db.execute("select design_id, number from studio_version where for_order")}
    found = [f for f in found if (int(f.parent.name), int(f.name[1:])) not in aside]
    return max(found, key=lambda f: int(f.name[1:]), default=None)


def view_values(folder, spec, view):
    values = {p["name"]: p["value"] for p in spec["parameter"]} | view
    if view and (folder / "rules.json").exists():
        import rules
        values = rules.solve(json.loads((folder / "rules.json").read_text(encoding="utf-8"))["rules"], values, spec["parameter"])[0]
    return values


def mesh(folder, spec, view, target):
    """Compact 3D model for the page: 16-bit positions, vertices per face so that edges stay sharp."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "v"
        shutil.copytree(folder, work, ignore=shutil.ignore_patterns("*.stl", "scene.*", "*.step", "*.pdf") if not (folder / "parts").exists() else None)
        os.chdir(work)
        model = worker.load_model(work)
        built = model.build(view_values(folder, spec, view))
        os.chdir(ROOT)
    built = built if isinstance(built, dict) else {"": built}
    info = {c["id"]: c for c in spec.get("components", [])}
    size = max(max(s.bounding_box().size) for v in built.values() for s in (v if isinstance(v, (list, tuple)) else [v]))
    parts, body = [], []
    for key, value in built.items():
        for solid in value if isinstance(value, (list, tuple)) else [value]:
            tolerance = max(.08, min(size / 2500, solid.bounding_box().diagonal / 250))
            points, corners, offset = [], [], 0
            for face in solid.faces():
                v, t = face.tessellate(tolerance, .45)
                if t:
                    points.append(np.array([tuple(p) for p in v])); corners.append(np.array(t) + offset); offset += len(v)
            points, corners = np.vstack(points), np.vstack(corners)
            low = points.min(0); step = np.maximum((points.max(0) - low) / 65535, 1e-9)
            c = info.get(key, {})
            parts.append({"k": key, "c": c.get("colour") or "#b4bdc2",
                          "n": len(points), "t": len(corners), "o": low.round(4).tolist(), "s": step.tolist()})
            if "glass" in (c.get("material") or "").lower() or "polycarbonate" in (c.get("material") or "").lower():
                parts[-1]["a"] = .35
            for data in (np.rint((points - low) / step).astype("<u2").tobytes(), corners.astype("<u4" if len(points) > 65535 else "<u2").tobytes()):
                body.append(data + b"\0" * (-len(data) % 4))
    head = json.dumps({"triangles": sum(p["t"] for p in parts), "parts": parts}).encode()
    head += b" " * (-len(head) % 4)
    target.write_bytes(gzip.compress(struct.pack("<I", len(head)) + head + b"".join(body), 9, mtime=0))
    print(f"  3D model: {len(parts)} bodies, {sum(p['t'] for p in parts)} triangles, {target.stat().st_size // 1024} KB")


def fem_picture(source, target):
    """Result of the finite element calculation as a picture, deformation exaggerated."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    r = json.loads(source.read_text(encoding="utf-8"))

    def array(key, kind):
        return np.frombuffer(base64.b64decode(r[key]), kind)
    pos, value = array("pos", "<f4").reshape(-1, 3), array("value", "<f4")
    corners = array("index", "<u4").reshape(-1, 3)
    colours = plt.get_cmap("turbo")
    size = np.ptp(pos, axis=0)
    if r["kind"] == "strength" and r.get("travel"):
        travel = array("travel", "<f2" if len(base64.b64decode(r["travel"])) == pos.size * 2 else "<f4").reshape(-1, 3)
        most = np.linalg.norm(travel, axis=1).max()
        pos = pos + travel * (.04 * size.max() / most if most else 0)
    three = pos[corners]
    normal = np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0])
    normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-12
    light = .72 + .28 * np.abs(normal @ np.array([.35, -.55, .76]))
    low, high = float(value.min()), float(value.max())
    top = high if r["kind"] != "strength" else max(float(np.percentile(value, 99.7)), 1e-9)
    paint = colours(np.clip((value[corners].mean(1) - low) / max(top - low, 1e-12), 0, 1))
    paint[:, :3] *= light[:, None]
    fig = plt.figure(figsize=(10, 6.2), dpi=130)
    ax = fig.add_axes([-.08, -.12, 1.02, 1.22], projection="3d")
    ax.add_collection3d(Poly3DCollection(three, facecolors=paint, edgecolors=paint, linewidths=.25))
    low3, size = pos.min(0), np.ptp(pos, axis=0)
    ax.set(xlim=(low3[0], low3[0] + size[0]), ylim=(low3[1], low3[1] + size[1]), zlim=(low3[2], low3[2] + size[2]))
    ax.set_box_aspect(np.maximum(size, size.max() * .02), zoom=.88)
    ax.view_init(24, -58); ax.set_axis_off()
    bar = fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(low, top), colours), cax=fig.add_axes([.91, .16, .02, .68]))
    bar.set_label(r["unit"]); bar.outline.set_visible(False)
    fig.savefig(target, facecolor="white"); plt.close(fig)


def collect(entry):
    example = ROOT / "studio/example" / entry["folder"]
    title = json.loads((example / "spec.json").read_text(encoding="utf-8"))["designation"]
    folder = version_in_force(title)
    if not folder:
        return print(entry["folder"], "is not built in", DATA)
    print(entry["folder"], folder.relative_to(DATA))
    out = example / "output"
    out.mkdir(exist_ok=True)
    for old in out.iterdir():
        old.unlink()
    names = ["measurement.json", "bom.csv", "specification.md", "drawing.png", "drawing.pdf", "drawing_inner.png", "drawing_inner.pdf", "drawing_section.png",
             "drawing_section.pdf", "cutting_plan.png", "cutting_plan.pdf", "cutting_plan.dxf",
             "schematic.png", "schematic.pdf", "wiring.csv"]
    part = entry.get("part")
    names += [f"drawing_{part}.png", f"drawing_{part}.pdf", f"laser_{part}.dxf", f"flat_pattern_{part}.png", f"flat_pattern_{part}.pdf", f"flat_pattern_{part}_laser.dxf"] if part else []
    for name in names:
        if (folder / name).exists() and name.rsplit(".", 1)[0] not in entry.get("without", []):
            shutil.copy2(folder / name, out / name)
    for result in sorted(folder.glob("fem_*.json")):
        fem_picture(result, out / f"{result.stem}.png")
    for image in out.glob("*.png"):   # 256 colours are enough and keep the repository small
        Image.open(image).convert("RGB").quantize(256).save(image, optimize=True)
    if (folder / "model.step").stat().st_size > 2_000_000:
        with zipfile.ZipFile(out / "model.step.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.write(folder / "model.step", "model.step")
    else:
        shutil.copy2(folder / "model.step", out / "model.step")
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    if spec != json.loads((example / "spec.json").read_text(encoding="utf-8")):   # accepted changes are included
        (out / "spec_in_force.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    mesh(folder, spec, entry.get("view", {}), out / "model.mesh.gz")


if __name__ == "__main__":
    for entry in yaml.safe_load((HERE / "texts.yaml").read_text(encoding="utf-8")):
        if not sys.argv[1:] or entry["folder"] in sys.argv[1:]:
            collect(entry)
