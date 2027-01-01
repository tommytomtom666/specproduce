"""Pages for changes to a finished design, for the specification folder and for the tool folder of a project."""
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from ..ai import agents, conversation, language_models
from ..design import changes, specs
from ..engine import execution, toolbox
from ..pipeline import workflow
from ..cad.code_check import check as check_code
from ..models import Design, Project, Version
from .views import _html

S = Version.Status
STEPS = [("Describe", "What is missing?"), ("Specify", "The AI writes the change down"), ("Review", "Answer questions, correct, approve"),
         ("Build", "Code, model, every configuration"), ("Accept", "Part of design and configurator")]
TITLES = {"proposal.md": "Proposal", "design.md": "Design", "tasks.md": "Tasks", "spec.md": "Requirements", "delta.yaml": "Data"}


# ---------------------------------------------------------------- Change
@require_POST
def change_new(request, pk):
    """From the configurator: describe what is missing. With the AI it is specified right away, by hand the documents start empty."""
    b = get_object_or_404(Design.objects.select_related("project"), pk=pk)
    wish, by_hand = request.POST.get("wish", "").strip(), "by_hand" in request.POST
    try:
        if len(wish) < 10:
            raise ValueError("Please describe the change in at least one sentence.")
        if not by_hand and not agents.key_present():
            raise ValueError(language_models.missing_key() + " You can write the change yourself.")
        v = changes.create(b, wish, request.POST.get("title", ""))
    except ValueError as e:
        from .project_views import configurator_page
        return configurator_page(request, b, change_error=str(e), wish=wish)
    if by_hand:
        changes.by_hand(v)
    else:
        workflow.launch(v)
    return redirect("change_page", v.pk)


def _version(pk):
    v = get_object_or_404(Version.objects.select_related("design__project", "predecessor"), pk=pk)
    if not v.change:
        raise Http404
    return v


def _step(v, head):
    """(number of the current step, all of them done?)"""
    if head.get("state") == "accepted":
        return 5, True
    if v.status in (S.DONE, S.DEVIATION):
        return 5, False
    if head.get("state") == "approved":
        return 4, False
    return 3 if v.status == S.RELEASE else 2, False


@require_GET
def change_page(request, pk):
    return _change_page(request, _version(pk))


def _change_page(request, v, status=200, **extra):
    h, is_open = changes.head(v), changes.is_open(v)
    step, finished = _step(v, h)
    editable = is_open and not v.running and h.get("state") == "open"
    error, notes, questions = [], [], []
    if editable:
        error, notes, _ = changes.check(v)
        try:
            questions = changes.questions(v)
        except ValueError:   # stands in the errors
            pass
    documents = []
    for name, title in TITLES.items():
        raw = changes.text(v, name if name != "spec.md" else f"specs/{specs.folder(v.design).name}/spec.md")
        if raw.strip():
            shown = raw.replace("- [ ] ", "- ☐ ").replace("- [x] ", "- ☑ ").replace("- [X] ", "- ☑ ")
            documents.append({"name": name, "title": title, "raw": raw, "html": "" if name.endswith("yaml") else _html(shown), "editable": editable and name != "spec.md", "id": name.split(".")[0]})
    m = (v.data("measurement.json") or {}) if v.status in (S.DONE, S.DEVIATION, S.ERROR) else {}
    latest = v.events.last()
    return render(request, "studio/change.html", {
        "project": v.design.project, "tab": "specifications", "b": v.design, "v": v, "head": h, "title": h.get("title", v.change), "is_open": is_open, "stale": is_open and changes.stale(v), "reopenable": is_open and not v.running and h.get("state") == "approved", "step": step, "finished": finished,
        "steps": [(i, *x) for i, x in enumerate(STEPS, 1)], "documents": documents, "rows": changes.rows(v), "errors": error, "notes": notes, "questions": questions, "editable": editable,
        "answers": h.get("answers") or [], "key": agents.key_present(), "tasks": changes.tasks(changes.text(v, "tasks.md")), "violated": execution.violated(m) if m.get("ok") else [],
        "configurations": [(a, s) for a in m.get("checks") or [] for s in a.get("scenarios") or []], "built": bool(m.get("ok")) and v.status in (S.DONE, S.DEVIATION),
        "restart_from": 3 if v.has("model.py") and v.has("acceptance.json") else 2 if h.get("state") == "approved" else 1,
        "events": v.events.all(), "last_item_event": latest.pk if latest else 0, "folder": changes.folder(v)} | extra, status=status)


def _editable(v):
    if not changes.is_open(v) or v.running or changes.head(v).get("state") != "open":
        raise ValueError("This change can no longer be edited.")


@require_POST
def change_store(request, pk):
    """Save one document."""
    v, name = _version(pk), request.POST.get("name", "")
    try:
        _editable(v)
        changes.store(v, name, request.POST.get("text", ""))
    except ValueError as e:
        return _change_page(request, v, 400, store_error=str(e), entry=request.POST.get("text", ""), entry_name=name)
    if v.status != S.RELEASE:   # corrected by hand after the agent gave up
        Version.objects.filter(pk=pk).update(status=S.RELEASE, error="")
    return redirect("change_page", pk)


@require_POST
def change_answer(request, pk):
    """Answers and remarks: the AI revises the change."""
    v = _version(pk)
    try:
        _editable(v)
        if not agents.key_present():
            raise ValueError(language_models.missing_key() + " Please correct the documents yourself.")
        asked = changes.questions(v)
        changes.answer(v, [{"question": q["question"], "answer": request.POST.get(f"answer_{i}", "")} for i, q in enumerate(asked)], request.POST.get("remark", ""))
    except ValueError as e:
        return _change_page(request, v, 400, answer_error=str(e))
    workflow.launch(v)
    return redirect("change_page", pk)


@require_POST
def change_release(request, pk):
    """Approve: from here on the change is built. With uploaded code this also works without the AI."""
    v, code = _version(pk), None
    try:
        _editable(v)
        if f := request.FILES.get("model"):
            code = f.read(2_000_000).decode("utf-8")
            if bad := check_code(code):
                raise ValueError("The code was rejected:\n" + "\n".join(bad))
        elif not agents.key_present():
            raise ValueError(language_models.missing_key() + " Or add your own model.py.")
        changes.apply(v)
    except ValueError as e:
        return _change_page(request, v, 400, release_error="The file must be UTF-8." if isinstance(e, UnicodeDecodeError) else str(e))
    if code:
        (v.folder / "model.py").write_text(code, encoding="utf-8")
        v.log(2, "Code added by hand, without the agent")
    workflow.launch(v, ab=3 if code else 2)
    return redirect("change_page", pk)


@require_POST
def change_reopen(request, pk):
    """Back to the review: revise, or build again on the specification that is in force by now."""
    v = _version(pk)
    try:
        changes.reopen(v)
        conversation.forget(v)
    except ValueError as e:
        return _change_page(request, v, 400, release_error=str(e))
    return redirect("change_page", pk)


@require_POST
def change_accept(request, pk):
    v = _version(pk)
    try:
        changes.accept(v)
    except ValueError as e:
        return _change_page(request, v, 400, release_error=str(e))
    return redirect(f"/project/{v.design.project_id}/?design={v.design_id}&v={v.number}&accepted=1")


@require_POST
def change_discard(request, pk):
    v = _version(pk)
    try:
        changes.discard(v)
    except ValueError as e:
        return _change_page(request, v, 400, release_error=str(e))
    return redirect("project_specifications", v.design.project_id)


# ---------------------------------------------------------------- Specification folder
@require_GET
def specifications(request, pk):
    return _specifications(request, get_object_or_404(Project, pk=pk))


def _specifications(request, p, status=200, **extra):
    in_force = []
    for b in p.designs.all():
        if v := specs.ensure(b):
            in_force.append({"b": b, "v": v, "folder": specs.folder(b)})
    chosen = next((x for x in in_force if str(x["b"].pk) == request.GET.get("design")), None)
    d = chosen["folder"] / "spec.md" if chosen else None
    return render(request, "studio/specifications.html", {
        "project": p, "tab": "specifications", "in_force": in_force, "chosen": chosen, "html": _html(d.read_text(encoding="utf-8")) if d and d.exists() else "",
        "changes": changes.listing(p), "folder": specs.basis(p), "key": agents.key_present()} | extra, status=status)


@require_GET
def specifications_zip(request, pk):
    p = get_object_or_404(Project, pk=pk)
    for b in p.designs.all():
        specs.ensure(b)
    reply = HttpResponse(specs.as_zip(p), content_type="application/zip")
    reply["Content-Disposition"] = f'attachment; filename="{p.short_code}_specifications.zip"'
    return reply


@require_POST
def specification_rebuild(request, pk):
    """The code is written again from the specification in force alone."""
    b = get_object_or_404(Design, pk=pk)
    if not specs.ensure(b) or not agents.key_present():
        return redirect("project_specifications", b.project_id)
    try:
        v = specs.rebuild(b)
    except ValueError as e:
        return _specifications(request, b.project, 400, error=str(e))
    workflow.launch(v, ab=2)
    return redirect(f"/design/{b.pk}/?v={v.number}")


# ---------------------------------------------------------------- Tool folder
NEW_TOOL = '''"""What this tool is for, in one sentence."""
from build123d import Box


def part(length, width):
    """Plate, length and width in mm."""
    return Box(length, width, 2)
'''


@require_GET
def tools_page(request, pk):
    return _tools_page(request, get_object_or_404(Project, pk=pk), request.GET.get("tool"), "new" in request.GET)


def _tools_page(request, p, selected=None, new=False, status=200, **extra):
    listing, usage = toolbox.listing(p.folder), toolbox.usage(p)
    pending = next((t for t in listing if t.name == selected), None)
    if selected and not pending and not new:
        raise Http404
    return render(request, "studio/tools.html", {"project": p, "tab": "tools", "tools": [(t, usage.get(t.name, [])) for t in listing], "pending": pending, "usage": usage.get(selected, []), "new": new,
                                                 "text": pending.code if pending else NEW_TOOL, "folder": toolbox.folder(p)} | extra, status=status)


@require_POST
def tool_store(request, pk):
    p, name, code = get_object_or_404(Project, pk=pk), request.POST.get("name", "").strip(), request.POST.get("text", "")
    new = "new" in request.POST
    try:
        if new and toolbox.find(p, name):
            raise ValueError(f"The tool {name} already exists.")
        toolbox.save(p.folder, name, code)
    except ValueError as e:
        return _tools_page(request, p, None if new else name, new, 400, error=str(e), text=code, name=name)
    return redirect(f"/project/{pk}/tools?tool={name}")


@require_POST
def tool_delete(request, pk):
    """Finished versions keep their own copy, so a tool can always be deleted."""
    p = get_object_or_404(Project, pk=pk)
    if t := toolbox.find(p, request.POST.get("name", "")):
        t.path.unlink()
    return redirect("project_tools", pk)
