"""Interface for production planning and the shop floor terminal: JSON over HTTP, described in interface.yaml."""
import hmac
import json
import secrets
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.http import Http404
from django.views.decorators.csrf import csrf_exempt

from ..design import changes
from ..production import production
from ..spec import configurator
from ..models import WorkStep, Order, Design, Feedback
from ..spec.specification import PROCESS

TYPES = {"dxf": "image/vnd.dxf", "pdf": "application/pdf", "csv": "text/csv; charset=utf-8", "step": "application/step", "md": "text/markdown; charset=utf-8"}
A = WorkStep.Status
EFFECT = {"started": A.RUNNING, "partial_qty": None, "interrupted": A.INTERRUPTED, "done": A.DONE}


def token():
    d = settings.DATA_DIR / "interface_token"
    if not d.exists():
        d.write_text(secrets.token_urlsafe(32))
        d.chmod(0o600)
    return d.read_text().strip()


def _error(status, text):
    return JsonResponse({"error": text}, status=status)


def endpoint(*methods):
    def envelope(f):
        @csrf_exempt   # Login only via the token in the header, cookies do not count here
        @wraps(f)
        def g(request, **kw):
            sent = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
            if not hmac.compare_digest(sent.encode(), token().encode()):
                return _error(401, "Token is missing or wrong")
            if request.method not in methods:
                return _error(405, f"Allowed: {', '.join(methods)}")
            try:
                return f(request, **kw)
            except Http404:
                return _error(404, "Not found")
        return g
    return envelope


def _step(request, s, full=False):
    done = {x.number for x in s.order.steps.all() if x.status == A.DONE}
    d = {"id": s.pk, "order": s.order.number, "due_date": s.order.due_date, "number": s.number, "part": s.part, "part_name": s.part_name, "article_number": s.details.get("article_number", ""), "material": s.material,
         "process": s.process, "process_name": PROCESS.get(s.process, s.process), "workstation": s.workstation, "workstation_name": s.workstation_name,
         "external": s.external, "qty": s.qty, "good": s.good, "scrap": s.scrap, "guideline_min": s.guideline_min, "status": s.status,
         "predecessor": s.predecessor, "ready": set(s.predecessor) <= done, "mass": production.description(s.details)}
    if full:
        d["details"] = s.details
        d["documents"] = [x | {"url": request.build_absolute_uri(reverse("api_document", kwargs={"number": s.order.number, "name": x["file"]}))} for x in s.documents]
        d["feedback_items"] = [{"kind": r.kind, "good": r.good, "scrap": r.scrap, "person": r.person, "remark": r.remark, "duration": r.duration} for r in s.feedback_items.all()]
    return d


def _order(a):
    b = a.version.design
    all_items = list(a.steps.all())
    return {"number": a.number, "project": b.project.name, "design": b.title, "design_id": b.pk, "version": a.version.number, "qty": a.qty, "due_date": a.due_date,
            "status": a.status, "created": a.created, "steps_overall": len(all_items), "steps_done": sum(s.status == A.DONE for s in all_items)}


@endpoint("GET")
def workstations(request):
    pending = {}
    for p in WorkStep.objects.filter(order__cancelled=False).exclude(status=A.DONE).values_list("workstation", flat=True):
        pending[p] = pending.get(p, 0) + 1
    return JsonResponse({"workstations": [{"id": a.id, "name": a.name, "site": a.site, "external": a.external, "process": a.process, "open_steps": pending.get(a.id, 0)}
                                            for a in production.park().workstations]})


@endpoint("GET")
def orders(request):
    all_items = Order.objects.select_related("version__design__project").prefetch_related("steps")
    out = [_order(a) for a in all_items]
    status = request.GET.get("status")
    return JsonResponse({"orders": [a for a in out if not status or a["status"] == status]})


@endpoint("GET")
def order(request, number):
    a = get_object_or_404(Order.objects.prefetch_related("steps"), number=number)
    return JsonResponse(_order(a) | {"steps": [_step(request, s) for s in a.steps.all()]})


@endpoint("GET")
def steps(request):
    q = WorkStep.objects.filter(order__cancelled=False).select_related("order").prefetch_related("order__steps")
    if station := request.GET.get("workstation"):
        q = q.filter(workstation=station)
    if status := request.GET.get("status"):
        q = q.filter(status__in=status.split(","))
    # Orders with a due date first, then by age
    q = sorted(q, key=lambda s: (s.order.due_date is None, s.order.due_date or s.order.created.date(), s.order_id, s.number))
    return JsonResponse({"steps": [_step(request, s) for s in q]})


@endpoint("GET")
def step(request, pk):
    return JsonResponse(_step(request, get_object_or_404(WorkStep, pk=pk), full=True))


@endpoint("GET")
def document(request, number, name):
    a = get_object_or_404(Order, number=number)
    # Only files that were attached to a step on release
    if not any(x["file"] == name for s in a.steps.all() for x in s.documents) or not a.version.has(name):
        raise Http404
    return FileResponse(open(a.version.folder / name, "rb"), content_type=TYPES.get(name.rsplit(".", 1)[-1], "application/octet-stream"), filename=f"{number}_{name}")


@endpoint("POST")
def feedback(request, pk):
    try:
        d = json.loads(request.body)
        kind, good, out = d["kind"], int(d.get("good", 0)), int(d.get("scrap", 0))
        key = str(d["key"])[:80] if d.get("key") else None
    except (ValueError, TypeError, KeyError):
        return _error(400, "Expected is JSON with kind and the integers good and scrap")
    if kind not in EFFECT or good < 0 or out < 0:
        return _error(400, f"kind is one of {', '.join(EFFECT)}, quantities are not negative")
    get_object_or_404(WorkStep, pk=pk)
    try:
        with transaction.atomic():
            s = WorkStep.objects.select_related("order").get(pk=pk)
            if key and (old := Feedback.objects.filter(key=key).first()):
                if old.step_id != s.pk:
                    return _error(409, "This key belongs to another step")
                return JsonResponse(_step(request, s, full=True))   # already booked
            if s.order.cancelled:
                return _error(409, "The order is cancelled")
            if s.status == A.DONE:
                return _error(409, "The step has already been reported as finished")
            s.feedback_items.create(kind=kind, good=good, scrap=out, person=str(d.get("person", ""))[:80], remark=str(d.get("remark", ""))[:2000], key=key)
            s.good, s.scrap, s.status = s.good + good, s.scrap + out, EFFECT[kind] or s.status
            s.save(update_fields=["good", "scrap", "status"])
    except IntegrityError:   # the same report arrived twice at the same time
        s = WorkStep.objects.get(pk=pk)
    return JsonResponse(_step(request, s, full=True))


@endpoint("GET")
def configuration(request, pk):
    b = get_object_or_404(Design, pk=pk)
    v = changes.accepted(b)   # what is not accepted yet stays inside the app
    if not v:
        raise Http404
    spec = v.data("spec.json")
    try:
        k = configurator.load(b, spec)
    except ValueError as e:
        return _error(409, f"configurator.yaml is faulty: {e}")
    return JsonResponse({"design": b.pk, "title": k.title, "version": v.number, "groups": configurator.view(k, spec, only_visible=True),
                         "presets": [x.model_dump(exclude={"article"}) for x in k.presets if not x.article]})


def description(request):
    return HttpResponse(Path(__file__).with_name("interface.yaml").read_text(encoding="utf-8"), content_type="application/yaml; charset=utf-8")


urlpatterns = [
    path("openapi.yaml", description, name="api_description"),
    path("workstations", workstations),
    path("orders", orders),
    path("orders/<str:number>", order),
    path("orders/<str:number>/documents/<str:name>", document, name="api_document"),
    path("steps", steps),
    path("steps/<int:pk>", step),
    path("steps/<int:pk>/feedback", feedback),
    path("configurators/<int:pk>", configuration),
]
