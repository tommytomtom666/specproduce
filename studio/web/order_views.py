"""Pages for users of a published configurator: configure, collect positions in an order, send it. And for the project: release or decline it."""
import json
from datetime import date

from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import project_views
from ..ai import agents
from ..engine import preview
from ..orders import publishing
from ..pipeline import workflow
from ..spec import configurator, rulebook
from ..models import CustomerOrder, Position, Publication, Version
from ..design.overview import three_d
from ..wording import say

O = CustomerOrder.Status


def _list(text) -> list:
    try:
        x = json.loads(text or "[]")
    except ValueError:
        x = []
    return x if isinstance(x, list) else []


def _publication(key):
    return get_object_or_404(Publication.objects.select_related("design__project", "version"), key=key)


def _order(number):
    return get_object_or_404(CustomerOrder.objects.select_related("publication__design__project", "publication__version"), number=number)


@require_POST
def publish(request, pk):
    """Publishes the configurator of a version. Deliberately a click, never automatic."""
    v = get_object_or_404(Version.objects.select_related("design__project"), pk=pk)
    try:
        p = publishing.publish(v, request.POST.get("note", ""))
    except ValueError as e:
        return project_views.configurator_page(request, v.design, publish_error=str(e))
    preview.prepare(v)
    return redirect("published", p.key)


@require_POST
def close(request, key):
    p = _publication(key)
    p.closed = "close" in request.POST
    p.save(update_fields=["closed"])
    return redirect(f"/project/{p.design.project_id}/?design={p.design_id}#published")


@require_GET
def published(request, key):
    return _page(request, _publication(key))


def _page(request, p, status=200, entries=None, **extra):
    k, spec = publishing.config(p), rulebook.with_wish(p.version)
    preview.prepare(p.version)
    source, values = p.version, None
    chosen = request.POST.get("order") or request.GET.get("order", "")
    if like := Position.objects.filter(customer_order__publication=p, pk=pk).select_related("version").first() if (pk := request.GET.get("like", "")).isdecimal() else None:
        values = like.values
        extra |= {"label": like.label, "qty": like.qty, "hand": like.hand, "request_text": like.request}
        if like.version.has("scene.json"):
            source = like.version
    if entries:   # something could not be accepted, nothing that was entered gets lost
        values = {}
        for q in spec["parameter"]:
            try:
                values[q["name"]] = float(str(entries.get(q["name"], q["value"])).replace(",", "."))
            except ValueError:
                values[q["name"]] = q["value"]
        extra |= {"hand": _list(entries.get("hand")), "request_text": entries.get("request", ""), "wish_error": True}
    m = source.data("measurement.json")
    names = {z["id"]: z for z in m.get("bom") or []}
    wish_parts = {w.part: {"name": names.get(w.part, {}).get("name", p.title), "largest": w.largest, "edge": w.edge} for w in k.wishes}
    groups, res, rule_error = configurator.view(k, spec, values, only_visible=True), None, None
    try:
        res = publishing.wish(p, values or {})[0]
    except ValueError as e:
        rule_error = None if entries else str(e)
    limits = rulebook.choices(p.version, values or {}, True, k, p.rules)
    notes = {h["name"]: h for h in rulebook.field_notes(res, [f for g in groups for f in g["fields"]], True, limits)}
    for f in (f for g in groups for f in g["fields"]):
        f["rule"] = notes[f["name"]]
    return render(request, "studio/published.html", {
        "p": p, "v": source, "basis_version": p.version, "customer": True, "tab": "configure", "groups": groups, "presets": [x for x in k.presets if not x.article], "in_force": res.in_force if res else [], "rule_error": rule_error,
        "standard": {q["name"]: q["value"] for q in spec["parameter"]}, "colours3d": three_d(source, m.get("bom") or []), "state": {"done": True, "measurement": m},
        "basis": m["metrics"], "deviations": project_views._deviations(m), "drafts": p.customer_orders.filter(status=O.DRAFT), "chosen": chosen, "count": p.customer_orders.count(), "qty": 1,
        "wish_parts": wish_parts, "hand": [], "listing": m.get("bom") or [], "key_present": agents.key_present()} | extra, status=status)


@require_POST
def published_preview(request, key):
    p = _publication(key)
    try:
        hand = publishing.wishes(p, request.POST.get("hand"))
    except ValueError as e:
        return render(request, "studio/_preview.html", {"v": p.version, "entry_error": str(e)})
    return project_views.start_preview(request, p.version, True, publishing.config(p), p.rules, hand)


@require_POST
def wish(request, key):
    """A wish in words becomes entries of the form. Nothing is built or ordered by this, the user sees it in the model first."""
    p, text = _publication(key), request.POST.get("text", "").strip()[:1000]
    try:
        if not agents.key_present():
            raise ValueError("Without an API key the text field does not work. Please click the place in the model.")
        if len(text) < 5:
            raise ValueError("Please describe your wish in a few words.")
        answer = publishing.read_wish(p, text)
        entries = [x.entry(n) for n, x in enumerate(answer.entries, 1)] if answer.possible else []
        publishing.wishes(p, json.dumps(entries))
    except ValueError as e:
        return JsonResponse({"error": say(str(e))})
    except Exception as e:   # login, limit, network: show in words
        return JsonResponse({"error": say(workflow._message(e))})
    return JsonResponse({"entries": entries, "understood": answer.understood, "request": "" if entries else answer.request or text})


@require_GET
def published_orders(request, key):
    p = _publication(key)
    orders = p.customer_orders.prefetch_related("positions")
    return render(request, "studio/published_orders.html", {"p": p, "tab": "orders", "orders": orders, "count": len(orders)})


@require_POST
def position_add(request, key):
    p = _publication(key)
    nr = request.POST.get("order", "")
    order = p.customer_orders.filter(number=nr).first() if nr else None
    try:
        x = publishing.add(p, order, request.POST, request.POST.get("label", ""), int(q) if (q := request.POST.get("qty", "")).isdecimal() else 0, request.POST.get("hand", ""), request.POST.get("request", ""))
    except ValueError as e:
        return _page(request, p, 400, request.POST, error=str(e), label=request.POST.get("label", ""), qty=request.POST.get("qty", ""))
    return redirect("customer_order", x.customer_order.number)


# ---------------------------------------------------------------- Orders
@require_GET
def orders(request):
    """All orders of all configurators, open requests first."""
    listing = list(CustomerOrder.objects.select_related("publication__design__project").prefetch_related("positions"))
    rank = {O.REQUESTED: 0, O.DRAFT: 1}
    return render(request, "studio/orders.html", {"zone": "orders", "orders": sorted(listing, key=lambda a: rank.get(a.status, 2))})


@require_GET
def customer_order(request, number):
    return _order_page(request, _order(number))


def _order_page(request, a, status=200, **extra):
    k = publishing.config(a.publication)
    positions = [publishing.view(x, k) for x in a.positions.select_related("version__design__project", "customer_order__publication__version", "production")]
    context = {"a": a, "p": a.publication, "tab": "orders", "count": a.publication.customer_orders.count(), "positions": positions, "building": any(x["v"].running for x in positions),
               "releasable": bool(positions) and all(x["measurement"] and not x["obstacles"]["blocked"] for x in positions)}
    return render(request, "studio/_positions.html" if request.headers.get("HX-Request") else "studio/customer_order.html", context | extra, status=status)


@require_POST
def customer_order_action(request, number, what):
    a = _order(number)
    try:
        if what == "save" or what == "submit":
            if not a.draft:
                raise ValueError("This order can no longer be changed.")
            a.name, a.remark = request.POST.get("name", "").strip()[:120], request.POST.get("remark", "").strip()[:2000]
            try:
                a.due_date = date.fromisoformat(d) if (d := request.POST.get("due_date")) else None
            except ValueError:
                raise ValueError("The due date is invalid.") from None
            a.save(update_fields=["name", "remark", "due_date"])
            if what == "submit":
                publishing.submit(a)
        elif what == "release":
            if errors := publishing.release(a, {int(x) for x in request.POST.getlist("confirmed") if x.isdecimal()}):
                return _order_page(request, _order(number), 409, release_errors=errors)
        elif what == "decline":
            publishing.answer(a, O.DECLINED, request.POST.get("reply", ""))
        elif what == "give_back":
            publishing.answer(a, O.DRAFT, request.POST.get("reply", ""))
        elif what == "delete":
            if not a.draft:
                raise ValueError("This order can no longer be changed.")
            for x in a.positions.all():
                publishing.remove(x)
            a.delete()
            return redirect("published_orders", a.publication.key)
        else:
            return HttpResponse(status=404)
    except ValueError as e:
        return _order_page(request, _order(number), 400, error=str(e))
    return redirect("customer_order", number)


@require_POST
def position_change(request, pk):
    """Quantity or name of a position, or take it out."""
    x = get_object_or_404(Position.objects.select_related("customer_order__publication", "version"), pk=pk)
    a = x.customer_order
    try:
        if "remove" in request.POST:
            publishing.remove(x)
        else:
            qty = int(q) if (q := request.POST.get("qty", "")).isdecimal() else 0
            if not a.draft:
                raise ValueError("This order can no longer be changed.")
            if not 0 < qty <= 100000:
                raise ValueError("The quantity must be between 1 and 100000.")
            x.qty = qty
            x.save(update_fields=["qty"])
    except ValueError as e:
        return _order_page(request, a, 400, error=str(e))
    return redirect("customer_order", a.number)
