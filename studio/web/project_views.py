"""Pages around the project: configurator, knowledge base, machine park, production. HTMX swaps the fragments."""
import io
import json
import shutil
import zipfile
from datetime import date, datetime, timezone

import yaml
from django.conf import settings
from django.db.models import ProtectedError, RestrictedError
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .. import storage
from ..ai import agents, language_models
from ..combining import attached
from ..combining import views as combining
from ..design import changes, knowledge, overview, specs
from ..engine import execution, parts, postprocessing, preview
from ..orders import publishing
from ..pipeline import workflow
from ..production import production
from ..spec import configurator, rule_overview, rulebook, specification
from ..models import WorkStep, Order, Design, Project, Version
from ..spec.specification import PROCESS
from ..wording import say
from ..design.overview import three_d
from .views import _html

PLAIN_TEXT = "text/plain; charset=utf-8"


# ---------------------------------------------------------------- Projects
@require_GET
def start(request):
    return _start_page(request)


def _start_page(request, status=200, **extra):
    return render(request, "studio/start.html", {"projects": [{"p": p, "designs": overview.designs(p)} for p in Project.objects.all()]} | extra, status=status)


@require_GET
def configurators(request):
    """Every configurator of every project in one place."""
    return render(request, "studio/configurators.html", {"zone": "configurators", "configurators": overview.configurators()})


@require_POST
def project_new(request):
    name = request.POST.get("name", "").strip()
    if len(name) < 2:
        return _start_page(request, 400, message="The project needs a name.")
    basis = Project.objects.filter(pk=request.POST.get("basis") or 0).first()
    p = Project.create_new(name, request.POST.get("description", "").strip(), basis=basis)
    if basis:
        knowledge.copy_in_project(basis, p)
    return redirect("project_designs", p.pk)


@require_POST
def project_delete(request, pk):
    try:
        get_object_or_404(Project, pk=pk).discard()
    except (ProtectedError, RestrictedError):
        return HttpResponse(say("This project contains orders or is part of a combination. It therefore cannot be deleted."), status=409, content_type=PLAIN_TEXT)
    return redirect("start")


@require_GET
def project_backup(request, pk):
    """The whole project folder as ZIP, without intermediate states of the preview."""
    p = get_object_or_404(Project, pk=pk)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for d in sorted(p.folder.rglob("*")):
            rel = d.relative_to(p.folder)
            if d.is_file() and not {"preview", "__pycache__"} & set(rel.parts) and not any(x.endswith("_conversations") for x in rel.parts):
                if d.name == storage.LIST:   # what lies in the store goes to its place
                    for name in storage.stored(d.parent):
                        if not (d.parent / name).exists():
                            z.writestr(f"{p.short_code}/{rel.parent.as_posix()}/{name}", storage.read(d.parent, name))
                else:
                    z.write(d, f"{p.short_code}/{rel}")
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename=f"{p.short_code}.zip")


@require_GET
def project(request, pk):
    """A loaded project shows the configurator straight away. Without a finished model it goes to the designs."""
    p = get_object_or_404(Project, pk=pk)
    done = [(b, v) for b in p.designs.all() if (v := b.built)]
    if not done:
        return redirect("project_designs", pk)
    b, v = next((x for x in done if str(x[0].pk) == request.GET.get("design")), done[0])
    if not changes.open_origin(v):   # a variant of an older specification does not hide the one in force
        v = changes.accepted(b) or v
    if (nr := request.GET.get("v", "")).isdecimal():
        v = b.versions.filter(number=nr, status__in=[Version.Status.DONE, Version.Status.DEVIATION]).first() or v
    elif (c := attached.of(b)) and not changes.open_origin(v) and not {"alone", "wish"} & set(request.GET):
        return combining.home(request, c)
    return _configurator(request, v, {"project": p, "tab": "configurator", "done": done, "wish": request.GET.get("wish", "")[:2000]})


def configurator_page(request, b, **extra):
    """The configurator of a design again, with what could not be saved."""
    if not (v := b.built):
        raise Http404
    return _configurator(request, v, {"project": b.project, "tab": "configurator", "done": [(x, x.built) for x in b.project.designs.all() if x.built]} | extra, 400)


@require_GET
def customer_view(request, pk):
    b = get_object_or_404(Design, pk=pk)
    # Customers only get what has been accepted
    if newest := b.publications.filter(closed=False).first():
        return redirect("published", newest.key)
    v = changes.accepted(b)
    if not v:
        raise Http404
    return _configurator(request, v, {"customer": True, "project": b.project, "adopted": nr if (nr := request.GET.get("version", "")).isdecimal() else None})


def _configurator(request, v, context, status=200):
    spec, m = rulebook.with_wish(v), v.data("measurement.json")
    error = res = rule_error = None
    try:
        k = configurator.load(v.design, spec)
    except ValueError as e:
        k, error = configurator.from_specification(spec), str(e)
    try:
        res = None if error else rulebook.new_dimensions(v, {})
    except ValueError as e:
        rule_error = str(e)
    listing, groups = m.get("bom") or [], configurator.view(k, spec, only_visible="customer" in context)
    notes = {h["name"]: h for h in rulebook.field_notes(res, [f for g in groups for f in g["fields"]], "customer" in context, {} if error else rulebook.choices(v, {}, "customer" in context, k))}
    for f in (f for g in groups for f in g["fields"]):
        f["rule"] = notes[f["name"]]
    if "customer" not in context:
        origin = changes.open_origin(v)
        context |= {"origin": origin, "origin_title": changes.title(origin) if origin else "", "origin_url": changes.url(origin) if origin else "", "open_changes": changes.listing(v.design.project, v.design)["open"],
                    "key_present": agents.key_present(), "rule_key": agents.key_present(language_models.Task.PARTS), "accepted": "accepted" in request.GET, "slots": attached.slots(v.design, attached.of(v.design)), "published": (out := overview.published(v.design)), "news": publishing.news(out[0], v) if out else [], "next_publication": out[0].number + 1 if out else 1}
    return render(request, "studio/configurator.html", {
        "b": v.design, "v": v, "row": overview.row(v), "next_number": v.design.versions.last().number + 1, "title": k.title, "groups": groups, "presets": [x for x in k.presets if not x.article or "customer" not in context],
        "in_force": res.in_force if res else [], "rule_error": rule_error, "new_ruled": bool(res and res.new_ruled),
        "inventor": [a["part"] or "the design" for a in postprocessing.listing(v) if a["kind"] == "file"],
        "standard": {p["name"]: p["value"] for p in spec["parameter"]}, "colours3d": three_d(v, listing), "listing": listing, "yaml_error": error,
        "swappable": [] if "customer" in context else parts.swappable(spec, parts.all_items(v.design.project)),
        "state": {"done": True, "measurement": m}, "basis": m["metrics"], "deviations": _deviations(m)} | context, status=status)


def _deviations(m):
    return [p for p in m["checks"] if p["status"] in ("violated", "missing")] if m else []


@require_POST
def preview_start_run(request, pk):
    return start_preview(request, get_object_or_404(Version, pk=pk), "customer" in request.POST)


def start_preview(request, v, customer, k=None, rules=None, hand=None):
    """k and rules come from a published configurator, otherwise today's apply."""
    spec = v.data("spec.json")
    if not spec or not v.has("model.py"):
        raise Http404
    try:
        res = rulebook.new_dimensions(v, request.POST, customer, k, rules)
        new, swapped = (res.spec, []) if customer else parts.swap_article(res.spec, request.POST, parts.all_items(v.design.project))
    except ValueError as e:
        return _with_rules(request, v, render(request, "studio/_preview.html", {"v": v, "entry_error": str(e)}), None, customer, k, rules)
    if res.unchanged and not swapped and not hand:   # back to the initial state, whose model already exists
        m = v.data("measurement.json")
        r = render(request, "studio/_preview.html", {"v": v, "state": {"done": True, "measurement": m}, "basis": m["metrics"], "deviations": _deviations(m), "customer": customer})
        r["HX-Trigger"] = json.dumps({"model": {"basis": f"/version/{v.pk}/file/"}})
        return _with_rules(request, v, r, res, customer, k, rules)
    return _with_rules(request, v, _preview(request, v, preview.launch(v, new, [*postprocessing.listing(v), *hand] if hand else None, rules=res.rules), False, customer), res, customer, k, rules)


def _with_rules(request, v, reply, res, customer, k, rules=None):
    """Attaches to the preview what the rulebook changes in the fields. HTMX swaps these places along the way (hx-swap-oob)."""
    spec = v.data("spec.json")
    fields = [f for g in configurator.view(k or configurator.load(v.design, spec), spec, only_visible=customer) for f in g["fields"]] if request.headers.get("HX-Request") else []
    if fields:
        reply.write(render(request, "studio/_rules.html", {"in_force": res.in_force if res else [], "customer": customer, "project": v.design.project, "swap": True,
                                                              "fields": rulebook.field_notes(res, fields, customer, rulebook.choices(v, request.POST, customer, k, rules))}).content)
    return reply


@require_GET
def preview_state(request, pk, key):
    return _preview(request, get_object_or_404(Version, pk=pk), key, "image" in request.GET, "customer" in request.GET)


def _preview(request, v, key, image_shown, customer):
    s = preview.state(v, key)
    old = v.data("measurement.json")["metrics"]
    # The preview builds the shape only. Circuit and software are checked again by the complete build, here they would only look missing
    deviations = [p for p in _deviations(s["measurement"]) if p.get("method") not in specification.CONTROL_METHODS]
    r = render(request, "studio/_preview.html", {"v": v, "key": key, "state": s, "basis": old, "deviations": deviations, "customer": customer})
    if s["image"] and not image_shown:
        r["HX-Trigger"] = json.dumps({"model": {"basis": f"/version/{v.pk}/preview/{key}/"}})
    return r


@require_GET
def preview_file(request, pk, key, name):
    v = get_object_or_404(Version, pk=pk)
    category = {"scene.json": "application/json", "scene.bin": "application/octet-stream"}.get(name)
    d = preview.folder(v, key) / name
    if not category or not d.exists():
        raise Http404
    return FileResponse(open(d, "rb"), content_type=category)


@require_GET
def stretch(request, pk):
    """How the parts move with the dimensions, for the picture while a slider is pulled. Not there yet is no error."""
    d = preview.stretch(get_object_or_404(Version, pk=pk))
    return JsonResponse(d or {"steps": {}})


def _wish_parts(v, k):
    """Made parts with what users may do to them. Purchased parts stay as they are."""
    own = {w.part: w for w in k.wishes}
    listing = [(z["id"], z["name"]) for z in (v.data("measurement.json") or {}).get("bom") or [] if z["kind"] != "Purchased part"]
    return [{"id": n, "name": name, "w": own.get(n)} for n, name in (listing or [("", v.design.title)])]


@require_http_methods(["GET", "POST"])
def configurator_file(request, pk):
    """The configurator as YAML for tailoring."""
    b = get_object_or_404(Design, pk=pk)
    if not (v := b.built):
        raise Http404
    spec, message, error = v.data("spec.json"), None, None
    d = configurator.file(b)
    text = d.read_text(encoding="utf-8") if d.exists() else configurator.as_text(configurator.from_specification(spec))
    if request.method == "POST":
        try:
            text = configurator.as_text(configurator.from_form(configurator.load(b, spec), request.POST)) if "form" in request.POST else request.POST.get("text", "").replace("\r\n", "\n")
            configurator.lies(text)
            d.write_text(text, encoding="utf-8")
            message = "Saved."
        except ValueError as e:
            error = str(e)
    try:
        k = configurator.load(b, spec)
        groups = configurator.view(k, spec)
        own = {f.parameter: f for g in k.groups for f in g.fields}
        for g in groups:
            for f in g["fields"]:
                f["choice"] = "; ".join(f"{x:g}" for x in own[f["name"]].selection or [])
    except ValueError as e:
        k, groups, error = None, [], error or str(e)
    context = {"b": b, "v": v, "project": b.project, "tab": "configurator", "text": text, "message": message, "error": error, "k": k, "groups": groups, "parts": _wish_parts(v, k) if k else []}
    return render(request, "studio/_message.html" if request.headers.get("HX-Request") else "studio/configurator_file.html", context)


@require_POST
def preset(request, pk):
    """Remembers the current slider values under a name in configurator.yaml."""
    v = get_object_or_404(Version, pk=pk)
    spec, name = rulebook.with_wish(v), request.POST.get("preset", "").strip()
    try:
        k = configurator.load(v.design, spec)
        new, _ = configurator.adopt(spec, request.POST, k)
        article = {comp: nr for comp, _, nr in parts.swap_article(spec, request.POST, parts.all_items(v.design.project))[1]}
        if not name:
            raise ValueError("The preset needs a name.")
        fields = {f.parameter for g in k.groups for f in g.fields}
        k.presets = [x for x in k.presets if x.name != name] + [configurator.Preset(name=name[:60], values={p["name"]: p["value"] for p in new["parameter"] if p["name"] in fields}, article=article)]
    except ValueError as e:
        return render(request, "studio/_presets.html", {"v": v, "presets": [], "error": str(e)})
    configurator.file(v.design).write_text(configurator.as_text(k), encoding="utf-8")
    return render(request, "studio/_presets.html", {"v": v, "presets": k.presets, "standard": {p["name"]: p["value"] for p in spec["parameter"]}})


# ---------------------------------------------------------------- Designs
def designs_page(request, p, status=200, **extra):
    done = [(b, v) for b in Design.objects.select_related("project") if (v := specs.ensure(b))]
    preselection = next((v.pk for b, v in done if b.project_id == p.basis_id), None) if p.basis_id and not p.designs.exists() else None
    return render(request, "studio/designs.html", {"done": done, "base_design": preselection, "scopes": Version.Scope.choices, "project": p, "tab": "designs", "designs": overview.designs(p), "recent": overview.recent(p), "successors": Project.objects.filter(basis=p),
                                                    "key": agents.key_present(), "missing_key": language_models.missing_key(), "isolated": all(execution.isolation().values()),
                                                    "knowledge": len(knowledge.listing(p))} | extra, status=status)


@require_GET
def project_designs(request, pk):
    return designs_page(request, get_object_or_404(Project, pk=pk))


@require_GET
def project_versions(request, pk):
    """Every version of every design, newest first, with where it came from and what counts."""
    p = get_object_or_404(Project, pk=pk)
    return render(request, "studio/versions.html", {"project": p, "tab": "versions", "designs": overview.designs(p)})


# ---------------------------------------------------------------- Knowledge
@require_GET
def project_knowledge(request, pk):
    p = get_object_or_404(Project, pk=pk)
    files = knowledge.listing(p)
    for d in files:
        d["changed"] = datetime.fromtimestamp(d["changed"], timezone.utc)
    context = {"project": p, "tab": "knowledge", "files": files, "specifications": knowledge.specifications(p), "folder": p.folder / "knowledge"}
    if name := request.GET.get("file"):
        try:
            d = knowledge.path(p, name)
            text = d.read_text(encoding="utf-8")
        except (ValueError, OSError):
            raise Http404 from None
        context |= {"pending": name, "text": text, "html": _html(text) if d.suffix == ".md" else None}
    elif (nr := request.GET.get("design", "")).isdecimal():
        b, v = next(((b, v) for b, v in context["specifications"] if b.pk == int(nr)), (None, None))
        if not b:
            raise Http404
        context |= {"specif": b, "specif_v": v, "html": _html(v.text("specification.md"))}
    elif "new" in request.GET or not (files or context["specifications"]):
        context["new"] = True
    return render(request, "studio/knowledge.html", context)


@require_POST
def knowledge_store(request, pk):
    p = get_object_or_404(Project, pk=pk)
    try:
        if f := request.FILES.get("upload"):
            if f.size > knowledge.MAX_BYTES:
                raise ValueError("The file is larger than 1 MB.")
            stem_, _, suffix_ = f.name.rpartition(".")
            name = knowledge.file_name(stem_, "." + suffix_.lower())
            text = f.read().decode("utf-8")
        else:
            name = request.POST.get("name") or knowledge.file_name(request.POST.get("title", ""))
            text = request.POST.get("text", "").replace("\r\n", "\n")
        dest = knowledge.path(p, name)
        if dest.exists() and "name" not in request.POST:
            raise ValueError(f"{name} already exists. Please choose another title or edit the existing file.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
    except UnicodeDecodeError:
        return HttpResponse(say("Only UTF-8 text files (.md, .txt, .csv, .yaml). The agent cannot read PDF here."), status=400, content_type=PLAIN_TEXT)
    except ValueError as e:
        return HttpResponse(say(str(e)), status=400, content_type=PLAIN_TEXT)
    site = f"/project/{pk}/knowledge?file={name}"
    if request.headers.get("HX-Request"):
        r = HttpResponse()
        r["HX-Redirect"] = site
        return r
    return redirect(site)


@require_POST
def knowledge_delete(request, pk):
    p = get_object_or_404(Project, pk=pk)
    try:
        knowledge.path(p, request.POST.get("name", "")).unlink(missing_ok=True)
    except ValueError as e:
        return HttpResponse(say(str(e)), status=400, content_type=PLAIN_TEXT)
    return redirect("project_knowledge", pk)


# ---------------------------------------------------------------- Rulebook
@require_GET
def project_rulebook(request, pk):
    p = get_object_or_404(Project, pk=pk)
    return _rulebook_page(request, p, request.GET.get("rule"), "new" in request.GET)


def _rulebook_page(request, p, pending=None, new=False, status=200, **extra):
    meaning, book, error = rulebook.sizes(p), rulebook.Rulebook(), None
    try:
        book = rulebook.load(p)
    except ValueError as e:
        error = str(e)
    rule = extra.pop("rule", None) or next((r for r in book.rules if r.id == pending), None)
    if pending and not rule:
        raise Http404
    report = rule_overview.check(p, book, meaning)
    problems = report.by_rule()
    d = rulebook.file(p)
    empty = [{"quantity": "", "op": "", "value": ""}]
    item_rows = lambda kind: ((rule.model_dump()[kind] if hasattr(rule, "model_dump") else rule[kind]) if rule else []) + empty * 2  # noqa: E731
    r = (rule.model_dump() if hasattr(rule, "model_dump") else rule) or {}
    then = [*r.get("then", ()), *({"quantity": n, "op": rulebook.HIDDEN, "value": ""} for n in r.get("hide", ()))]
    return render(request, "studio/rulebook.html", {
        "project": p, "tab": "rulebook", "pending": pending, "new": new, "r": rule, "sizes": meaning, "book_error": error, "file": d,
        "rules": [{"r": r, "when": [rulebook.readable(x.model_dump(), meaning) for x in r.when], "then": rulebook.consequences(r.model_dump(), meaning), "problems": problems.get(r.id, [])} for r in book.rules],
        "tree": rule_overview.tree([r.model_dump() for r in book.rules], meaning, report.applying, problems), "report": report, "as_table": request.GET.get("view") == "table",
        "assumptions": sum(r.assumption and r.active for r in book.rules), "designs": p.designs.all(), "when": item_rows("when"), "then": then + empty * 2, "key_present": agents.key_present(language_models.Task.PARTS), "when_op": rulebook.WORDS.items(),
        "then_op": [*rulebook.FOLLOW_WORDS.items(), (rulebook.HIDDEN, "is not shown")], "text": d.read_text(encoding="utf-8") if d.exists() else rulebook.as_text(book)} | extra, status=status)


@require_POST
def rule_store(request, pk):
    p = get_object_or_404(Project, pk=pk)
    try:
        book = rulebook.load(p)
        number = request.POST.get("id") or book.following()
        try:
            new = rulebook.from_form(request.POST, number)
        except ValueError as e:   # Keep the inputs
            return _rulebook_page(request, p, request.POST.get("id") or None, True, 400, error=str(e), rule=rulebook.raw(request.POST, number))
        old = [r.id for r in book.rules]
        book.rules = [new if r.id == number else r for r in book.rules] + ([] if number in old else [new])
        rulebook.save(p, book)
    except ValueError as e:
        return _rulebook_page(request, p, status=400, error=str(e))
    return redirect(f"{reverse('project_rulebook', args=[pk])}#{number}")


@require_POST
def rule_try(request, pk):
    """What the rule in the form would do. Saves nothing."""
    p = get_object_or_404(Project, pk=pk)
    try:
        number = request.POST.get("id") or rulebook.load(p).following()
        return render(request, "studio/_rule_trial.html", {"trial": rulebook.trial(p, rulebook.from_form(request.POST, number))})
    except ValueError as e:
        return render(request, "studio/_rule_trial.html", {"trial_error": str(e)})


@require_POST
def rule_suggest(request, pk):
    """A sentence fills in the form. Only the user saves the rule."""
    p, text = get_object_or_404(Project, pk=pk), request.POST.get("text", "").strip()[:1000]
    try:
        book = rulebook.load(p)
        if not agents.key_present(language_models.Task.PARTS):
            raise ValueError("Without an API key only the form works.")
        if len(text) < 5:
            raise ValueError("Please write the rule in one sentence.")
        a = agents.rule_suggestion(p, text)
        if not a.possible:
            return _rulebook_page(request, p, sentence=text, understood=a.understood, impossible=True)
        rule = a.entry(book.following())
        trial = rulebook.trial(p, rulebook.Rule(**rule))
    except ValueError as e:
        return _rulebook_page(request, p, status=400, error=str(e), sentence=text)
    except Exception as e:   # login, limit, network: show in words
        return _rulebook_page(request, p, status=502, error=workflow._message(e), sentence=text)
    return _rulebook_page(request, p, None, True, rule=rule, sentence=text, understood=a.understood, trial=trial)


@require_POST
def rule_delete(request, pk):
    p = get_object_or_404(Project, pk=pk)
    try:
        book = rulebook.load(p)
    except ValueError as e:
        return _rulebook_page(request, p, status=400, error=str(e))
    book.rules = [r for r in book.rules if r.id != request.POST.get("id")]
    rulebook.save(p, book)
    return redirect("project_rulebook", pk)


@require_POST
def rulebook_file(request, pk):
    """The whole rulebook as YAML."""
    p, text = get_object_or_404(Project, pk=pk), request.POST.get("text", "").replace("\r\n", "\n")
    try:
        rulebook.lies(text)
    except ValueError as e:
        return _rulebook_page(request, p, status=400, yaml_error=str(e), text=text)
    rulebook.file(p).write_text(text, encoding="utf-8")
    return redirect("project_rulebook", pk)


# ---------------------------------------------------------------- Parts library
@require_GET
def project_parts(request, pk):
    p = get_object_or_404(Project, pk=pk)
    pending = None
    if (nr := request.GET.get("part")) and not (pending := parts.find(p, nr)):
        raise Http404
    return _parts_page(request, p, pending, "new" in request.GET)


def _parts_page(request, p, pending=None, new=False, status=200, **extra):
    all_items = list(parts.all_items(p).values())
    in_use = parts.usage(p)
    for t in all_items:
        t.in_use = in_use.get(t.number, [])
    return render(request, "studio/parts.html", {
        "project": p, "tab": "parts", "parts": all_items, "pending": pending, "new": new or not (all_items or pending), "in_use": in_use.get(pending.number, []) if pending else [],
        "a": pending.a if pending else None, "process": PROCESS.items(), "key": agents.key_present(language_models.Task.PARTS), "folder": parts.basis(p),
        "text": pending.text if pending else "", "memos": _html(pending.text) if pending else "", "data_text": parts.data_text(pending.a.data) if pending else "", "colours3d": {}} | extra, status=status)


@require_POST
def part_store(request, pk):
    p = get_object_or_404(Project, pk=pk)
    old = parts.find(p, request.POST["so_far"]) if request.POST.get("so_far") else None
    try:
        guideline, text = None, request.POST.get("text", "").replace("\r\n", "\n")
        if md := request.FILES.get("md"):
            guideline, free_text = parts.lies_md(md.read(200_000).decode("utf-8"))
            text = text or free_text
        a = parts.from_form(request.POST, guideline)
        if old and a.article_number != old.number:
            raise ValueError("The article number cannot be changed later. Create a new part for that.")
        if not old and parts.find(p, a.article_number):
            raise ValueError(f"Article {a.article_number} already exists.")
        step = request.FILES.get("step")
        if step and step.size > parts.MAX_BYTES:
            raise ValueError("The STEP file is larger than 60 MB.")
        t = parts.save(p, a, text, step.read() if step else None)
    except (ValueError, yaml.YAMLError) as e:
        message = "The Markdown file must be UTF-8." if isinstance(e, UnicodeDecodeError) else str(e)
        entry = request.POST.dict() | {"processing": request.POST.getlist("processing")}
        return _parts_page(request, p, old, not old, 400, error=message, a=entry, text=entry.get("text", ""), data_text=entry.get("data", ""))
    return redirect(f"/project/{pk}/parts?part={t.number}")


@require_POST
def part_suggestion(request, pk):
    """The agent pre-fills the fields, only the user saves them."""
    p = get_object_or_404(Project, pk=pk)
    entry = request.POST.dict() | {"processing": request.POST.getlist("processing")}
    context = {"a": entry, "process": PROCESS.items(), "key": agents.key_present(language_models.Task.PARTS), "pending": entry.get("so_far"), "text": entry.get("text", ""), "data_text": entry.get("data", "")}
    try:
        if not context["key"]:
            raise ValueError("Without an API key the agent cannot suggest anything.")
        geometry, name = None, entry.get("so_far", "")
        if step := request.FILES.get("step"):
            name = step.name
            with parts.surveying(step.read(parts.MAX_BYTES + 1), "part") as probe:
                geometry = json.loads((probe / "geometry.json").read_text(encoding="utf-8"))
        elif t := parts.find(p, name) if name else None:
            geometry = t.geometry
        known = {k: w for k, w in entry.items() if w and k in parts.Details.model_fields}
        keywords = f"{entry.get('keywords', '')}\n{json.dumps(known, ensure_ascii=False) if known else ''}".strip()
        if not geometry and not keywords:
            raise ValueError("The agent needs a STEP file or a few keywords.")
        suggestion = agents.part_suggestion(p, name, geometry, keywords).model_dump()
        context["uncertain"] = suggestion.pop("uncertain")
        context["data_text"] = context["data_text"].strip() or parts.data_text({d["name"]: d["value"] for d in suggestion.pop("data")})
        # Whatever is already entered stays
        context |= {"a": suggestion | known | {"article_number": entry.get("article_number", "")}, "suggested": True}
    except ValueError as e:
        context["error"] = str(e)
    except Exception as e:   # Login, limit, network: show in words
        context["error"] = workflow._message(e)
    return render(request, "studio/_part_fields.html", context)


@require_POST
def part_delete(request, pk):
    p = get_object_or_404(Project, pk=pk)
    if not (t := parts.find(p, request.POST.get("number", ""))):
        raise Http404
    if wo := parts.usage(p).get(t.number):
        return _parts_page(request, p, t, status=409, error="This part is still used in " + ", ".join(f"{b.title} ({k})" for b, k in wo) + ".")
    shutil.rmtree(t.folder)
    return redirect("project_parts", pk)


@require_GET
def part_file(request, pk, number, name):
    t = parts.find(get_object_or_404(Project, pk=pk), number)
    category = {"model.step": "application/step", "scene.json": "application/json", "scene.bin": "application/octet-stream", "part.md": "text/markdown; charset=utf-8"}.get(name)
    if not t or not category or not (t.folder / name).exists():
        raise Http404
    return FileResponse(open(t.folder / name, "rb"), content_type=category, filename=f"{number}.{name.rsplit('.', 1)[1]}", as_attachment="download" in request.GET)


# ---------------------------------------------------------------- Manual editing
DONE = (Version.Status.DONE, Version.Status.DEVIATION)


def _finished_version(pk):
    v = get_object_or_404(Version.objects.select_related("design__project"), pk=pk)
    if v.status not in DONE:
        raise Http404
    return v


@require_GET
def touch_up(request, pk):
    return _manual_page(request, _finished_version(pk))


def _manual_page(request, v, status=200, **extra):
    m = v.data("measurement.json")
    listing = m.get("bom") or []
    documents = [{"name": n, "replaced": postprocessing.replaced_documents(v).get(n)} for n in postprocessing.replaceable(v)]
    return render(request, "studio/touch_up.html", {
        "project": v.design.project, "tab": "versions", "b": v.design, "v": v, "listing": listing, "colours3d": three_d(v, listing), "hand": postprocessing.listing(v),
        "made_parts": [z for z in listing if v.has(f"part_{z['id']}.step")], "documents": documents, "state": {"done": True, "measurement": m}, "basis": m["metrics"],
        "deviations": _deviations(m)} | extra, status=status)


@require_POST
def manual_preview(request, pk):
    v = _finished_version(pk)
    try:
        hand = postprocessing.lies(v, request.POST.get("hand"))
    except ValueError as e:
        return render(request, "studio/_preview.html", {"v": v, "entry_error": str(e)})
    return _preview(request, v, preview.launch(v, v.data("spec.json"), hand), False, False)


@require_POST
def manual_build(request, pk):
    """New version with the changed list, optionally together with an externally edited part."""
    v, file = _finished_version(pk), None
    try:
        hand = postprocessing.lies(v, request.POST.get("hand"))
        if f := request.FILES.get("step"):
            record, file = postprocessing.file_record(v, hand, request.POST.get("part", ""), f.read(parts.MAX_BYTES + 1), request.POST.get("remark", "").strip())
            hand.append(record)
        if hand == postprocessing.listing(v):
            raise ValueError("There is no change yet.")
    except ValueError as e:
        return _manual_page(request, v, 400, error=str(e))
    old = {a["id"] for a in postprocessing.listing(v)}
    new = [postprocessing.short(a) for a in hand if a["id"] not in old]
    n = workflow.create_version(v.design, "Manual: " + (", ".join(new) or "Changes withdrawn"), v, only_parameter=True)
    postprocessing.write(n.folder, hand)
    if file:
        (n.folder / "hand").mkdir(exist_ok=True)
        (n.folder / "hand" / hand[-1]["file"]).write_bytes(file)
    workflow.launch(n, ab=3)
    return redirect(f"/design/{v.design_id}/?v={n.number}")


@require_POST
def document_replace(request, pk):
    v = _finished_version(pk)
    name = request.POST.get("name", "")
    try:
        if "go_back" in request.POST:
            postprocessing.document_spot(v, name)
        elif f := request.FILES.get("file"):
            if f.size > parts.MAX_BYTES:
                raise ValueError("The file is larger than 60 MB.")
            postprocessing.replace_document(v, name, f.read(), request.POST.get("remark", "").strip())
        else:
            raise ValueError("A file is missing.")
    except ValueError as e:
        return _manual_page(request, v, 400, error=str(e))
    return redirect(f"/version/{pk}/touch_up#documents")


# ---------------------------------------------------------------- Machine park
@require_http_methods(["GET", "POST"])
def machine_park(request):
    text, error, message = production.park_text(), None, None
    if request.method == "POST":
        text = request.POST.get("text", "").replace("\r\n", "\n")
        try:
            production.lies_park(text)
            production.park_file().write_text(text, encoding="utf-8")
            message = "Saved. Process plans use this state from now on, released orders stay unchanged."
        except ValueError as e:
            error = str(e)
    try:
        park = production.park()
    except ValueError as e:
        park, error = None, error or str(e)
    context = {"zone": "machine_park", "text": text, "park": park, "error": error, "message": message, "file": production.park_file()}
    return render(request, "studio/_machine_park.html" if request.headers.get("HX-Request") else "studio/machine_park.html", context)


# ---------------------------------------------------------------- Process plan and release
def _plan(request, v, preset_name="studio/_process_plan.html", **extra):
    qty = request.POST.get("qty") or request.GET.get("qty") or "1"
    qty = int(qty) if qty.isdecimal() and 0 < int(qty) <= 100000 else 1
    context = {"v": v, "b": v.design, "process": PROCESS.items(), "description": None}
    try:
        context["plan"] = production.plane(v, qty)
    except ValueError as e:
        context["plan_error"] = f"The machine park is faulty: {e}"
    if context.get("plan"):
        context["obstacles"] = production.obstacles(v)
        for t in context["plan"]["parts"]:
            t["mass"] = production.description(t["data"])
    return render(request, preset_name, context | extra)


@require_GET
def project_production(request, pk):
    p = get_object_or_404(Project, pk=pk)
    done = [(b, v) for b in p.designs.all() if (v := changes.accepted(b) or b.built)]
    b, v = next((x for x in done if str(x[0].pk) == request.GET.get("design")), done[0] if done else (None, None))
    context = {"project": p, "tab": "production", "done": done,
               "orders": Order.objects.filter(version__design__project=p).select_related("version__design").prefetch_related("steps")}
    return _plan(request, v, "studio/production.html", **context) if v else render(request, "studio/production.html", context)


@require_GET
def process_plan(request, pk):
    return _plan(request, get_object_or_404(Version, pk=pk))


@require_POST
def process_plan_choice(request, pk):
    """Set workstation or process of a part. Applies to all versions of the design."""
    v = get_object_or_404(Version, pk=pk)
    part = request.POST.get("part", "")
    if part and part not in {k["id"] for k in (v.data("spec.json") or {}).get("components") or []}:
        raise Http404
    if "process" in request.POST:
        production.put_choice(v.design, part, process=[x for x in request.POST.getlist("process") if x in PROCESS])
    elif request.POST.get("step") in PROCESS and production.park().station(request.POST.get("station", "")):
        production.put_choice(v.design, part, station={request.POST["step"]: request.POST["station"]})
    return _plan(request, v)


@require_POST
def order_new(request, pk):
    v = get_object_or_404(Version, pk=pk)
    try:
        qty = int(request.POST.get("qty", ""))
        due_date = date.fromisoformat(request.POST["due_date"]) if request.POST.get("due_date") else None
        if not 0 < qty <= 100000:
            raise ValueError
    except ValueError:
        return _plan(request, v, message="Quantity or due date is invalid.")
    try:
        a = production.release_version(v, qty, due_date, confirmed="confirmed" in request.POST)
    except ValueError as e:
        return _plan(request, v, message=str(e))
    r = HttpResponse()
    r["HX-Redirect"] = f"/order/{a.number}/"
    return r


@require_GET
def order(request, number):
    a = get_object_or_404(Order.objects.select_related("version__design__project").prefetch_related("steps__feedback_items"), number=number)
    steps = list(a.steps.all())
    done = {s.number for s in steps if s.status == WorkStep.Status.DONE}
    for s in steps:
        s.ready, s.mass, s.process_name = set(s.predecessor) <= done, production.description(s.details), PROCESS.get(s.process, s.process)
    context = {"a": a, "steps": steps, "done": len(done), "project": a.version.design.project, "tab": "production"}
    return render(request, "studio/_order.html" if request.headers.get("HX-Request") else "studio/order.html", context)


@require_POST
def order_cancel(request, number):
    a = get_object_or_404(Order, number=number)
    a.cancelled = True
    a.save(update_fields=["cancelled"])
    return redirect("order", number)


@require_GET
def interface(request):
    station = WorkStep.objects.values_list("workstation", flat=True).first() or "LASER-1"
    return render(request, "studio/interface.html", {"zone": "interface", "token_file": settings.DATA_DIR / "interface_token",
                                                         "address": request.build_absolute_uri("/api/v1"), "station": station})
