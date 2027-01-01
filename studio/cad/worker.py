"""Runs as a separate process: builds the model, measures it, exports STEP/STL/DXF.

Usage: python -I worker.py <version folder> [--export | --preview | --only=fem_arm,mbs_door | --probe=<script> | --stretch] [--dest=<file>]
--preview builds only geometry, metrics and 3D mesh, without FEM, MuJoCo, parameter test and drawings.
--only      like --preview, but also calculates the named FEM and MuJoCo cases.
--probe    runs a small script and writes what it prints.
--stretch  builds small and large values of every parameter and notes how each part grows and moves, see stretch().
Result: measurement.json in the version folder, otherwise the file given by --dest.
"""
import contextlib
import copy
import csv
import datetime as dt
import importlib.util
import json
import multiprocessing
import os
import random
import shutil
import struct
import sys
import traceback
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if __name__ == "__main__":   # child processes inherit the lock
    import sandbox
    sandbox.lock_script(sys.argv[1])
import blocks  # noqa: E402
import manual_work  # noqa: E402
import memento  # noqa: E402
import rules  # noqa: E402


def as_parts(x):
    """Normalises the return value of build() to {component: [shapes]}. Single parts are listed under ""."""
    if hasattr(x, "part") and not hasattr(x, "wrapped"):
        x = x.part
    if not isinstance(x, dict):
        x = {"": x}
    parts = {k: list(v) if isinstance(v, (list, tuple)) else [v] for k, v in x.items()}
    if not parts or parts.get("") == [] or any(t is None or not t.solids() for v in parts.values() for t in v):
        raise ValueError("build(p) returns no solid body")
    return parts


def build_version(model, p, spec):
    """Run build(p) and the building blocks that are switched on. Components with optional may be dropped at these dimensions, they then disappear from parts and spec."""
    parts, model.block_sheets, model.block_marks = as_parts(model.build(dict(p))), None, None
    if blocks.names(spec):   # they drill sheet metal in the flat pattern as well, so it has to exist by now
        model.block_sheets = metal_sheets_start(model, p, {k: v for k, v in parts.items() if v})
        model.block_marks = blocks.run(Path(model.__file__).parent, parts, p, spec, model.block_sheets)
    empty = {k for k, v in parts.items() if not v}
    if wrong := empty - {k["id"] for k in spec.get("components") or [] if k.get("optional")}:
        raise ValueError(f"build(p) returns no bodies for {', '.join(sorted(wrong))}. Only components with optional: true may be dropped")
    if empty:
        spec["components"] = [k for k in spec["components"] if k["id"] not in empty]
    return {k: v for k, v in parts.items() if v}


def metal_sheets_start(model, p, parts):
    if getattr(model, "block_sheets", None) is not None:
        return {k: kt for k, kt in model.block_sheets.items() if k in parts}
    return {k: kt for k, kt in model.sheet_parts(dict(p)).items() if k in parts} if hasattr(model, "sheet_parts") else {}


def all_items(parts):
    return [t for v in parts.values() for t in v]


def overall(parts):
    from build123d import Compound
    shapes = all_items(parts)
    return shapes[0] if len(shapes) == 1 else Compound(children=[copy.copy(f) for f in shapes])


def volume(t):
    return sum(s.volume for s in t.solids())


def interference(a, b):
    s = a & b
    return sum(volume(f) for f in (s if isinstance(s, (list, tuple)) else [s] if s is not None else []))


def collision(parts):
    """Interference volume of all pairs. Preselected via the bounding boxes."""
    shapes = [(k, i, t, t.bounding_box()) for k, v in parts.items() for i, t in enumerate(v, 1)]
    total, pairs = 0.0, []
    for n, (ka, ia, a, ba) in enumerate(shapes):
        for kb, ib, b, bb in shapes[n + 1:]:
            if any(getattr(ba.min, c) >= getattr(bb.max, c) - 1e-4 or getattr(bb.min, c) >= getattr(ba.max, c) - 1e-4 for c in "XYZ"):
                continue
            v = memento.remember(memento.pair(a, b), lambda: interference(a, b))  # noqa: B023
            if v > 1e-3:
                total += v
                pairs.append(f"{ka}.{ia} with {kb}.{ib}: {v:.1f} mm³")
    return total, pairs


def base_values(parts, spec):
    boxes = [t.bounding_box() for t in all_items(parts)]
    span = lambda c: round(max(getattr(b.max, c) for b in boxes) - min(getattr(b.min, c) for b in boxes), 4)  # noqa: E731
    rho = {k["id"]: k["density_kg_m3"] for k in spec.get("components") or []} or {"": spec["density_kg_m3"]}
    if set(rho) != set(parts):
        raise ValueError(f"build(p) returns {sorted(parts)}, the specification requires {sorted(rho)}")
    total, pairs = collision(parts)
    return {"mass_kg": round(sum(volume(t) * 1e-9 * rho[k] for k, v in parts.items() for t in v), 5),
            "volume_mm3": round(sum(volume(t) for t in all_items(parts)), 2),
            "length_x_mm": span("X"), "width_y_mm": span("Y"), "height_z_mm": span("Z"),
            "solid_count": sum(len(t.solids()) for t in all_items(parts)), "collision_mm3": round(total, 2)}, pairs


def masses_from_library(spec, parts):
    """If the parts library gives a mass per piece, it is used instead of density times volume of the often simplified model."""
    import parts as library
    for k in spec.get("components") or []:
        a = library.details(k["article"]) if k.get("article") else {}
        if a.get("mass_kg") and parts.get(k["id"]):
            k["density_kg_m3"] = float(a["mass_kg"]) / (volume(parts[k["id"]][0]) * 1e-9)


def invalid(parts) -> list[str]:
    """The instances with faulty geometry, e.g. K12.1."""
    def check(t):
        v = t.is_valid
        return bool(v() if callable(v) else v) and all(s.volume > 0 for s in t.solids())
    return [f"{k}.{i}" if k else "the part" for k, v in parts.items() for i, t in enumerate(v, 1) if not memento.remember("g" + memento.identifier(t), lambda: check(t))]  # noqa: B023


def compared(pr, actual) -> bool:
    target = pr["limit"]
    eps = 1e-6 * max(1, abs(target))
    return {"<=": actual <= target + eps, ">=": actual >= target - eps, "==": abs(actual - target) <= pr.get("tolerance", 0.01) + eps}[pr["op"]]


def check_scenarios(scenarios, configurations):
    """Row fields for a requirement that applies to certain configurations. configurations is None as long as they have not been built."""
    if configurations is None:
        return {"status": "pending"}
    out, bad = [], []
    for s in scenarios:
        b = configurations[configuration_key(s["when"])]
        values = b.get("values") or {}
        item_rows = [{"metric": c["metric"], "op": c["op"], "target": c["limit"], "actual": (a := values.get(c["metric"])), "ok": isinstance(a, (int, float)) and compared(c, a)} for c in s["then"]]
        error = b.get("error") or ("Collision " + "; ".join(b["pairs"][:3]) if b["collision"] > 1 else "invalid geometry at " + ", ".join(b["invalid"][:5]) if b["invalid"] else "")
        out.append({"name": s["name"], "when": s["when"], "checks": item_rows, "error": error, "ok": not error and all(z["ok"] for z in item_rows)})
        if not out[-1]["ok"]:
            bad.append(f"{s['name']}: " + (error or "; ".join(f"{z['metric']} = {z['actual']} instead of {z['op']} {z['target']:g}" for z in item_rows if not z["ok"])))
    return {"status": "violated" if bad else "met", "scenarios": out, "verdict": "; ".join(bad) or f"{len(out)} configuration{'s' * (len(out) > 1)} built and measured: {', '.join(s['name'] for s in out)}"}


def check_requirements(spec, values, preview=False, configurations=None):
    res, now = [], {p["name"]: p["value"] for p in spec["parameter"]}
    for a in spec["requirements"]:
        pr = a.get("check_spec")
        z = {"id": a["id"], "text": a["text"], "kind": a["kind"]}
        if test := a.get("test"):   # Level and test type from the V-model, older specifications know neither
            z |= {"level": a.get("level", "System"), "reference": a.get("reference"), "method": test["method"], "test": test["description"]}
        if a.get("scenarios"):
            res.append(z | check_scenarios(a["scenarios"], configurations))
            continue
        if not pr:
            res.append(z | {"status": {"image": "visual check", "trial": "trial"}.get(z.get("method"), "manual")})
            continue
        if any(now.get(n) not in (w if isinstance(w, list) else [w]) for n, w in (a.get("only_if") or {}).items()):   # the option it belongs to is not chosen
            res.append(z | {"status": "not applicable"})
            continue
        actual, target = values.get(pr["metric"]), pr["limit"]
        z |= {"metric": pr["metric"], "op": pr["op"], "target": target, "actual": actual}
        if actual is None and preview and pr["metric"].startswith(("fem_", "mbs_", "sheet_metal_rule_violations")):
            res.append(z | {"status": "pending"})
            continue
        if not isinstance(actual, (int, float)):
            res.append(z | {"status": "missing"})
            continue
        res.append(z | {"status": "met" if compared(pr, actual) else "violated"})
    return res


def parameter_cases(parameter):
    """Every parameter individually at both limits, plus six reproducible random points."""
    basis = {p["name"]: value(p, p["value"]) for p in parameter}
    for p in parameter:
        for g in ("min", "max"):
            if p[g] != p["value"]:
                yield f"{p['name']} = {p[g]:g}", basis | {p["name"]: value(p, p[g])}
    r = random.Random(1)
    for i in range(6):
        yield f"random point {i + 1}", {p["name"]: value(p, round(r.uniform(p["min"], p["max"]), 2)) for p in parameter}


def value(p, x):
    return int(round(x)) if p.get("integer") else float(x)


def load_model(folder: Path):
    import parts as library
    library.FOLDER = folder / "parts"
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8")) if (folder / "spec.json").exists() else {}
    library.ARTICLE = {k["id"]: k["article"] for k in spec.get("components") or [] if k.get("article")}
    # tools/ next to model.py is the tool folder of the project: from tools.flat_roof import roof_sheet
    for name in [n for n in sys.modules if n == "tools" or n.startswith("tools.")]:
        del sys.modules[name]
    sys.dont_write_bytecode = True
    tools = sys.modules["tools"] = types.ModuleType("tools")
    tools.__path__ = [str(folder / "tools")]
    ms = importlib.util.spec_from_file_location("model", folder / "model.py")
    model = importlib.util.module_from_spec(ms)
    sys.modules["model"] = model
    ms.loader.exec_module(model)
    return model


def _is_tool(path) -> bool:
    return Path(path).parent.name in ("tools", "blocks")


def error_spot(e) -> str:
    """Where in model.py an error occurred, from the call in build down to the line: this saves the agent from searching."""
    trace = [f for f in traceback.extract_tb(e.__traceback__) if f.filename.endswith("model.py") or _is_tool(f.filename)]
    if not trace:
        return ""
    names = [f.name for f in trace if f.name.isidentifier()]
    return f" in {' > '.join(dict.fromkeys(names))}, line {trace[-1].lineno}: {(trace[-1].line or '')[:110]}"


def one_case(folder, q, single):
    """One point of the parameter test in its own process. Returns ({finding: value}, newly remembered)."""
    b = {}
    try:
        model = load_model(folder)   # fresh, so that no case depends on the previous one
        spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
        t = build_version(model, q, copy.deepcopy(spec))
        memento.begin()
        metal_sheets = metal_sheets_start(model, q, t)
        item_rows, _ = manual_work.apply_an(folder, t, metal_sheets, only_sections=True)
        b["hand"] = [z["text"] for z in item_rows if z["status"] != "met"]
        b["invalid"] = invalid(t)
        b["solid"] = len(t[""][0].solids()) if single else None
        b["collision"], b["pairs"] = collision(t)
        if spec.get("main_dimensions"):
            b["dimensions"] = [f"{z['metric']} = {z['actual']} instead of {z['target']:g}" for z in rules.check_dimensions(spec, q, model.metrics(dict(q), t[""][0] if single else t)) if z["status"] != "met"]
        b["sheet_metal"] = sheet_check(metal_sheets, t)[1] if metal_sheets else []
    except Exception as e:
        b["error"] = f"{type(e).__name__}: {str(e)[:200]}{error_spot(e)}"
    return b, memento.fetch()


def configuration_key(when) -> str:
    return json.dumps({k: float(w) for k, w in when.items()}, sort_keys=True)


def one_configuration(folder, when, image=None):
    """Builds and measures the model with other parameters, for the scenarios of a requirement. Runs in its own process."""
    b = {"collision": 0, "pairs": [], "invalid": []}
    try:
        spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
        model = load_model(folder)
        q = {x["name"]: value(x, when.get(x["name"], x["value"])) for x in spec["parameter"]}
        t = build_version(model, q, spec)
        memento.begin()
        metal_sheets = metal_sheets_start(model, q, t)
        manual_work.apply_an(folder, t, metal_sheets, only_sections=True)
        if image:   # for the reviewers, who otherwise only see the model with all options as set
            image.mkdir(parents=True, exist_ok=True)
            write_scene(image, t)
        masses_from_library(spec, t)
        values, b["pairs"] = base_values(t, spec)
        b["collision"], b["invalid"] = values["collision_mm3"], invalid(t)
        b["values"] = {k: round(w, 4) if isinstance(w, float) else w for k, w in model.metrics(dict(q), t[""][0] if "" in t else t).items()} | values
        if metal_sheets:
            b["values"]["sheet_metal_rule_violations"] = len(sheet_check(metal_sheets, t)[1])
    except Exception as e:
        b["error"] = f"{type(e).__name__}: {str(e)[:200]}{error_spot(e)}"
    return b, memento.fetch()


def _process_begins(cache, code):
    memento.loading(cache)
    memento.one_core()
    if code:
        memento.sections_remembering(code)


def processes(cache=None, code=""):
    # New processes instead of fork: gmsh, PARDISO and MuJoCo already have threads, a copy of them would hang
    return ProcessPoolExecutor(int(os.environ.get("SPECPRODUCE_PROCESSES") or max(1, min(8, os.cpu_count() or 2))), mp_context=multiprocessing.get_context("spawn"), initializer=_process_begins, initargs=(cache, code))


def _tidy(calculate, *args):
    """Runs one job in a process of the pool and releases the memory of its model afterwards."""
    try:
        return calculate(*args)
    finally:
        memento.release()


def launch_stress_test(pool, folder, spec, single):
    """Runs alongside everything else, hence start and evaluation are separate. What the rulebook does not offer nobody can order, so it is not built either.
    Values that a rule adjusts are built as adjusted, just like entries in the configurator."""
    book, cases = rules.lies(folder), []
    for n, q in parameter_cases(spec["parameter"]):
        try:
            q, _ = rules.solve(book, q, spec["parameter"])
        except rules.Contradiction:
            continue
        if not any(q == known for _, known in cases):
            cases.append((n, q))
    return [(n, pool.submit(_tidy, one_case, folder, q, single)) for n, q in cases]


def verdict(b, values, names) -> str:
    """What is wrong at one point of the parameter test, with the affected parts. Empty if everything fits."""
    part = lambda x: f"{x} {names.get(x.split('.')[0], '')}".strip()  # noqa: E731
    if "error" in b:
        return b["error"]
    if b["hand"]:
        return "; ".join(b["hand"])
    if b["invalid"]:
        return "invalid geometry at " + ", ".join(map(part, b["invalid"][:5]))
    if b["solid"] is not None and b["solid"] != values["solid_count"]:
        return f"{b['solid']} bodies instead of {values['solid_count']}"
    if b["collision"] > max(1, values["collision_mm3"]):
        worst = sorted(b["pairs"], key=lambda x: -float(x.rsplit(": ", 1)[1].split()[0]))[:3]
        return "Collision " + "; ".join(f"{part(x.split(' with ')[0])} with {part(x.split(' with ')[1].split(':')[0])}:{x.rsplit(':', 1)[1]}" for x in worst)
    if b.get("dimensions"):
        return "main dimension " + "; ".join(b["dimensions"][:3])
    return "bending rule " + "; ".join(b["sheet_metal"][:3]) if b["sheet_metal"] else ""


def stress_test(jobs, values, spec):
    st = {"cases": len(jobs), "passed": 0, "error": []}
    names = {k["id"]: k["name"] for k in spec.get("components") or []}
    for name, j in jobs:
        b, new_doc = j.result()
        memento.known.update(new_doc)
        if error := verdict(b, values, names):
            st["error"].append(f"{name}: {error}"[:400])
        else:
            st["passed"] += 1
    return st


def sheet_check(metal_sheets, parts):
    """Bending rules and a check that the flat pattern belongs to the 3D part."""
    datatable, bad = {}, []
    for k, kt in metal_sheets.items():
        target, actual = kt.part().volume, volume(parts[k][0])
        item_rows = [("3D part and flat pattern from the same dimensions (volume mm³)", round(actual), round(target), abs(actual - target) <= 2e-3 * target)]
        datatable[k] = [{"rule": n, "actual": i, "target": s, "ok": bool(ok)} for n, i, s, ok in item_rows + kt.rules()]
        bad += [f"{k} {z['rule']}: {z['actual']} instead of {z['target']}" for z in datatable[k] if not z["ok"]]
    return datatable, bad


def main_run(folder: Path, export: bool, preview: bool = False, only: frozenset = frozenset()) -> dict:
    cache = None if export else folder / "check_cache.json"   # the export checks the delivered model afresh
    memento.loading(cache)
    with contextlib.ExitStack() as pending:
        res = _main_run(folder, export, preview, only, cache, pending)
    if cache:
        memento.store(cache)
    return res


def _main_run(folder, export, preview, only, cache, pending):
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    model = load_model(folder)
    p = {x["name"]: value(x, x["value"]) for x in spec["parameter"]}
    rulebook = rules.lies(folder)
    full = copy.deepcopy(spec)   # build_version() removes dropped components from spec
    parts = build_version(model, p, spec)
    single = "" in parts
    if not preview:   # as soon as the model builds once, the cases run alongside everything else
        code = "".join(d.read_text(encoding="utf-8") for d in (folder / "model.py", *sorted((folder / "tools").glob("*.py")), *sorted((folder / "blocks").glob("*.py"))))
        pool = pending.enter_context(processes(cache, code))
        pending.callback(pool.shutdown, wait=False, cancel_futures=True)
        jobs = launch_stress_test(pool, folder, spec, single)
        wanted = {configuration_key(s["when"]): s["when"] for a in spec["requirements"] for s in a.get("scenarios") or []}
        images = folder / "configurations"
        shutil.rmtree(images, ignore_errors=True)
        if wanted and not export:
            images.mkdir()
            (images / "index.json").write_text(json.dumps([{"when": w, "folder": str(i)} for i, w in enumerate(wanted.values())]), encoding="utf-8")
        configurations = {k: pool.submit(_tidy, one_configuration, folder, w, None if export else images / str(i)) for i, (k, w) in enumerate(wanted.items())}
    metal_sheets = metal_sheets_start(model, p, parts)
    if model.block_marks:
        (folder / "blocks.json").write_text(json.dumps(model.block_marks), encoding="utf-8")
    hand, replaced = manual_work.apply_an(folder, parts, metal_sheets)
    blanks = {k: metal_sheets.pop(k) for k in replaced if k in metal_sheets}   # their flat pattern no longer applies to the replaced part
    masses_from_library(spec, parts)
    if preview:
        write_scene(folder, parts)   # first, so that the picture is ready while the check is still calculating
    values, pairs = base_values(parts, spec)
    values |= {k: (round(v, 4) if isinstance(v, float) else v)
              for k, v in model.metrics(dict(p), parts[""][0] if single else parts).items() if k not in values}
    bad = invalid(parts)
    res = {"ok": True, "valid": not bad, "metrics": values, "collisions": pairs, "export_error": [], "invalid_parts": bad}
    hand += [{"id": f"H-{k}", "kind": "F", "status": "manual", "hand": True, "text": f"Please provide the flat pattern of {k} from Inventor, the app does not know the modified sheet"}
             for k in blanks]
    if (folder / "original" / "original.step").exists():   # Rebuild: does the code with the dimensions of the original still match the original?
        import comparison
        item_rows, res["original"] = comparison.check(folder, full, lambda q: build_version(model, {x["name"]: value(x, q[x["name"]]) for x in full["parameter"]}, copy.deepcopy(full)))
        hand += item_rows
    if metal_sheets:
        res["sheet_metal"], res["sheet_metal_violations"] = sheet_check(metal_sheets, parts)
        values["sheet_metal_rule_violations"] = len(res["sheet_metal_violations"])
    to_outer = parts[""][0] if single else parts
    size = lambda t: (lambda b: [b.max.X - b.min.X, b.max.Y - b.min.Y, b.max.Z - b.min.Z])(t.bounding_box())  # noqa: E731
    dimensions = rules.check_dimensions(full, p, values) + rules.check_components(full, p, {k: [size(t) for t in v] for k, v in parts.items()})
    densities = {k["id"]: k["density_kg_m3"] for k in spec.get("components") or []} or {"": spec["density_kg_m3"]}

    def verifications(selection=None):
        """FEM and MuJoCo, with selection only the named cases. Unchanged FEM cases come from the cache, except for the export."""
        known = set()
        for kind, name in (("fem", "fem"), ("mbs", "motion")):
            if not hasattr(model, name):
                continue
            cases = getattr(model, name)(dict(p), to_outer)
            known |= {f"{kind}_{f['name']}" for f in cases}
            cases = [f for f in cases if selection is None or f"{kind}_{f['name']}" in selection]
            if not cases:
                continue
            if kind == "fem":
                import fem
                w, res["fem"] = fem.calculate(cases, folder, cache=None if export else folder / "fem_cache", cleaning=selection is None)
            else:
                import motion
                w, res["mbs"] = motion.calculate(cases, parts, densities, folder, cleaning=selection is None)
            values.update(w)
        if selection and selection - known:
            raise ValueError(f"Unknown cases {sorted(selection - known)}, the model knows {sorted(known)}")

    if preview:
        if only:
            verifications(only)
        return res | {"checks": check_requirements(spec, values, True) + dimensions + rules.check(rulebook, p, values, True) + hand, "bom": [] if single else bom(spec, parts)}
    import production_data
    profile = model.cross_sections(dict(p)) if hasattr(model, "cross_sections") else {}
    data = production_data.derive(spec, parts, metal_sheets, profile) | {k: production_data.sheet_metal(kt) | {"external_edited": True} for k, kt in blanks.items()}
    (folder / "identifiers.json").write_text(json.dumps({k: manual_work.identifier(v[0]) for k, v in parts.items()}), encoding="utf-8")
    (folder / "production.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    write_scene(folder, parts)
    verifications()
    res["stress_test"] = stress_test(jobs, values, spec)
    built = {}
    for k, j in configurations.items():
        built[k], new_doc = j.result()
        memento.known.update(new_doc)
    res |= {"checks": check_requirements(spec, values, configurations=built) + dimensions + rules.check(rulebook, p, values) + hand, "bom": [] if single else bom(spec, parts)}
    if export:
        export_(folder, model, spec, parts, metal_sheets, values, res)
    return res


def write_scene(folder, parts):
    """Mesh per instance for the 3D view: scene.json (index) and scene.bin (points float32, triangles uint32)."""
    directory, data = [], bytearray()
    for k, v in parts.items():
        for i, t in enumerate(v, 1):
            points, triangles = t.tessellate(0.15, 0.35)
            directory.append({"k": k, "id": f"{k}.{i}", "ab": len(data), "points": len(points), "triangles": len(triangles)})
            data += struct.pack(f"<{3 * len(points)}f", *(c for q in points for c in (q.X, q.Y, q.Z)))
            data += struct.pack(f"<{3 * len(triangles)}I", *(c for d in triangles for c in d))
    (folder / "scene.bin").write_bytes(data)
    # scene.json last and in one go: whoever sees it may read scene.bin
    (folder / "scene.tmp").write_text(json.dumps(directory), encoding="utf-8")
    (folder / "scene.tmp").replace(folder / "scene.json")


def bom(spec, parts):
    item_rows = []
    for pos, k in enumerate(spec["components"], 1):
        v = parts[k["id"]]
        item_rows.append({"pos": pos, "id": k["id"], "qty": len(v), "name": k["name"], "material": k["material"], "kind": k["kind"], "article": k.get("article"),
                       "mass_kg": round(sum(volume(t) for t in v) * 1e-9 * k["density_kg_m3"], 4)})
    return item_rows


def export_(folder, model, spec, parts, metal_sheets, values, res):
    """STEP, meshes and bill of materials here, the drawing sheets are spread over several processes."""
    files, sheets = orders(folder, model, spec, parts, metal_sheets, values, res["bom"])
    res["export_error"] += [f for name, fn in files.items() if (f := trials(name, fn))]
    if len(sheets) < 4:
        return res["export_error"].extend(f for name, fn in sheets.items() if (f := trials(name, fn)))
    with processes() as pool:
        jobs = [pool.submit(one_sheet, folder, name, values, res["bom"]) for name in sheets]
        res["export_error"] += [f for j in jobs if (f := j.result())]


def trials(name, fn):
    try:
        fn()
    except Exception as e:
        return f"{name}: {type(e).__name__}: {e}"[:500]


_SHEETS = {}


def one_sheet(folder, name, values, item_rows):
    """Runs in the drawing process. The model is built once per process."""
    if not _SHEETS:
        spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
        model = load_model(folder)
        p = {x["name"]: value(x, x["value"]) for x in spec["parameter"]}
        parts = build_version(model, p, spec)
        metal_sheets = metal_sheets_start(model, p, parts)
        replaced = manual_work.apply_an(folder, parts, metal_sheets)[1]
        metal_sheets = {k: kt for k, kt in metal_sheets.items() if k not in replaced}
        masses_from_library(spec, parts)
        _SHEETS.update(orders(folder, model, spec, parts, metal_sheets, values, item_rows)[1])
    return trials(name, _SHEETS[name])


def orders(folder, model, spec, parts, metal_sheets, values, item_rows):
    """({file: function}, {drawing sheet: function})"""
    p = {x["name"]: value(x, x["value"]) for x in spec["parameter"]}
    call = lambda name: getattr(model, name)(dict(p)) if hasattr(model, name) else None  # noqa: E731
    addition, choice = call("drawing_dims"), None if "" in parts else call("detail_section")
    profile = call("cross_sections") or {}
    from build123d import Compound, export_step, export_stl
    from drawing import sheet_page
    nr = f"SP-{folder.parent.name}-{folder.name}"
    kg = lambda m: f"{m:.3f} kg" if m >= 0.01 else f"{m * 1000:.2f} g"  # noqa: E731
    meta = {"material": spec["material"][:32], "stock": spec["stock"][:38], "tolerance": spec.get("general_tolerance", "ISO 2768-mK"),
            "mass": kg(values["mass_kg"]), "version": folder.name, "created": f"SpecProduce {dt.date.today():%Y-%m-%d}",
            "checked": "-", "status": "Draft", "project": f"Design {folder.parent.name}"}
    names = {k["id"]: k for k in spec.get("components") or []}
    # drawing_dims returns a list for the main drawing or a dict {"": [...], "K03": [...]}
    mass = addition if isinstance(addition, dict) else {"": addition}

    def step():
        if not names:
            return export_step(parts[""][0], str(folder / "model.step"))
        group = []
        for k, v in parts.items():
            for i, t in enumerate(v, 1):
                c = copy.copy(t)
                c.label = f"{k} {names[k]['name']}" + (f" {i}" if len(v) > 1 else "")
                group.append(c)
        export_step(Compound(label=spec["designation"], children=group), str(folder / "model.step"))
        for k, v in parts.items():   # individually for further editing, in the coordinates of the assembly
            export_step(v[0], str(folder / f"part_{k}.step"))

    def stl():
        export_stl(overall(parts), str(folder / "model.stl"))
        write_scene(folder, parts)

    def listing():
        with open(folder / "bom.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Item", "Qty", "Description", "Article number", "Drawing number", "Material", "Type", "Total mass kg"])
            w.writerows([z["pos"], z["qty"], z["name"], z["article"] or "", f"{nr}-{z['id']}" if z["kind"] == "Made part" else "", z["material"], z["kind"],
                         f"{z['mass_kg']:.3f}"] for z in item_rows)

    def drawing():
        if not names:
            return sheet_page(parts[""][0], spec["designation"][:40], nr, meta, str(folder / "drawing"), mass.get(""))
        final_assembly(parts, "drawing", spec["designation"][:40])

    def final_assembly(selection, file, title):
        """Item numbers point to places that are actually visible in the front view."""
        from drawing import VIEWS, depth_image
        listing_k = [(k, t) for k, v in selection.items() for t in v]
        single = [(k, s) for k, t in listing_k for s in t.solids()]
        # The same view as in sheet_page(): the larger of front and side view
        view = "in_front" if values["length_x_mm"] >= values["width_y_mm"] else "left"
        best = {}
        for (k, _), (m, site) in zip(single, depth_image([s for _, s in single], VIEWS[view]["dir"], VIEWS[view]["up"])):
            if m >= 3 and m > best.get(k, (0,))[0]:
                best[k] = (m, site)
        pos = [(str(z["pos"]), best[z["id"]][1]) for z in item_rows if z["id"] in best]
        datatable = [[z["pos"], z["qty"], z["name"][:33], z["id"], z["material"][:28], f"{z['mass_kg']:.3f}"] for z in item_rows]
        sheet_page(overall(selection), title, nr, meta | {"material": "see bill of materials", "stock": "-"},
              str(folder / file), mass.get(""), occluded=False, item_list=pos, bom=datatable)

    def inner():
        travel = set(call("interior_view"))
        rest = {k: [t for i, t in enumerate(v, 1) if f"{k}.{i}" not in travel] for k, v in parts.items()}
        final_assembly({k: v for k, v in rest.items() if v}, "drawing_inner", f"{spec['designation']}, open"[:40])

    def single_sheet(k):
        t, z = parts[k][0], names[k]
        m = meta | {"material": z["material"][:32], "stock": "-", "mass": kg(volume(t) * 1e-9 * z["density_kg_m3"])}
        dest = str(folder / f"drawing_{k}")
        if k in profile:
            import production
            m["stock"] = profile[k].get("stock", "Extruded profile")[:38]
            return production.profile(t, profile[k], z["name"], f"{nr}-{k}", m, dest)
        sheet_page(t, z["name"], f"{nr}-{k}", m, dest, mass.get(k))

    def blank(k):
        import production
        t, z = metal_sheets[k].part(), names[k]
        production.flat_pattern(metal_sheets[k], t, z["name"], f"{nr}-{k}", meta | {
            "material": z["material"][:32], "stock": f"Sheet {metal_sheets[k].thickness:g} mm",
            "mass": kg(volume(t) * 1e-9 * z["density_kg_m3"])}, str(folder / f"flat_pattern_{k}"))

    def laser():
        import production_data
        data = json.loads((folder / "production.json").read_text(encoding="utf-8"))
        for k, d in data.items():
            if d["category"] == "plate":
                production_data.laser_dxf(parts[k][0], folder / (f"laser_{k}.dxf" if k else "laser.dxf"))

    files = {"Laser DXF": laser, "STEP": step, "STL": stl} | ({"Bill of materials": listing} if names else {})
    sheets = {"DXF": drawing}
    if hasattr(model, "interior_view"):
        sheets["Inside view"] = inner
    if choice:
        from section import section
        sheets["Detail section"] = lambda: section(parts, names, choice, spec["designation"], str(folder / "drawing_section"))
    if plan := call("cutting_plan"):
        from blank import panel_plan
        sheets["Cutting plan"] = lambda: panel_plan(plan, names, spec["designation"][:40], nr, meta, str(folder / "cutting_plan"))
    sheets |= {f"DXF {k}": lambda k=k: single_sheet(k) for k, z in names.items() if z["kind"] == "Made part"}
    sheets |= {f"Flat pattern {k}": lambda k=k: blank(k) for k in metal_sheets if k in names}
    return files, sheets


def samples(x) -> list:
    """Values of a parameter at which stretch() looks: all of a short list of whole numbers, otherwise four over the range."""
    if x.get("integer") and x["max"] - x["min"] <= 6:
        return list(range(int(x["min"]), int(x["max"]) + 1))
    return sorted({value(x, x["min"] + (x["max"] - x["min"]) * i / 3) for i in range(4)})


def stretch(folder: Path) -> dict:
    """How far does the bounding box of every part move with every parameter? With this the browser stretches the mesh it already has while a slider is pulled.
    {"base": {parameter: value}, "steps": {parameter: [[value, {part: [6 differences] or null if the part is missing there}], ...]}}. Unchanged parts are left out."""
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    model, base = load_model(folder), {x["name"]: value(x, x["value"]) for x in spec["parameter"]}

    def boxes(p):
        return {f"{k}.{i}": [*b.min, *b.max] for k, v in build_version(model, p, copy.deepcopy(spec)).items() for i, t in enumerate(v, 1) for b in [t.bounding_box()]}

    start, steps = boxes(base), {}
    for x in spec["parameter"]:
        if x["min"] >= x["max"]:
            continue
        row = [[base[x["name"]], {}]]
        for w in samples(x):
            if w == base[x["name"]]:
                continue
            try:
                there = boxes(base | {x["name"]: w})
            except Exception:   # not every value goes with the others, the neighbours have to do
                continue
            moved = {k: [round(q - r, 2) for q, r in zip(there[k], b)] if k in there else None for k, b in start.items()}
            row.append([w, {k: d for k, d in moved.items() if d is None or any(abs(q) >= 0.01 for q in d)}])
        if any(d for _, d in row):
            steps[x["name"]] = sorted(row, key=lambda z: z[0])
    return {"ok": True, "base": base, "steps": steps}


def probe(folder: Path, script_code: Path) -> dict:
    """Small experiment by the agent. The script may import from model if model.py already exists."""
    import io
    if (folder / "model.py").exists():
        load_model(folder)
    out = io.StringIO()
    space = {"__name__": "probe"}
    if (folder / "spec.json").exists():
        space["p"] = {x["name"]: value(x, x["value"]) for x in json.loads((folder / "spec.json").read_text(encoding="utf-8")).get("parameter", [])}
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(script_code.read_text(encoding="utf-8"), "probe.py", "exec"), space)
    except Exception as e:
        trace = [z for z in traceback.format_exception(e) if "probe.py" in z or "model.py" in z or z.startswith(type(e).__name__)]
        return {"ok": False, "error": (out.getvalue()[-3000:] + "\n" + "".join(trace))[-5000:]}
    return {"ok": True, "output": out.getvalue()[:8000]}


def main():
    folder = Path(sys.argv[1]).resolve()
    values = dict(a[2:].split("=", 1) for a in sys.argv[2:] if "=" in a)
    try:
        if "probe" in values:
            res = probe(folder, Path(values["probe"]))
        elif "--stretch" in sys.argv:
            os.nice(10)   # whoever is waiting for a model goes first
            res = stretch(folder)
        else:
            only = frozenset(filter(None, values.get("only", "").split(",")))
            res = main_run(folder, "--export" in sys.argv, "--preview" in sys.argv or bool(only), only)
    except Exception as e:
        spot = next((f for f in reversed(traceback.extract_tb(e.__traceback__)) if Path(f.filename).parent == folder / "blocks"), None)
        trace = [z for z in traceback.format_exception(e) if "model.py" in z or "/tools/" in z or z.startswith(type(e).__name__)]
        res = {"ok": False, "error": f"blocks/{Path(spot.filename).name}, line {spot.lineno}: {e}"[:3000] if spot else str(e) if isinstance(e, blocks.BlockError) else ("".join(trace) or repr(e))[-3000:]}
    dest = Path(values["dest"]) if "dest" in values else folder / "measurement.json"
    text = json.dumps(res, ensure_ascii=False, indent=None if "--stretch" in sys.argv else 1)
    if "--stretch" in sys.argv:   # is read while other pages are open, so in one go
        dest.with_suffix(".tmp").write_text(text, encoding="utf-8")
        dest.with_suffix(".tmp").replace(dest)
    else:
        dest.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
