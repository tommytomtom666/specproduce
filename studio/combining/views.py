"""Pages for combinations and for the connections of a project."""
import json

from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .. import storage
from ..design.overview import three_d
from ..models import Design, Project, Version
from ..spec import configurator, rulebook
from . import assembly, attached, contracts, fitting
from .models import Combination

PREVIEW_FILES = {"scene.json": "application/json", "scene.bin": "application/octet-stream"}
FILES = PREVIEW_FILES | {"model.step": "model/step", "drawing.pdf": "application/pdf", "drawing.dxf": "image/vnd.dxf", "drawing.png": "image/png", "bom.csv": "text/csv"}
INLINE = ("application/pdf", "image/png", *PREVIEW_FILES.values())


def _usable():
    """Designs with a finished version and sound connections, for the choice of the first project."""
    return sorted({d for rows in assembly.offers().values() for d, _ in rows}, key=lambda d: d.title)


# ---------------------------------------------------------------- List
@require_http_methods(["GET", "POST"])
def combinations(request):
    error = None
    if request.method == "POST":
        try:
            design = get_object_or_404(Design, pk=request.POST.get("design") or 0)
            return redirect("combination", assembly.start(request.POST.get("name", ""), design).pk)
        except ValueError as e:
            error = str(e)
    rows = [{"c": c, "members": list(c.members.select_related("version__design__project")), "image": storage.exists(c.folder / "build", "drawing.png")} for c in Combination.objects.all()]
    return render(request, "combining/combinations.html", {"zone": "combinations", "rows": rows, "designs": _usable(), "error": error, "name": request.POST.get("name", "")}, status=400 if error else 200)


# ---------------------------------------------------------------- One combination
def _combination(pk):
    return get_object_or_404(Combination, pk=pk)


def _members(c):
    return list(c.members.select_related("version__design__project", "parent", "built"))


def _live(c, members) -> dict:
    """What changes while values are entered: fields, values from the connections, checks. Does not build anything."""
    try:
        state, error, culprit = fitting.fit(members, assembly.quick_metrics), None, None
    except fitting.DoesNotFit as e:
        state, error, culprit = None, str(e), e.member
    by, rows = {m.pk: m for m in members}, []
    for m in members:
        k, spec = configurator.Configurator.model_validate(m.frozen["config"]), m.version.data("spec.json")
        f = state[m.pk] if state else None
        try:
            fixed = assembly.locked(m, members)
        except fitting.DoesNotFit:   # a connection is gone, the message says which
            fixed = set()
        entries = f.entries if f else {n: w for n, w in m.values.items()}
        try:
            shown, _ = configurator.adopt(rulebook.with_wish(m.version), entries, k)
        except ValueError:
            shown = spec
        groups = configurator.view(k, shown)
        fields = [x for g in groups for x in g["fields"]]
        notes = {n["name"]: n for n in rulebook.field_notes(f.result if f else None, fields, False, rulebook.choices(m.version, entries, False, k, m.frozen["rules"]) if f else {})}
        labels = {x["name"]: x for x in fields}
        given = []
        for n in sorted(fixed, key=lambda n: list(labels).index(n) if n in labels else 99):
            p = next(p for p in spec["parameter"] if p["name"] == n)
            t = f.taken.get(n) if f else {"value": None, "from": None, "quantity": ""}
            given.append({"label": labels[n]["label"] if n in labels else p["description"], "unit": p.get("unit", "mm"), "value": t["value"] if t else next(x["value"] for x in f.spec["parameter"] if x["name"] == n),
                          "text": rulebook.amount(p, t["value"] if t and t["value"] is not None else next(x["value"] for x in (f.spec if f else spec)["parameter"] if x["name"] == n)), "from": t["from"].title if t and t["from"] else None, "unknown": not f, "quantity": t["quantity"] if t else ""})
        for g in groups:
            g["fields"] = [x | {"rule": notes[x["name"]], "name": f"m{m.number}-{x['name']}"} for x in g["fields"] if x["name"] not in fixed]
        rows.append({"m": m, "groups": [g for g in groups if g["fields"]], "given": given, "in_force": f.result.in_force if f else [], "mass": f.metrics["mass_kg"] if f and f.metrics else None,
                     "culprit": culprit is not None and culprit.pk == m.pk, "parent": by.get(m.parent_id), "presets": [{"name": x.name, "values": {f"m{m.number}-{n}": w for n, w in x.values.items() if n not in fixed}} for x in k.presets if not x.article and set(x.values) - fixed], "fields": [x for g in groups for x in g["fields"]]})
    return {"c": c, "rows": rows, "fit_error": error, "checks": fitting.checks(members, state) if state else [], "preview": assembly.preview_state(c)}


def _colours(members) -> dict:
    out = {}
    for m in members:
        for k, x in three_d(m.version, [dict(z) for z in m.version.data("measurement.json").get("bom") or []]).items():
            out[f"{m.number}-{k}"] = x | {"name": f"{m.title}: {x['name']}"}
        out.setdefault(f"{m.number}-", {"colour": "#7f97a3", "name": m.title, "clear": False})
    return out


def _page(request, c, error=None):
    if c.home_id:
        error = error or attached.follow(c)
    members = _members(c)
    k = assembly.launch_preview(c)
    context, r = _live(c, members), assembly.result(c)
    kinds, used = contracts.types(), {(m.pk, m.own) for m in members if m.parent_id} | {(m.parent_id, m.onto) for m in members if m.parent_id}
    offers = assembly.offers()
    free = assembly.free(members, offers)
    for row in context["rows"]:
        m = row["m"]
        row |= {"news": assembly.news(m), "free": [x for x in free if x["member"].pk == m.pk], "removable": bool(m.parent_id) and not any(x.parent_id == m.pk for x in members)}
        own = fitting.connections(m).get(m.own)
        needed = {(x.type, x.side) for x in fitting.connections(m).values() if (m.pk, x.name) in used}
        row["exchange"] = [d for d in _usable_from(offers) if d.pk != m.version.design_id and needed and needed <= {key for key, rows in offers.items() if any(x.pk == d.pk for x, _ in rows)}]
        row["link"] = {"type": kinds[own.type], "own": own, "onto": fitting.connections(row["parent"]).get(m.onto)} if own and own.type in kinds else None
    ready = next((d for d in [f"preview/{k}"] if (c.folder / d / "scene.json").exists()), None)
    if r:
        r["outdated"] = not r["current"]
        titles = {x["number"]: x["title"] for x in r["projects"]}
        r["pairs"] = [{"a": titles[x["a"][0]], "a_part": x["a"][1], "b": titles[x["b"][0]], "b_part": x["b"][1], "mm3": x["mm3"]} for x in r["pairs"]]
        r["rows"] = [x | {"v": Version.objects.filter(pk=x["version"]).select_related("design").first()} for x in r["projects"]]
    return render(request, "combining/combination.html", context | {
        "zone": "combinations", "error": error, "result": r, "scene": f"{reverse('combination_preview_file', args=[c.pk, k, 'x'])[:-1]}" if ready else "", "colours3d": _colours(members)} | _home(c), status=400 if error else 200)


def _home(c) -> dict:
    """What the page needs as the configurator of a project."""
    return {"project": c.home.project, "tab": "configurator", "b": c.home, "slots": attached.slots(c.home, c), "zone": ""} if c.home_id else {}


def _place(c):
    """Address of the page: a combination that belongs to a project is shown there."""
    return redirect(f"{reverse('project', args=[c.home.project_id])}?design={c.home_id}") if c.home_id else redirect("combination", c.pk)


def home(request, c):
    """The configurator of a project with everything that is attached to it."""
    return _page(request, c)


@require_POST
def slot(request, pk):
    """Attaches, swaps or removes a project, chosen in the configurator of another one."""
    d, other, own = _built(pk), None, ""
    c = attached.of(d)
    if what := request.POST.get("with", ""):
        number, _, own = what.partition(":")
        other = get_object_or_404(Design, pk=int(number) if number.isdecimal() else 0)
    try:
        c = attached.choose(d, request.POST.get("onto", ""), other, own)
    except ValueError as e:
        if c:
            return _page(request, c, str(e))
        return render(request, "studio/_message.html", {"error": str(e)}, status=400)
    return _place(c) if c else redirect(f"{reverse('project', args=[d.project_id])}?design={d.pk}")


def _usable_from(offers):
    return sorted({d for rows in offers.values() for d, _ in rows}, key=lambda d: d.title)


@require_GET
def combination(request, pk):
    c = _combination(pk)
    return _place(c) if c.home_id else _page(request, c)


@require_POST
def values(request, pk):
    c, error = _combination(pk), None
    try:
        assembly.enter(c, request.POST)
        assembly.launch_preview(c)
    except ValueError as e:
        error = str(e)
    return _reply(request, c, error)


@require_GET
def preview(request, pk):
    return _reply(request, _combination(pk))


def _reply(request, c, error=None):
    """State of the preview, and along the way everything that depends on the values."""
    r = assembly.result(c)
    live, first = _live(c, _members(c)), "first" in request.GET or "first" in request.POST
    r = render(request, "combining/_preview.html", live | {"entry_error": error, "swap": True, "first": first, "built": bool(r), "outdated": bool(r) and not r["current"]})
    s = live["preview"]
    if first and s.get("done") and not s.get("error"):   # the 3D view starts with a model, so the page begins again with it
        r["HX-Refresh"] = "true"
    elif not error and s.get("done") and not s.get("error"):
        r["HX-Trigger"] = json.dumps({"model": {"basis": f"{reverse('combination_preview_file', args=[c.pk, s['key'], 'x'])[:-1]}"}})
    return r


@require_GET
def preview_file(request, pk, key, name):
    d = _combination(pk).folder / "preview" / key / name
    if name not in PREVIEW_FILES or not d.exists():
        raise Http404
    return FileResponse(open(d, "rb"), content_type=PREVIEW_FILES[name])


@require_POST
def attach(request, pk):
    c = _combination(pk)
    try:
        # onto is "<number of the member>:<connection>", with "<design>:<its connection>"
        number, onto = request.POST.get("onto", "").split(":")
        design, own = request.POST.get("with", "").split(":")
        assembly.attach(c, get_object_or_404(c.members, number=int(number)), onto, get_object_or_404(Design, pk=int(design)), own)
    except ValueError as e:
        return _page(request, c, str(e))
    return _place(c)


@require_POST
def member(request, pk, number, what):
    c = _combination(pk)
    m = get_object_or_404(c.members, number=number)
    try:
        if what == "remove":
            assembly.remove(m)
        elif what == "update":
            assembly.update(m)
        elif what == "swap":
            assembly.swap(m, get_object_or_404(Design, pk=request.POST.get("design") or 0))
        else:
            raise Http404
    except ValueError as e:
        return _page(request, c, str(e))
    return _place(c)


@require_POST
def build(request, pk):
    c = _combination(pk)
    try:
        assembly.enter(c, request.POST)
        fitting.fit(_members(c), assembly.quick_metrics)   # says at once if something does not fit
        assembly.launch(c)
    except ValueError as e:
        return _page(request, c, str(e))
    return _place(c)


@require_GET
def state(request, pk):
    c = _combination(pk)
    r = render(request, "combining/_state.html", {"c": c, "running": _running(c)})
    if c.status != Combination.Status.BUILDING:
        r["HX-Refresh"] = "true"
    return r


def _running(c):
    """The project that is being calculated right now."""
    return next((m for m in c.members.select_related("built") if m.built and m.built.status in Version.ACTIVE_RUN), None)


@require_GET
def file(request, pk, name):
    folder = _combination(pk).folder / "build"
    if name not in FILES or not storage.exists(folder, name):
        raise Http404
    return FileResponse(storage.open_file(folder, name)[0], content_type=FILES[name], as_attachment=FILES[name] not in INLINE or "download" in request.GET, filename=name)


@require_GET
def package(request, pk):
    c = _combination(pk)
    if not assembly.result(c):
        raise Http404
    return FileResponse(assembly.package(c), as_attachment=True, filename=f"combination_{c.pk}.zip")


@require_POST
def delete(request, pk):
    c = _combination(pk)
    if c.status == Combination.Status.BUILDING:
        return _page(request, c, "The combination is being built. Please wait until that is done.")
    to = f"{reverse('project', args=[c.home.project_id])}?design={c.home_id}" if c.home_id else reverse("combinations")
    c.discard()
    return redirect(to)


# ---------------------------------------------------------------- Connections of a project
def _design(p, pk):
    designs = [d for d in p.designs.all() if d.built]
    return designs, next((d for d in designs if str(d.pk) == str(pk or "")), designs[0] if designs else None)


def _connections(request, p, design=None, **extra):
    designs, d = _design(p, design or request.GET.get("design"))
    kinds, context = contracts.types(), {"project": p, "tab": "connections", "designs": designs, "b": d}
    if d:
        v = d.built
        spec, metrics = v.data("spec.json"), (v.data("measurement.json") or {}).get("metrics") or {}
        try:
            listing = contracts.load(d)
            faults = contracts.check(listing, spec, metrics)
        except ValueError as e:
            listing, faults = [], [str(e)]
        offers, p_all = assembly.offers(), {x["name"]: x["value"] for x in spec["parameter"]}
        known = metrics | fitting.core.main_dimensions(spec, p_all) | p_all
        rows = []
        for c in listing:
            t = kinds.get(c.type)
            rows.append({"c": c, "t": t, "side": t.sides.get(c.side, c.side) if t else c.side, "quantities": [
                {"q": q, "gives": q.given_by == c.side, "formula": c.states.get(q.name), "value": _value(c.states.get(q.name), known)} for q in t.quantities] if t else [],
                "fitting": [x for x, _ in offers.get((c.type, t.other(c.side)), [])] if t and c.side in t.sides else []})
        edit = request.GET.get("edit") or extra.pop("edit", "")
        old = next((c for c in listing if c.name == edit), None)
        if "type" in request.POST:   # could not be saved: keep what was entered
            try:
                old = contracts.from_form(request.POST)
            except ValueError:
                pass
        kind = request.POST.get("type") or request.GET.get("type") or (old.type if old else "")
        context |= {"rows": rows, "faults": faults, "text": extra.pop("text", None) or contracts.text_of(d) or contracts.as_text([]), "edit": old, "kind": kind, "type": kinds.get(kind), "form": _form(kinds.get(kind), old, request.POST.get("side") or request.GET.get("side"), request.POST.get("old", old.name if old else "")),
                    "known": [{"name": n, "value": w, "parameter": n in p_all} for n, w in known.items() if isinstance(w, (int, float))], "parameter": spec["parameter"]}
    return render(request, "combining/connections.html", context | {"types": kinds, "message": "Saved" if "saved" in request.GET else None} | extra, status=400 if extra.get("error") else 200)


def _value(formula, known):
    try:
        return contracts.evaluate(formula, known) if formula is not None else None
    except ValueError:
        return None


def _form(t, old, side, replaces):
    """Rows of the form for one connection of this type."""
    if not t:
        return None
    side = old.side if old and not side else side if side in t.sides else next(iter(t.sides))
    states, follows, sets = (old.states, old.follows, old.sets) if old else ({}, {}, {})
    pairs = lambda d, n: [{"i": i, "name": x[0], "value": x[1]} for i, x in enumerate([*d.items(), *[("", "")] * n])][:12]  # noqa: E731
    return {"side": side, "old": replaces, "at": dict(zip("xyz", old.at if old else [0, 0, 0])), "turn": dict(zip("xyz", old.turn if old else [0, 0, 0])), "states": [{"q": q, "gives": q.given_by == side, "value": states.get(q.name, "")} for q in t.quantities],
            "follows": pairs(follows, 2), "sets": pairs(sets, 2), "other": [q.name for q in t.quantities if q.given_by != side]}


@require_GET
def connections(request, pk):
    return _connections(request, get_object_or_404(Project, pk=pk))


def _save(design, listing):
    v = design.built
    if f := contracts.check(listing, v.data("spec.json"), (v.data("measurement.json") or {}).get("metrics") or {}):
        raise ValueError("\n".join(f))
    design.folder.mkdir(parents=True, exist_ok=True)
    contracts.file(design).write_text(contracts.as_text(listing), encoding="utf-8")


def _built(pk):
    d = get_object_or_404(Design.objects.select_related("project"), pk=pk)
    if not d.built:
        raise Http404
    return d


@require_POST
def connection_store(request, pk):
    """One connection from the form, or the whole file from the text field."""
    d = _built(pk)
    try:
        if "text" in request.POST:
            listing = contracts.read(request.POST["text"])
            _save(d, listing)
        else:
            new, old = contracts.from_form(request.POST), request.POST.get("old", "")
            listing = contracts.load(d)
            if new.name != old and any(c.name == new.name for c in listing):
                raise ValueError(f"Duplicate connection: {new.name}")
            _save(d, [new if c.name == old else c for c in listing] if any(c.name == old for c in listing) else [*listing, new])
    except ValueError as e:
        return _connections(request, d.project, d.pk, error=str(e), text=request.POST.get("text"), edit=request.POST.get("old", ""))
    return redirect(f"{reverse('project_connections', args=[d.project_id])}?design={d.pk}&saved=1")


@require_POST
def connection_delete(request, pk):
    d = _built(pk)
    _save(d, [c for c in contracts.load(d) if c.name != request.POST.get("name")])
    return redirect(f"{reverse('project_connections', args=[d.project_id])}?design={d.pk}&saved=1")


@require_GET
def connections_file(request, pk):
    return HttpResponse(contracts.text_of(get_object_or_404(Design, pk=pk)) or contracts.as_text([]), content_type="application/yaml; charset=utf-8", headers={"Content-Disposition": "attachment; filename=connections.yaml"})


# ---------------------------------------------------------------- Connection types
EXAMPLE = """name: Flange with four bolts
purpose: Two machines are bolted together at a flange
sides: {drive: Drive, load: Driven machine}
quantities:
- {name: bolt_circle, label: Bolt circle, unit: mm, given_by: drive, op: "==", tolerance: 0.1}
- {name: torque, label: Torque, unit: Nm, given_by: load, op: ">="}
"""


@require_http_methods(["GET", "POST"])
def types(request):
    """All contracts, and a field for your own."""
    error, key, text = None, request.POST.get("key", ""), request.POST.get("text", EXAMPLE)
    if request.method == "POST":
        try:
            contracts.store_type(key, text)
            return redirect("connection_types")
        except ValueError as e:
            error = str(e)
    offers = assembly.offers()
    rows = [{"key": k, "t": t, "sides": [{"name": w, "designs": [d for d, _ in offers.get((k, s), [])]} for s, w in t.sides.items()], "quantities": [{"q": q, "giver": t.sides[q.given_by], "other": t.sides[t.other(q.given_by)], "op": contracts.SYMBOL[q.op]} for q in t.quantities]}
            for k, t in contracts.types().items()]
    return render(request, "combining/types.html", {"zone": "combinations", "rows": rows, "error": error, "key": key, "text": text}, status=400 if error else 200)
