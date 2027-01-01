"""Pages for importing a finished model: upload, view findings, have it rebuilt, compare with the original."""
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from ..ai import agents
from ..design import rebuild
from ..pipeline import workflow
from ..models import Project, Version
from .project_views import designs_page
from .views import _html

S = Version.Status
COLOURS = ["#7f97a3", "#c9a36a", "#2f5d73", "#a3b3bb", "#d2541b", "#4f86a0", "#7a9a5b", "#8d6fa8"]


@require_POST
def take_over(request, pk):
    p = get_object_or_404(Project, pk=pk)
    try:
        if not (step := request.FILES.get("step")):
            raise ValueError("The STEP file is missing.")
        v = rebuild.create_new(p, request.POST.get("title", ""), request.POST.get("wish", ""), step, request.FILES.getlist("dxf"))
    except ValueError as e:
        return designs_page(request, p, 400, takeover_error=str(e), takeover=request.POST)
    return redirect("original", v.pk)


def _version(pk):
    v = get_object_or_404(Version.objects.select_related("design__project"), pk=pk)
    if not rebuild.present(v):
        raise Http404
    return v


@require_GET
def original(request, pk):
    return _page(request, _version(pk))


def _page(request, v, status=200, **extra):
    b = rebuild.findings(v)
    for i, t in enumerate(b["parts"]):
        t["colour"] = COLOURS[i % len(COLOURS)]
    exceptions = rebuild._lies(v, "exceptions.json")
    item_rows = rebuild.item_rows(v)
    for z in item_rows:
        z["exception"] = exceptions.get(z.get("reference", "")) if "metric" in z else None
    return render(request, "studio/original.html", {
        "project": v.design.project, "tab": "versions", "b": v.design, "v": v, "findings": b, "waiting": rebuild.waiting(v), "key": agents.key_present(),
        "mass": sum(len(d["mass"]) for d in b["dxf"]), "item_rows": item_rows, "finished": exceptions.get("*"), "report": _html((rebuild.folder(v) / "findings.md").read_text(encoding="utf-8")),
        "colours3d": {t["nr"]: {"colour": t["colour"], "name": t["name"] or t["nr"], "clear": False} for t in b["parts"]}, "done": v.status in (S.DONE, S.DEVIATION)} | extra, status=status)


@require_POST
def start_run(request, pk):
    """From here on the agent works and uses credit."""
    v = _version(pk)
    if not rebuild.waiting(v) or not agents.key_present():
        return redirect("original", pk)
    wish = request.POST.get("wish", "").strip() or v.instruction
    if Version.objects.filter(pk=pk, status=S.RELEASE).update(status=S.WAITING, instruction=wish, release_needed="release" in request.POST):
        type(v.design).objects.filter(pk=v.design_id).update(description=wish)
        workflow.launch(v)
    return redirect("design", v.design_id)


@require_POST
def code(request, pk):
    """model.py and spec.json from outside, without agent and without cost. For a finished design this creates a new version."""
    v = _version(pk)
    if not rebuild.waiting(v) and v.status not in (S.DONE, S.DEVIATION):
        return redirect("original", pk)
    try:
        files = {}
        for input_field, name in (("model", "model.py"), ("spec", "spec.json"), ("analysis", "analysis.md")):
            if f := request.FILES.get(input_field):
                files[name] = f.read(2_000_000).decode("utf-8")
        if not {"model.py", "spec.json"} <= set(files):
            raise ValueError("model.py or spec.json is missing.")
        n = rebuild.put_code(v, files, request.POST.get("was", ""))
    except ValueError as e:
        return _page(request, v, 400, error="The files must be UTF-8." if isinstance(e, UnicodeDecodeError) else str(e))
    n.log(2, "Code and specification imported from outside, without agent")
    workflow.launch(n, ab=3)
    return redirect("design", v.design_id)


@require_POST
def exception(request, pk):
    v = _version(pk)
    if v.status not in (S.DONE, S.DEVIATION):
        return redirect("original", pk)
    try:
        mm = None if "go_back" in request.POST else float(request.POST.get("mm", "0").replace(",", ".") or 0)
        n = rebuild.exception(v, request.POST.get("part", ""), mm, request.POST.get("cause", ""))
    except ValueError as e:
        return _page(request, v, 400, error=str(e))
    workflow.launch(n, ab=3)
    return redirect(f"/design/{v.design_id}/?v={n.number}")


@require_GET
def file(request, pk, name):
    d = rebuild.folder(_version(pk)) / name
    if not rebuild.FILE.fullmatch(name) or not d.exists():
        raise Http404
    category = {"json": "application/json", "bin": "application/octet-stream", "md": "text/markdown; charset=utf-8", "step": "application/step", "dxf": "image/vnd.dxf"}[name.rsplit(".", 1)[1]]
    return FileResponse(open(d, "rb"), content_type=category, as_attachment="download" in request.GET, filename=name)
