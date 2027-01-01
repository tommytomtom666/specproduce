"""Puts a combination together: add, swap and update projects, show a preview, build the exact models and join them.

Every project is built by itself with its own code, parameters and checks, exactly as if somebody had typed the values into its configurator.
Only what follows from the connections is added here: the order (who gives a measured value is built first), the place of every project, and the interference between them.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from django.conf import settings
from django.db import transaction
from django.db.models import Max

from .. import jobs, storage
from ..design import specs
from ..engine import execution, postprocessing, preview
from ..models import Design, Version, short_name
from ..pipeline import workflow
from ..spec import configurator, rulebook
from . import contracts, fitting
from .fitting import DoesNotFit
from .models import Combination, Member

log = logging.getLogger(__name__)
S = Combination.Status
FINISHED = (Version.Status.DONE, Version.Status.DEVIATION)
SCRIPT = Path(execution.WORKER).with_name("combine.py")
DOCUMENTS = {".step", ".stl", ".dxf", ".pdf", ".csv", ".md"}
KEEP = 8   # previews per combination


# ---------------------------------------------------------------- Members
def frozen(design) -> tuple[Version, dict]:
    """Version in force, fields, rules and connections as they are today."""
    v = specs.ensure(design)
    if not v or v.status not in FINISHED:
        raise ValueError(f"{design.title} has no finished version yet")
    spec, connections = v.data("spec.json"), contracts.load(design)
    if f := contracts.check(connections, spec, (v.data("measurement.json") or {}).get("metrics") or {}):
        raise ValueError(f"The connections of {design.title} are faulty: " + "; ".join(f))
    return v, {"config": configurator.load(design, spec).model_dump(mode="json"), "rules": rulebook.for_(design), "connections": [c.model_dump(mode="json") for c in connections]}


def start(name, design, home=None) -> Combination:
    if len(name.strip()) < 2:
        raise ValueError("The combination needs a name.")
    v, state = frozen(design)
    with transaction.atomic():
        c = Combination.objects.create(name=name.strip()[:120], home=home)
        Member.objects.create(combination=c, number=1, version=v, frozen=state)
    return c


def attach(c, parent, onto, design, own) -> Member:
    """Plugs a project into a free connection."""
    _idle(c)
    v, state = frozen(design)
    members = list(c.members.all())
    a = next((x for x in free(members) if x["member"].pk == parent.pk and x["c"].name == onto), None)
    b = next((x for x in state["connections"] if x["name"] == own), None)
    if not a or not b:
        raise ValueError("This connection is no longer free.")
    if b["type"] != a["c"].type or b["side"] == a["c"].side:
        raise ValueError(f"{design.title} does not have the matching side of this connection")
    nr = c.members.aggregate(n=Max("number"))["n"] + 1
    return Member.objects.create(combination=c, number=nr, version=v, frozen=state, parent=parent, onto=onto, own=own)


def assemble(job, designs) -> Combination:
    """A combination from its description: {"name", "home", "members": [{"values", "parent", "onto", "own"}]} with one design for each member. "home" shows it in the configurator of the first project."""
    c = start(job["name"], designs[0], designs[0] if job.get("home") else None)
    try:
        members = list(c.members.all())
        for x, design in zip(job["members"][1:], designs[1:]):
            members.append(attach(c, members[x["parent"] - 1], x["onto"], design, x["own"]))
        if values := {f"m{m.number}-{n}": w for m, x in zip(members, job["members"]) for n, w in (x.get("values") or {}).items()}:
            enter(c, values)
    except ValueError:
        c.discard()
        raise
    return c


def remove(m):
    _idle(m.combination)
    if not m.parent_id:
        raise ValueError("The first project holds the others. Delete the whole combination instead.")
    if m.children.exists():
        raise ValueError(f"Something is still attached to {m.title}. Please remove that first")
    built = m.built
    m.delete()
    release(built)


def update(m):
    """Takes over the version in force with its fields, rules and connections."""
    _idle(m.combination)
    _replace(m, m.version.design, m.own)


def swap(m, design):
    """Puts another project in the same place. It needs the matching side for everything that is attached."""
    _idle(m.combination)
    wanted = next(c for c in connections_of(m) if c.name == m.own) if m.parent_id else None
    own = next((c.name for c in contracts.load(design) if wanted and (c.type, c.side) == (wanted.type, wanted.side)), "")
    if wanted and not own:
        raise ValueError(f"{design.title} does not have the matching side of this connection")
    _replace(m, design, own)


def connections_of(m) -> list[contracts.Connection]:
    return list(fitting.connections(m).values())


def _replace(m, design, own):
    v, state = frozen(design)
    old, new, used = fitting.connections(m), {c["name"]: c for c in state["connections"]}, {own}
    moved = []
    for child in m.children.all():
        was = old[child.onto]
        found = next((n for n in [child.onto, *new] if n in new and n not in used and (new[n]["type"], new[n]["side"]) == (was.type, was.side)), None)
        if not found:
            raise ValueError(f"{design.title} has no connection for {child.title}")
        used.add(found)
        moved.append((child, found))
    if m.parent_id and own not in new:
        raise ValueError(f"{design.title} no longer has the connection with which it was attached")
    parameter = {p["name"] for p in v.data("spec.json")["parameter"]}
    same_design, built = design.pk == m.version.design_id, m.built
    with transaction.atomic():
        m.version, m.frozen, m.own, m.built = v, state, own, None
        m.values = {n: w for n, w in m.values.items() if same_design and n in parameter}
        m.save()
        for child, _ in moved:   # in two steps, two children may trade places
            Member.objects.filter(pk=child.pk).update(onto=f"-{child.pk}")
        for child, name in moved:
            Member.objects.filter(pk=child.pk).update(onto=name)
    release(built)


def news(m) -> bool:
    """The project has moved on since this member was added."""
    try:
        v, state = frozen(m.version.design)
    except ValueError:
        return False
    return v.pk != m.version_id or state != m.frozen


def offers() -> dict[tuple, list]:
    """{(type, side): [(design, connection)]} of all finished projects."""
    out = {}
    for design in Design.objects.select_related("project"):
        try:
            connections = contracts.load(design)
        except ValueError:   # its page says what is wrong
            continue
        if connections and specs.valid(design):
            for c in connections:
                out.setdefault((c.type, c.side), []).append((design, c))
    return out


def free(members, known=None) -> list[dict]:
    """Every connection nobody uses yet, with the projects that fit on it."""
    known, kinds = offers() if known is None else known, contracts.types()
    used = {(m.parent_id, m.onto) for m in members if m.parent_id} | {(m.pk, m.own) for m in members if m.parent_id}
    return [{"member": m, "c": c, "type": kinds[c.type], "fitting": known.get((c.type, kinds[c.type].other(c.side)), [])}
            for m in members for c in connections_of(m) if (m.pk, c.name) not in used and c.type in kinds]


def _idle(c):
    if c.status == S.BUILDING:
        raise ValueError("The combination is being built. Please wait until that is done.")


def enter(c, entries):
    """Values from the page, named m<number>-<parameter>. What follows another project cannot be entered."""
    _idle(c)
    members = list(c.members.all())
    fixed = {m.pk: locked(m, members) for m in members}
    for m in members:
        k = configurator.Configurator.model_validate(m.frozen["config"])
        given = {n: entries[f"m{m.number}-{n}"] for g in k.groups for n in (f.parameter for f in g.fields) if f"m{m.number}-{n}" in entries and n not in fixed[m.pk]}
        try:
            spec, _ = configurator.adopt(rulebook.with_wish(m.version), {**{n: w for n, w in m.values.items() if n not in given}, **given}, k)
        except ValueError as e:
            raise DoesNotFit(f"{m.title}: {e}", m) from e
        values = {p["name"]: p["value"] for p in spec["parameter"] if p["name"] in given}
        if any(m.values.get(n) != w for n, w in values.items()):
            m.values |= values
            m.save(update_fields=["values"])


def locked(m, members) -> set[str]:
    """Parameters that its connections decide. Those of an optional quantity the other side does not state stay open."""
    out = set()
    for one, c1, two, c2, _ in fitting.links(members):
        for me, mine, theirs in ((one, c1, c2), (two, c2, c1)):
            if me.pk == m.pk:
                out |= set(mine.sets) | {n for n, x in mine.follows.items() if not isinstance(x, str) or contracts.core.names(x) <= set(theirs.states)}
    return out


# ---------------------------------------------------------------- Fit, build what is missing, fit again
def key(c) -> str:
    """Changes with everything the result depends on."""
    rows = [[m.number, m.version_id, m.frozen, m.values, m.parent_id, m.own, m.onto] for m in c.members.all()]
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:16]


def _settle(c, measured, build):
    """Builds one project after the other until every value that another one waits for is known."""
    members = list(c.members.select_related("version__design__project", "built"))
    for _ in range(3 * len(members) + 1):
        state = fitting.fit(members, measured)
        missing = [f for f in state.values() if f.metrics is None]
        if not missing:
            return members, state
        ready = next((f for f in missing if not f.pending), None)
        if not ready:
            raise DoesNotFit("These projects wait for each other's measured values: " + ", ".join(f.member.title for f in missing))
        build(ready)
    raise DoesNotFit("The projects keep changing each other's dimensions and never settle. Let only one side give each quantity")


def _own(m, spec, rules) -> bool:
    return fitting.key(spec) == fitting.key(m.version.data("spec.json")) and rulebook.state(m.version)["rules"] == rules


def _model(m, spec) -> Path:
    """Folder of the quick model with these values. Without changes it is the one of the version itself."""
    if _own(m, spec, m.frozen["rules"]) and m.version.has("scene.json"):
        return m.version.folder
    s = hashlib.sha256(json.dumps([m.version_id, fitting.key(spec), m.frozen["rules"]]).encode()).hexdigest()[:20]
    return settings.DATA_DIR / "combinations" / "models" / s


def quick_metrics(m, spec) -> dict | None:
    d = _model(m, spec)
    try:
        result = json.loads((d / ("measurement.json" if d == m.version.folder else "quick.json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return result["metrics"] if result.get("ok") else None


def _quick_build(f: fitting.Fitted):
    v, dest = f.member.version, _model(f.member, f.spec)
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    preview.fill(v, dest, json.dumps(f.spec, ensure_ascii=False, sort_keys=True), postprocessing.listing(v), f.member.frozen["rules"], (v.folder / "model.py").read_bytes())
    result = execution.quick_build(dest)
    if not result["ok"]:
        raise DoesNotFit(f"{f.member.title} cannot be built like this: {result['error']}", f.member)


# ---------------------------------------------------------------- Preview
def _state_file(c) -> Path:
    return c.folder / "preview.json"


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.with_suffix(".tmp").write_text(json.dumps(data), encoding="utf-8")
    path.with_suffix(".tmp").replace(path)


def preview_state(c) -> dict:
    """{"key", "done", "text", "error", "size"} of the latest preview."""
    try:
        return json.loads(_state_file(c).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def launch_preview(c) -> str:
    k, now, name = key(c), preview_state(c), f"combination-preview:{c.pk}"
    job = jobs.current(name)
    if now.get("key") == k and (now.get("done") and not now.get("error") or job and job.args == [c.pk, k]):
        return k
    _write(_state_file(c), {"key": k, "done": False, "text": "Waiting"})
    jobs.cancel(name)
    jobs.submit("combining.preview", c.pk, k, key=name)
    return k


class _Outdated(Exception):
    """Somebody has changed a value in the meantime, a newer preview is waiting."""


@jobs.task("combining.preview", queue=jobs.QUICK)
def run_preview(pk, k):
    c = Combination.objects.filter(pk=pk).first()
    if not c:   # deleted in the meantime
        return
    note = lambda **x: _write(_state_file(c), {"key": k, "done": False} | x)  # noqa: E731

    def build(f):
        if preview_state(c).get("key") != k:
            raise _Outdated
        note(text=f"{f.member.title} is being built")
        _quick_build(f)
    if preview_state(c).get("key") != k:
        return
    try:
        members, state = _settle(c, quick_metrics, build)
        size = _join_scenes(c.folder / "preview" / k, members, state)
        if preview_state(c).get("key") == k:
            note(done=True, size=size)
    except _Outdated:
        return
    except Exception as e:
        if not isinstance(e, DoesNotFit):
            log.exception("Preview of combination %s", pk)
        if preview_state(c).get("key") == k:
            note(done=True, error=str(e) if isinstance(e, DoesNotFit) else f"The preview failed: {type(e).__name__}: {e}"[:600])
    for d in sorted((c.folder / "preview").glob("*"), key=lambda d: d.stat().st_mtime, reverse=True)[KEEP:]:
        shutil.rmtree(d, ignore_errors=True)


def _join_scenes(dest, members, state) -> list[float]:
    """One mesh of all projects, each moved to its place. Returns the outer dimensions."""
    places, directory, data, low, high = fitting.places(members, state), [], bytearray(), np.full(3, np.inf), np.full(3, -np.inf)
    for m in members:
        d, t = _model(m, state[m.pk].spec), places[m.pk]
        raw = storage.read(d, "scene.bin")
        for x in json.loads(storage.read(d, "scene.json")):
            points = np.frombuffer(raw, "<f4", 3 * x["points"], x["ab"]).reshape(-1, 3).astype(float) @ t[:3, :3].T + t[:3, 3]
            low, high = np.minimum(low, points.min(axis=0)), np.maximum(high, points.max(axis=0))
            directory.append(x | {"k": f"{m.number}-{x['k']}", "id": f"{m.number}-{x['id']}", "ab": len(data)})
            data += points.astype("<f4").tobytes() + raw[x["ab"] + 12 * x["points"]:x["ab"] + 12 * x["points"] + 12 * x["triangles"]]
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "scene.bin").write_bytes(data)
    _write(dest / "scene.json", directory)
    return [round(float(x), 1) for x in high - low]


# ---------------------------------------------------------------- Exact build
def _result_file(c) -> Path:
    return c.folder / "build" / "result.json"


def result(c) -> dict | None:
    """Of the last complete build. "current" says whether it still belongs to the values of today."""
    try:
        r = json.loads(_result_file(c).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return r | {"current": r["key"] == key(c)}


def launch(c):
    """Exact models with drawings, FEM and all checks of every project, then the assembly. Runs in the background."""
    _idle(c)
    with transaction.atomic():
        Combination.objects.filter(pk=c.pk).update(status=S.BUILDING, error="")
        jobs.submit("combining.build", c.pk, key=_job(c))


def _job(c):
    return f"combination:{c.pk}"


def _exact(m, spec) -> Version | None:
    if _own(m, spec, m.frozen["rules"]):
        return m.version
    b = m.built
    return b if b and b.status in FINISHED and b.predecessor_id == m.version_id and fitting.key(b.data("spec.json")) == fitting.key(spec) and rulebook.state(b)["rules"] == m.frozen["rules"] else None


def _exact_build(f: fitting.Fitted):
    m, old = f.member, f.member.built
    v = workflow.create_version(m.version.design, f.result.instruction(), m.version, only_parameter=True, for_order=True)
    (v.folder / "spec.json").write_text(json.dumps(f.spec, ensure_ascii=False, indent=2), encoding="utf-8")
    rulebook.write(v.folder, m.frozen["rules"], f.result.wish)
    m.built = v
    m.save(update_fields=["built"])
    release(old)
    workflow.run_pass(v, ab=3)
    v.refresh_from_db()
    if v.status not in FINISHED:
        raise DoesNotFit(f"{m.title} could not be built: {v.error}", m)


def release(v):
    """Deletes an exact model that nothing uses any more."""
    if v and v.for_order and not (v.positions.exists() or v.orders.exists() or Member.objects.filter(built=v).exists() or Member.objects.filter(version=v).exists()):
        folder = v.folder
        v.delete()
        storage.forget(folder)
        shutil.rmtree(folder, ignore_errors=True)


def release_if_unused(pk):
    if v := Version.objects.filter(pk=pk).first():
        release(v)


@jobs.task("combining.build", queue=jobs.BUILD)
def run_build(pk):
    c = Combination.objects.filter(pk=pk).first()
    if not c:
        return
    k = key(c)
    try:
        members, state = _settle(c, lambda m, spec: v.data("measurement.json")["metrics"] if (v := _exact(m, spec)) else None, _exact_build)
        r = _join(c, members, state) | {"key": k}
        storage.archive(c.folder / "build")
        _write(_result_file(c), r)
        status, error = S.DONE if r["good"] else S.DEVIATION, ""
    except Exception as e:
        if not isinstance(e, DoesNotFit):
            log.exception("Combination %s", pk)
        status, error = S.ERROR, str(e) if isinstance(e, DoesNotFit) else f"The build failed: {type(e).__name__}: {e}"[:2000]
    Combination.objects.filter(pk=pk).update(status=status, error=error)


def _join(c, members, state) -> dict:
    """STEP, drawing and bill of materials of the whole, and the check between the projects."""
    dest, places = c.folder / "build", fitting.places(members, state)
    storage.forget(dest)
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    versions = {m.pk: _exact(m, state[m.pk].spec) for m in members}
    job = {"name": c.name, "number": f"SP-C{c.pk}", "members": [{"number": m.number, "title": m.title, "step": f"{m.number}.step", "matrix": places[m.pk].tolist(), "mass_kg": state[m.pk].metrics["mass_kg"]} for m in members]}
    for m in members:
        with storage.open_file(versions[m.pk].folder, "model.step")[0] as source, open(dest / f"{m.number}.step", "wb") as f:
            shutil.copyfileobj(source, f)
    (dest / "job.json").write_text(json.dumps(job), encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="specproduce-") as tmp:
        code, output = execution.run([sys.executable, "-I", str(SCRIPT), str(dest)], dest, execution.environment(Path(tmp)), settings.SPECPRODUCE_TIME_LIMIT)
    try:
        r = json.loads((dest / "combined.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise DoesNotFit(f"The assembly could not be calculated (code {code}). {output[-800:]}") from None
    if not r["ok"]:
        raise DoesNotFit(f"The assembly could not be calculated: {r['error']}")
    for m in members:
        (dest / f"{m.number}.step").unlink()
    rows = [{"project": m.number, "title": m.title, **z} for m in members for z in versions[m.pk].data("measurement.json").get("bom") or [_single(m, state[m.pk])]]
    _bom_file(dest / "bom.csv", rows)
    checks = fitting.checks(members, state)
    parts = [{"number": m.number, "title": m.title, "version": versions[m.pk].pk, "status": versions[m.pk].status,
              "violated": [f"{x['id']} {x['text']}" for x in execution.violated(versions[m.pk].data("measurement.json"))]} for m in members]
    return r | {"mass_kg": round(sum(x["mass_kg"] for x in job["members"]), 2), "checks": checks, "projects": parts, "bom": rows,
                "good": r["collision_mm3"] <= 1 and all(x["status"] == "met" for x in checks) and all(x["status"] == Version.Status.DONE and not x["violated"] for x in parts)}


def _single(m, f):
    return {"id": "", "qty": 1, "name": f.spec["designation"], "material": f.spec["material"], "kind": "Made part", "article": None, "mass_kg": f.metrics["mass_kg"]}


def _bom_file(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Project", "Item", "Qty", "Description", "Article number", "Material", "Type", "Total mass kg"])
        w.writerows([f"{z['project']} {z['title']}", f"{z['project']}-{z['id']}".rstrip("-"), z["qty"], z["name"], z["article"] or "", z["material"], z["kind"], f"{z['mass_kg']:.3f}"] for z in rows)


def package(c) -> io.BytesIO:
    """Assembly and, in a folder for each project, its own documents."""
    buffer, r = io.BytesIO(), result(c)
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        places = [(c.folder / "build", ""), *((v.folder, f"{x['number']}_{short_name(x['title'])}/") for x in r["projects"] if (v := Version.objects.filter(pk=x["version"]).first()))]
        for folder, prefix in places:
            for name in storage.names(folder):
                if Path(name).suffix in DOCUMENTS:
                    z.writestr(prefix + name, storage.read(folder, name))
    buffer.seek(0)
    return buffer


def clean_up():
    """After a restart: what no worker is busy with any more is not being built."""
    for c in Combination.objects.filter(status=S.BUILDING):
        if not jobs.current(_job(c)):
            c.status, c.error = S.ERROR, "The build was interrupted because the server was restarted. Please start it again."
            c.save(update_fields=["status", "error"])
