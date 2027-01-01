import io
import json
import re
import zipfile

import markdown
import nh3
from django.db.models import ProtectedError
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.safestring import mark_safe
from django.utils.text import Truncator
from django.views.decorators.http import require_GET, require_POST

from ..ai import agents, conversation, costs, language_models
from ..design import changes, memos, overview, rebuild, specs, versions
from ..electronics import controls, software
from ..engine import execution, parts, postprocessing, toolbox
from ..pipeline import workflow
from ..spec import rulebook, specification
from ..models import Design, Project, Version, short_name
from ..wording import say, say_markdown

FILES = {"analysis.md": "text/markdown; charset=utf-8", "specification.md": "text/markdown; charset=utf-8", "production.json": "application/json", "hand.json": "application/json", "rules.json": "application/json", "laser.dxf": "image/vnd.dxf", "spec.json": "application/json", "model.py": "text/x-python; charset=utf-8",
           "measurement.json": "application/json", "model.step": "application/step", "model.stl": "model/stl",
           "drawing.dxf": "image/vnd.dxf", "drawing.pdf": "application/pdf", "drawing.png": "image/png", "bom.csv": "text/csv; charset=utf-8",
           "scene.json": "application/json", "scene.bin": "application/octet-stream",
           "circuit.json": "application/json", "schematic.svg": "image/svg+xml", "schematic.pdf": "application/pdf", "schematic.png": "image/png", "wiring.csv": "text/csv; charset=utf-8", "electrical_parts.csv": "text/csv; charset=utf-8",
           "software.zip": "application/zip", "software_test.json": "application/json"}
TYPES = {"dxf": "image/vnd.dxf", "pdf": "application/pdf", "png": "image/png", "json": "application/json", "step": "application/step"}
PART_FILE = re.compile(r"part_K\d\d\.step|drawing_(?:K\d\d|section|inner)\.(?:dxf|pdf|png)|flat_pattern_K\d\d(?:_laser\.dxf|\.(?:dxf|pdf|png))|laser_K\d\d\.dxf|cutting_plan\.(?:dxf|pdf|png)|memo_\d{1,2}\.png|(?:fem|mbs)_[a-z0-9_]+\.json")


def _num(w):
    """Three significant digits."""
    t = f"{w:.0f}" if abs(w) >= 100 else f"{w:.3g}"
    return (f"{w:.5f}".rstrip("0") if "e" in t else t)


SUFFIXES = {"max_deg": "largest angle in degrees", "finish_deg": "angle at the end in degrees", "max_mm": "largest travel in mm", "finish_mm": "travel at the end in mm",
            "amplitude_mm": "vibration amplitude in mm", "amplitude_deg": "vibration angle in degrees", "spring_force_n": "force through spring and damper in N",
            "spring_moment_nm": "moment through spring and damper in Nm", "bearing_force_n": "largest bearing force in N", "bearing_moment_nm": "largest bearing moment in Nm",
            "hinge_n": "Force per hinge in N", "mass_kg": "mass in kg"}


def _value_name(k):
    if k in VALUE_NAMES:
        return VALUE_NAMES[k]
    suffix_ = next((e for e in SUFFIXES if k.endswith("_" + e)), None)
    return f"{k[:-len(suffix_) - 1].replace('_', ' ').capitalize()}: {SUFFIXES[suffix_]}" if suffix_ else k.replace("_", " ")


def _category(name):
    if name in FILES:
        return FILES[name]
    return TYPES[name.rsplit(".", 1)[1]] if PART_FILE.fullmatch(name) else None
S = Version.Status
VALUE_NAMES = {"stress_mpa": "Highest equivalent stress in MPa", "stress_tip_mpa": "Numerical peak at support or load edge in MPa",
             "deformation_mm": "Largest deformation in mm", "safety": "Safety against yielding", "heat_flow_w": "Heat flow through the section in W",
             "t_outer_max_c": "Warmest point outside in °C", "t_inner_min_c": "Coldest point inside in °C", "t_inner_max_c": "Warmest point inside in °C", "kb": "Thermal bridging factor kb", "collision_mm3": "Interference along the travel in mm³"}


@require_POST
def new(request, pk):
    """New design in the project: the agent starts with stage 1."""
    from .project_views import designs_page
    p = get_object_or_404(Project, pk=pk)
    text = request.POST.get("description", "").strip()
    if len(text) < 10:
        return designs_page(request, p, 400, message="Please describe the design in at least one sentence.", entry=text)
    if not agents.key_present():
        return designs_page(request, p, 400, message=language_models.missing_key(), entry=text)
    base_design = Version.objects.filter(pk=request.POST.get("base_design") or 0, status__in=[S.DONE, S.DEVIATION]).first()
    if base_design and base_design != specs.ensure(base_design.design):
        return designs_page(request, p, 400, message=f"A new design can only build on the version in force of {base_design.design.title}.", entry=text)
    scope = request.POST.get("scope") if request.POST.get("scope") in Version.Scope.values else Version.Scope.AUTO
    b = Design.objects.create(project=p, title=Truncator(text).chars(60), description=text)
    v = workflow.create_version(b, text, release_needed="release" in request.POST, web_research="web_research" in request.POST, base_design=base_design, scope=scope)
    workflow.launch(v)
    return redirect("design", b.pk)


def _html(md):
    """Display the agent's Markdown. Mermaid blocks stay as code, the script draws them."""
    raw = markdown.markdown(say_markdown(md), extensions=["tables", "fenced_code", "sane_lists"])
    attr = {k: set(v) for k, v in nh3.ALLOWED_ATTRIBUTES.items()} | {"code": {"class"}, "th": {"style"}, "td": {"style"}}
    tidy = nh3.clean(raw, tags=nh3.ALLOWED_TAGS - {"img"}, attributes=attr, filter_style_properties={"text-align"})
    return mark_safe(tidy.replace("<table>", '<div class="datatable"><table>').replace("</table>", "</table></div>"))


def three_d(v, listing):
    """Colours and names of the parts for the 3D view. Adds the colour to the bill of materials."""
    colours = ["#7f97a3", "#a3b3bb", "#c9a36a", "#2f5d73", "#4f86a0", "#f0dfa8", "#3b3b3b", "#d2541b", "#7a9a5b", "#8d6fa8"]
    wish = {k["id"]: k for k in (v.data("spec.json") or {}).get("components") or []}
    for i, z in enumerate(listing):
        z["colour"] = wish.get(z["id"], {}).get("colour") or colours[i % len(colours)]
    # Parts that only appear at other dimensions also need a colour in the preview
    extra = [{"id": k["id"], "name": k["name"], "colour": k.get("colour") or colours[i % len(colours)]} for i, k in enumerate(wish.values()) if listing and k["id"] not in {z["id"] for z in listing}]
    return {z["id"]: {"colour": z["colour"], "name": z["name"], "clear": bool(wish.get(z["id"], {}).get("transparent"))} for z in [*listing, *extra]}


@require_GET
def design(request, pk):
    b = get_object_or_404(Design.objects.select_related("project"), pk=pk)
    versions = list(b.versions.all())
    nr = request.GET.get("v", "")
    v = next((x for x in versions if str(x.number) == nr), next((x for x in reversed(versions) if not x.for_order), versions[-1]))
    if rebuild.waiting(v):
        return redirect("original", v.pk)
    try:
        spec = specification.load(v.text("spec.json") or "null")
    except ValueError:
        spec = None
    measurement = v.data("measurement.json") if v.status in (S.DONE, S.DEVIATION, S.ERROR) else None
    latest = v.events.last()
    stage = {S.ANALYSIS: 1, S.WAITING: 1, S.RELEASE: 1, S.CODE: 2, S.MODEL: 3, S.DONE: 4, S.DEVIATION: 4}.get(
        v.status, latest.stage if latest else 1)
    if v.only_parameter and v.status == S.WAITING:
        stage = 3
    listing = measurement.get("bom") or [] if measurement and measurement.get("ok") else []
    sheets = [(k, n) for k, n in [("drawing", "Assembly" if listing else "Drawing"), ("drawing_inner", "Assembly, open"), ("drawing_section", "Detail section"), ("cutting_plan", "Cutting plan")]
                + [(f"{kind}_{z['id']}", f"{z['pos']} {z['name']}{addition}") for z in listing for kind, addition in (("drawing", ""), ("flat_pattern", ", blank"))]
                if v.has(k + ".png")]
    colours3d = three_d(v, listing)
    good = measurement if measurement and measurement.get("ok") else {}
    verifications = [{"file": f"{kind}_{x['name']}.json", "kind": kind, "title": x["title"], "assumption": x.get("assumption"), "mesh": x.get("mesh"),
                  "collisions": x.get("collisions"), "values": [(_value_name(k), _num(w)) for k, w in x["values"].items()]}
                 for kind in ("fem", "mbs") for x in good.get(kind) or []]
    sheet_metal = [{"id": k, "name": next((z["name"] for z in listing if z["id"] == k), k), "item_rows": len(z), "bad": [r for r in z if not r["ok"]]}
             for k, z in (good.get("sheet_metal") or {}).items()]
    return render(request, "studio/design.html", {
        "listing": listing, "sheets": sheets, "controls": controls.view(v),
        "colours3d": colours3d, "scene": v.has("scene.json"),
        "verifications": verifications, "sheet_metal": sheet_metal, "views": [{"file": n["file"], "kind": n["kind"], "title": n["title"]} for n in verifications if v.has(n["file"])],
        "change": changes.head(v) if v.change else None, "tools": toolbox.source(v.folder),
        "project": b.project, "tab": "versions", "row": overview.row(v), "specification": _html(v.text("specification.md")),
        "proposal": _proposal(v), "elsewhere": force if (force := specs.ensure(b)) and force != v else None,
        "memos": _notestate(v), "memos_at_most": memos.AT_MOST, "notable": specs.ensure(b) in (None, v) and not v.running and v.status in (S.DONE, S.DEVIATION) and v.has("model.py") and v.has("scene.json"),
        "origin": v.text("origin.txt").strip(), "b": b, "v": v, "versions": versions, "spec": spec, "measurement": measurement if measurement and measurement.get("ok") else None,
        "analysis": _html(specification.tables_insert_into(v.text("analysis.md"), spec) if spec else v.text("analysis.md")), "code": v.text("model.py"), "stage": stage,
        "utility_values": spec.utility_values() if spec else [], "key": agents.key_present(), "missing_key": language_models.missing_key(),
        "levels": _levels(good), "costs": costs.overview(v), "cost_total": costs.of_design(b), "acceptance": _acceptance(v),
        "stages": [(1, "Analysis", "Requirements with tests, variants, sizing"), (2, "Code", "from coarse to fine, then acceptance"),
                   (3, "Model", "STEP, DXF and measurement")],
        "restart_from": 3 if v.only_parameter else max(2, min(stage, 3)) if v.targeted else min(stage, 3) if v.has("spec.json") else 1,
        "step": v.has("model.step"), "stl": v.has("model.stl"), "dxf": v.has("drawing.dxf"), "png": v.has("drawing.png"),
        "original": rebuild.present(v), "hand": [postprocessing.short(a) for a in postprocessing.listing(v)], "manualdocuments": postprocessing.replaced_documents(v),
        "events": v.events.all(), "last_item_event": latest.pk if latest else 0,
    })


def _proposal(v):
    """Notes, a larger change or new code that is waiting to be accepted."""
    if not v.to_accept or v.running:
        return None
    built, stale = v.status in (S.DONE, S.DEVIATION), changes.stale(v)
    return {"built": built, "stale": stale, "again": stale and changes.can_repeat(v), "rows": changes.proposal_rows(v) if built else [],
            "violated": execution.violated(v.data("measurement.json") or {}) if built else []}


@require_POST
def proposal(request, pk, what):
    """Accept, discard or repeat a version that is not a change with documents of its own."""
    v = get_object_or_404(Version.objects.select_related("design__project", "predecessor"), pk=pk, change="")
    try:
        if what == "accept":
            changes.accept(v)
        elif what == "discard":
            changes.discard(v)
            v = changes.accepted(v.design) or v
        else:
            if not agents.key_present():
                raise ValueError(language_models.missing_key())
            v, stage = changes.repeat(v)
            workflow.launch(v, ab=stage)
    except ValueError as e:
        return HttpResponse(say(str(e)), status=400, content_type="text/plain; charset=utf-8")
    return _to_version(v)


def _notestate(v):
    """Notes of this version with picture and what really changed because of them."""
    d = v.data("memos.json")
    if not d:
        return None
    names = {k["id"]: k["name"] for folder in ("previous/spec.json", "spec.json") for k in (v.data(folder) or {}).get("components") or []}
    short = lambda ks: ", ".join(f"{k} {names.get(k, '')}".strip() or "Design" for k in ks)  # noqa: E731
    r = d.get("comparison")
    meant = {n["part"] for n in d["memos"]}
    return {"listing": [n | {"name": short([n["part"]]), "image": f"memo_{n['nr']}.png" if v.has(f"memo_{n['nr']}.png") else ""} for n in d["memos"]],
            "equal": r["equal"] if r else None, "item_rows": [(was, short(ks)) for was, ks in (
                ("Changed", r["changed"]), ("Changed along with them, without a note of their own", [k for k in r["changed"] if k not in meant]), ("New", r["new"]), ("Removed", r["removed"])) if ks] if r else []}


def _levels(measurement):
    """Check rows by the levels of the V-model. Older specifications know no levels and stay one list."""
    item_rows = measurement.get("checks") or []
    for p in item_rows:
        p["test_name"] = specification.METHODS.get(p.get("method"), "")
    if not any(p.get("level") for p in item_rows):
        return [("", item_rows)] if item_rows else []
    return [(title, z) for title, level in (("Whole system", "System"), ("Subassemblies", "Subassembly"), ("Individual parts", "Part"))
            if (z := [p for p in item_rows if p.get("level", "System") == level])]


def _acceptance(v):
    """Last review round with everything left open. None if this model was not accepted."""
    a = v.data("acceptance.json")
    if not a:
        return None
    rank = {"critical": 0, "significant": 1, "Note": 2}
    return {"start": a.get("start", ""), "rounds": len(a["rounds"]), "flaws": [len(r["pending"]) for r in a["rounds"]],
            "defects": sorted(a["rounds"][-1]["defects"], key=lambda b: rank.get(b["severity"], 3))}


@require_GET
def state(request, pk):
    """New log lines for HTMX. If the status changes, the page reloads."""
    v = get_object_or_404(Version, pk=pk)
    to = request.GET.get("to", "0")
    events = list(v.events.filter(pk__gt=int(to) if to.isdecimal() else 0))
    reply = render(request, "studio/_events.html", {"v": v, "events": events, "to": events[-1].pk if events else to, "onwards": True})
    if v.status != request.GET.get("status"):
        reply["HX-Refresh"] = "true"
    return reply


def _to_version(v):
    if changes.is_open(v):   # everything about an open change happens on its own page
        return redirect("change_page", v.pk)
    return redirect(f"/design/{v.design_id}/?v={v.number}")


@require_POST
def change(request, pk):
    b = get_object_or_404(Design, pk=pk)
    basis = get_object_or_404(b.versions, number=request.POST.get("basis") or 0)
    if "memos" in request.POST:
        return _memos(request, b, basis)
    text = request.POST.get("change_text", "").strip()
    if not text or not agents.key_present() or not basis.has("model.py"):
        return _to_version(basis)
    try:
        v = changes.propose(b, basis, text, release_needed="release" in request.POST, web_research=basis.web_research)
    except ValueError as e:
        return HttpResponse(say(str(e)), status=400, content_type="text/plain; charset=utf-8")
    workflow.launch(v)
    return _to_version(v)


def _memos(request, b, basis):
    """Notes on the model: stage 1 is skipped, the agent only changes the parts concerned."""
    spec = basis.data("spec.json")
    try:
        if not spec or not basis.has("model.py") or basis.status not in (S.DONE, S.DEVIATION):
            raise ValueError("Notes need a version with a finished model.")
        if not agents.key_present():
            raise ValueError(language_models.missing_key())
        listing = memos.lies(request.POST["memos"], spec)
        v = changes.propose(b, basis, "Notes on the model:\n" + memos.as_text(listing, spec), targeted=True, web_research=basis.web_research)
    except ValueError as e:
        return HttpResponse(say(str(e)), status=400, content_type="text/plain; charset=utf-8")
    memos.keep(v, listing)
    workflow.launch(v, ab=2)
    return _to_version(v)


@require_POST
def parameter(request, pk):
    """New dimensions without a language model: same code, only stage 3."""
    basis = get_object_or_404(Version, pk=pk)
    data = basis.data("spec.json")
    if not data or not basis.has("model.py"):
        return _to_version(basis)
    try:
        res = rulebook.new_dimensions(basis, request.POST, "customer" in request.POST)
        new_spec, swapped = (res.spec, []) if "customer" in request.POST else parts.swap_article(res.spec, request.POST, parts.all_items(basis.design.project))
    except ValueError as e:
        return HttpResponse(say("Invalid parameters:\n" + specification.error_text(e)), status=400, content_type="text/plain; charset=utf-8")
    if res.unchanged and not swapped:
        return _to_version(basis)
    was = [] if res.unchanged else [res.instruction()]
    was += ["Components: " + ", ".join(f"{k} {a} → {w}" for k, a, w in swapped)] if swapped else []
    v = workflow.create_version(basis.design, ". ".join(was), basis, only_parameter=True)
    parts.supplement(basis.design.project, new_spec, v.folder)
    (v.folder / "spec.json").write_text(json.dumps(new_spec, ensure_ascii=False, indent=2), encoding="utf-8")
    rulebook.write(v.folder, res.rules, res.wish)
    workflow.launch(v, ab=3)
    if "customer" in request.POST:   # Customers stay in their view
        return redirect(f"/design/{v.design_id}/configurator?version={v.number}")
    return _to_version(v)


@require_POST
def release_version(request, pk):
    v = get_object_or_404(Version, pk=pk)
    if v.change:   # is checked and merged first, see change_views.change_release
        return redirect("change_page", pk)
    # Conditional update so that a double click does not start two runs
    if agents.key_present() and Version.objects.filter(pk=pk, status=S.RELEASE).update(status=S.WAITING):
        workflow.launch(v, ab=2 if v.has("spec.json") else 1)
    return _to_version(v)


@require_POST
def retry(request, pk):
    v = get_object_or_404(Version, pk=pk)
    ab = request.POST.get("ab")
    if ab not in ("1", "2", "3") or (ab != "3" and not agents.key_present()):
        return _to_version(v)
    if Version.objects.filter(pk=pk, status__in=[S.ERROR, S.STOPPED]).update(status=S.WAITING):
        if ab == "1" and v.targeted:   # the notes need a new analysis after all
            conversation.forget(v)
            Version.objects.filter(pk=pk).update(targeted=False)
        workflow.launch(v, ab=int(ab))
    return _to_version(v)


@require_POST
def stop(request, pk):
    Version.objects.filter(pk=pk, status__in=Version.ACTIVE_RUN).update(stop=True)
    return _to_version(get_object_or_404(Version, pk=pk))


@require_POST
def delete(request, pk):
    b = get_object_or_404(Design, pk=pk)
    project = b.project_id
    try:
        versions.discard(b)
    except ProtectedError:
        return HttpResponse(say("There are orders for this design. It therefore cannot be deleted."), status=409, content_type="text/plain; charset=utf-8")
    return redirect("project_designs", project)


def _file_name(v, name):
    return f"{short_name(v.design.title) or 'design'}_v{v.number}_{name}"


@require_GET
def file(request, pk, name):
    v = get_object_or_404(Version, pk=pk)
    category = _category(name)
    if not category or not v.has(name):
        raise Http404
    return FileResponse(open(v.folder / name, "rb"), content_type=category, filename=_file_name(v, name),
                        as_attachment="download" in request.GET)


@require_GET
def package(request, pk):
    v = get_object_or_404(Version, pk=pk)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(v.folder.glob("*")):
            if path.is_file() and _category(path.name) and path.name != "software.zip":
                z.write(path, path.name)
        for path in software.files(v.folder):
            z.write(path, path.relative_to(v.folder).as_posix())
        for t in toolbox.listing(v.folder):   # model.py imports them
            z.write(t.path, f"tools/{t.path.name}")
        for d in sorted((v.folder / "blocks").glob("*.py")):
            z.write(d, f"blocks/{d.name}")
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename=_file_name(v, "package.zip"))
