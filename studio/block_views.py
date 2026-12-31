"""The page "Building blocks": code on the left, model on the right. A click in the model writes or changes a line of the code, see building.py."""
import json

from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_GET, require_POST

from . import building, postprocessing, preview, rulebook, specs, workflow
from .building import BASE, BlockError
from .cad import blocks
from .cad.code_check import check
from .models import Design, Project
from .views import three_d
from .wording import say

SIDE_NAMES = {"+x": "right", "-x": "left", "+y": "rear", "-y": "front", "+z": "top", "-z": "bottom"}


@require_GET
def project_blocks(request, pk):
    p = get_object_or_404(Project, pk=pk)
    b = next((b for b in p.designs.all() if specs.ensure(b)), None)
    return redirect("blocks", b.pk) if b else render(request, "studio/blocks.html", {"project": p, "tab": "blocks"})


def _design(pk):
    b = get_object_or_404(Design.objects.select_related("project"), pk=pk)
    if not (v := specs.ensure(b)):
        raise Http404
    return b, v


@require_GET
def page(request, pk, status=200, **extra):
    b, v = _design(pk)
    m, listing = v.data("measurement.json"), building.listing(b, v)
    name = request.GET.get("block") or (listing[0]["name"] if listing else BASE)
    codes = building.working(b, v)
    if name and name != BASE and name not in codes:
        raise Http404
    colours = three_d(v, m.get("bom") or [])
    return render(request, "studio/blocks.html", {
        "project": b.project, "tab": "blocks", "b": b, "v": v, "designs": [x for x in b.project.designs.all() if specs.ensure(x)], "listing": listing, "open": name, "on": {name}, "base": BASE,
        "code": building.base_code(b, v) if name == BASE else codes.get(name, ""), "colours3d": colours, "basis": m["metrics"], "state": {"done": True, "measurement": m}, "changed": building.changed(b, v),
        "base_changed": building.tidy(building.base_code(b, v)) != building.tidy(v.text(BASE)), "waiting": b.versions.filter(to_accept=True, number__gt=v.number, instruction__startswith="Building blocks: ").last()} | extra, status=status)


def _trial(b, v, post, name, on):
    """Starts the preview with the drafts. Which blocks are switched on is up to the page."""
    size = post.get("size", "")
    spec = building.specification_of(b, v)
    of = {n: blocks.owner(spec, n) for n in (p["name"] for p in spec["parameter"])}

    def value(p):
        own = of[p["name"]]
        if own == p["name"]:
            return int(own in on)
        return p[size] if own and own == name and size in ("min", "max") else p["value"]
    spec = spec | {"parameter": [p | {"value": value(p)} for p in spec["parameter"]]}
    return preview.launch(v, spec, postprocessing.listing(v), rulebook.state(v)["rules"], building.base_code(b, v), building.working(b, v))


def _part_names(b, v):
    spec = building.specification_of(b, v)
    return {k["id"]: k["name"] for k in spec.get("components") or []}, blocks.names(spec), spec


def _clicked(b, v, post, data):
    """What stands on the card after a click into the model."""
    key = post.get("key", "")
    marks = json.loads(d.read_text(encoding="utf-8")) if key.isalnum() and (d := preview.folder(v, key) / "blocks.json").exists() else v.data("blocks.json")
    hit, spot = building.origin(marks, data), building.spot(data)
    names, _, _ = _part_names(b, v)
    label = names.get(data["part"], "")
    c = {"part": data["part"], "part_name": label, "spot": spot, "side": SIDE_NAMES[spot["side"]] if spot else "", "spot_json": json.dumps(data), "hole": bool(hit and hit["what"] == "hole")}
    if hit and (code := building.working(b, v).get(hit["block"])):
        return hit["block"], hit["line"], c | {"rows": building.card(blocks.read(hit["block"], code), hit["line"]), "label": blocks.read(hit["block"], code).label}
    return None, None, c | {"base": True}


@require_POST
def act(request, pk):
    """One step on the page. The answer brings everything that may have changed: code, card, list, and the key of the preview."""
    b, v = _design(pk)
    post, what, name = request.POST, request.POST.get("what", ""), request.POST.get("block", "")
    out, line, card, run, on = {}, None, {}, False, set(post.getlist("on"))
    try:
        if name and post.get("text") is not None:   # whatever is in the editor is kept first
            building.save(b, v, name, post["text"])
        code = building.base_code(b, v) if name == BASE else building.working(b, v).get(name, "")
        if what == "click":
            data = json.loads(post.get("spot", "{}"))
            into, line, card = _clicked(b, v, post, data)
            name = into or name
        elif what == "add":
            data = json.loads(post.get("spot", "{}"))
            if not (spot := building.spot(data)):
                raise BlockError("This face is inclined or curved. Please choose a flat face.")
            names, own, spec = _part_names(b, v)
            if any(data["part"] in g["components"] for g in spec.get("subassemblies") or [] if g["interfaces"].startswith(blocks.OWN)):   # its number may change, its name does not
                spot["part"] = names[data["part"]]
            into = name if post.get("into") == "open" and name != BASE else ""
            name, code = building.add_row(b, v, into, code, spot, post.get("kind", ""), post)
            building.save(b, v, name, code)
            run = True
        elif what == "option":
            name = building.add_option(b, v, post.get("part", ""), post.get("label", ""))
            card = {"option": name, "part": post.get("part", "")}
        elif what in ("set", "field", "remove"):
            line = int(post.get("line", 0))
            if what == "set":
                code = building.set_argument(name, code, line, post.get("argument", ""), post.get("value", ""))
            elif what == "field":
                code = building.make_adjustable(name, code, line, post.get("argument", ""), post.get("label", ""), post.get("min", ""), post.get("max", ""))
            else:
                code, line = building.remove_row(name, code, line), None
            building.save(b, v, name, code)
            run = True
        elif what == "delete":
            building.delete(b, v, name)
            name = next(iter(building.working(b, v)), BASE)
        elif what == "reset":
            building.reset(b, name)
            if name != BASE and name not in building.working(b, v):
                name = next(iter(building.working(b, v)), BASE)
        elif what == "try":
            if name == BASE:
                if f := check(code):
                    raise BlockError("\n".join(f))
            run = True
        elif what == "open":
            name = post.get("next") or name
            if name != BASE and name not in building.working(b, v):
                raise Http404
        else:
            raise Http404
        out["code"] = building.base_code(b, v) if name == BASE else building.working(b, v).get(name, "")
        if what != "try":   # what is being worked on is shown, trying out leaves the choice to the page
            on.add(name)
        if name == BASE and not card:
            card = {"to_do": [(x["name"], x["b"].label, ", ".join(x["b"].controls)) for x in building.listing(b, v) if x["b"] and x["b"].controls and x["state"]], "hint": True}
        elif name and not card:
            x = blocks.read(name, out["code"])
            if what in ("set", "field"):   # the head may have grown by a line
                line = line + out["code"].count("\n") - post.get("text", "").replace("\r\n", "\n").rstrip().count("\n") - 1
            card = {"rows": building.card(x, line), "label": x.label}
        if run:
            out["key"] = _trial(b, v, post, name, on)
    except ValueError as e:
        out |= {"error": say(str(e)), "line": getattr(e, "line", None)}
        if getattr(e, "file", name) != name:
            out["line"] = None
    out |= {"block": name, "mark": line}
    listing = building.listing(b, v)
    context = {"b": b, "v": v, "listing": listing, "open": name, "base": BASE, "changed": building.changed(b, v), "on": on, "base_changed": building.tidy(building.base_code(b, v)) != building.tidy(v.text(BASE))}
    out["listing"] = render_to_string("studio/_block_list.html", context, request)
    if card:
        now = next((x for x in listing if x["name"] == name), None)
        out["card"] = render_to_string("studio/_block_card.html", context | {"c": card, "now": now, "kinds": building.KINDS.items()}, request)
    return JsonResponse(out)


@require_POST
def build(request, pk):
    """All drafts become a version: built, checked and measured in full. Accepting it is a step of its own."""
    b, v = _design(pk)
    try:
        if (name := request.POST.get("block")) and request.POST.get("text") is not None:
            building.save(b, v, name, request.POST["text"])
        n = building.propose(b, v)
    except ValueError as e:
        return HttpResponse(say(str(e)), status=400, content_type="text/plain; charset=utf-8")
    n.log(2, "Building blocks built on top of model.py, without agent")
    workflow.launch(n, ab=3)
    return HttpResponse(f"/design/{b.pk}/?v={n.number}", content_type="text/plain; charset=utf-8")
