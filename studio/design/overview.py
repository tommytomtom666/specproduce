"""What is where: designs with their configurator, versions with their origin. Used by the start page, the configurator list, the project overview and the version list."""
from __future__ import annotations

from django.db.models import Count

from . import changes, specs
from ..models import Design, Project, Version

S = Version.Status


def row(v, force=None) -> dict:
    """One version. state is empty or says why it matters: in_force counts, open waits for the user."""
    force = force or specs.ensure(v.design)
    state = "in_force" if force and v.pk == force.pk else "open" if v.to_accept or changes.is_open(v) else ""
    return {"v": v, "state": state, "newest": v.pk == v.design.newest.pk, "url": changes.url(v) if v.change and state == "open" else f"/design/{v.design_id}/?v={v.number}",
            "title": changes.head(v).get("title", "") if v.change else ""}


def design(b) -> dict:
    """A design with its versions, newest first, and the version its configurator starts from. None there means: no configurator yet."""
    force = specs.ensure(b)
    versions = [row(v, force) for v in b.versions.filter(for_order=False).select_related("design__project", "predecessor").order_by("-number")]
    base = changes.accepted(b) or b.built
    return {"b": b, "published": published(b), "versions": versions, "newest": versions[0] if versions else None, "force": force, "configurator": base, "image": base if base and base.has("drawing.png") else None,
            "running": next((x["v"] for x in versions if x["v"].running), None), "open": [x for x in versions if x["state"] == "open" and not x["v"].running]}


def published(b) -> list:
    """Its published configurator versions, newest first, with the number of orders."""
    return list(b.publications.annotate(orders=Count("customer_orders")))


def designs(p) -> list[dict]:
    return [design(b) for b in p.designs.all()]


def recent(p, count=5) -> list[dict]:
    """The latest versions across all designs of a project."""
    return [row(v) for v in Version.objects.filter(design__project=p, for_order=False).select_related("design__project", "predecessor").order_by("-created", "-pk")[:count]]


def configurators() -> list[dict]:
    """All designs with a configurator, with the variants made from it and what builds on it."""
    out = []
    for b in Design.objects.select_related("project"):
        d = design(b)
        if d["configurator"]:
            d["variants"] = [x for x in d["versions"] if x["v"].variant and x["v"].status != S.REJECTED]
            d["used_in"] = Design.objects.filter(versions__base_design__design=b).exclude(pk=b.pk).select_related("project").distinct()
            d["successors"] = Project.objects.filter(basis=b.project)
            out.append(d)
    return out
