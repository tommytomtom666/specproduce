"""Published configurator versions and the orders made with them.

A publication freezes what a user may adjust: the version of the design, the fields and limits of configurator.yaml and the rules of the rulebook.
Later changes in the project only reach users with the next publication. An order belongs to one publication and holds several positions,
each with its own dimensions, its own version of the design and with it its own bill of materials and documents.
"""
from __future__ import annotations

import json
import shutil
from typing import Literal

from django.db import transaction
from django.db.models import Max
from pydantic import BaseModel, Field, ValidationError

from .. import storage
from ..ai import agents, prompts
from ..ai.language_models import Task
from ..design import changes, specs
from ..engine import postprocessing
from ..pipeline import workflow
from ..production import production
from ..spec import configurator, rulebook
from ..cad import blocks
from ..models import CustomerOrder, Position, Publication, Version, short_name
from ..spec.specification import error_text

S, O = Version.Status, CustomerOrder.Status
FINISHED = (S.DONE, S.DEVIATION)
MOST = 20   # holes and cut-outs per position


class WishEntry(BaseModel):
    """One hole or cut-out as the language model fills in the form."""
    kind: Literal["hole", "cutout"]
    part: str = Field(description="id of the part, exactly as in the list")
    area: Literal["+x", "-x", "+y", "-y", "+z", "-z"] = Field(description="side of the part from which the cut starts")
    u_from: Literal["min", "centre", "max"]
    u_mm: float = Field(description="distance of the centre from u_from along the first axis in the face")
    v_from: Literal["min", "centre", "max"]
    v_mm: float = Field(description="distance of the centre from v_from along the second axis in the face")
    diameter: float = Field(description="holes only, otherwise 0")
    width: float = Field(description="cut-outs only, size along the first axis, otherwise 0")
    height: float = Field(description="cut-outs only, size along the second axis, otherwise 0")
    through: Literal["wall", "everything"]
    remark: str = Field(description="what it is for, a few words, may be empty")

    def entry(self, n) -> dict:
        size = {"d": self.diameter} if self.kind == "hole" else {"b": self.width, "h": self.height}
        return {"id": f"H{n}", "kind": self.kind, "part": self.part, "area": self.area, "u": {"start": self.u_from, "mm": self.u_mm}, "v": {"start": self.v_from, "mm": self.v_mm},
                "through": self.through, "remark": self.remark[:120]} | size


class WishAnswer(BaseModel):
    possible: bool = Field(description="true if holes and cut-outs in the listed parts fulfil the whole wish")
    entries: list[WishEntry] = Field(description="empty if not possible")
    understood: str = Field(description="one or two sentences to the user in their language: what you entered and what you had to assume, or why the project has to look at it")
    request: str = Field(description="if not possible: the wish, worded clearly for the engineers of the project, otherwise empty")


# ---------------------------------------------------------------- Publishing
def frozen(v) -> tuple[dict, list]:
    """Fields and rules as they apply today. Raises ValueError if they do not fit together."""
    k = configurator.load(v.design, v.data("spec.json"))
    rules = rulebook.for_(v.design)
    rulebook.new_dimensions(v, {}, k=k, rules=rules)
    return k.model_dump(mode="json"), rules


def publish(v, note="") -> Publication:
    """Makes the configurator of this version available under an address of its own."""
    if v.status not in FINISHED or v.for_order or not changes.follows(v, specs.ensure(v.design)):
        raise ValueError("Only the version in force or a variant of it can be published.")
    if blocked := production.obstacles(v)["blocked"]:
        raise ValueError("Mandatory requirements are not met: " + "; ".join(f"{x['id']} {x['text']}".strip() for x in blocked))
    config, rules = frozen(v)
    last = v.design.publications.first()
    if last and not news(last, v):
        raise ValueError("Nothing has changed since the last published version.")
    with transaction.atomic():
        nr = last.number + 1 if last else 1
        basis = f"{short_name(config['title'], 60) or 'configurator'}-v{nr}"
        key, n = basis, 2
        while Publication.objects.filter(key=key).exists():
            key, n = f"{basis}-{n}", n + 1
        return Publication.objects.create(design=v.design, number=nr, key=key, version=v, config=config, rules=rules, note=note.strip()[:300])


def news(p: Publication, v) -> list[str]:
    """What users of the published configurator do not see yet."""
    out = []
    if p.version_id != v.pk:
        out.append(f"it starts from version {p.version.number}, not from version {v.number}")
    try:
        config, rules = frozen(v)
    except ValueError:
        return out + ["configurator or rulebook are faulty at the moment"]
    if config != p.config:
        out.append("fields, limits or presets were changed")
    if rules != p.rules:
        out.append("the rulebook was changed")
    return out


def config(p: Publication) -> configurator.Configurator:
    return configurator.Configurator.model_validate(p.config)


# ---------------------------------------------------------------- Positions
def wish(p: Publication, entries) -> tuple[rulebook.Result, dict]:
    """Checks the entries against the published limits and rules. Returns the result and everything that was entered."""
    res = rulebook.new_dimensions(p.version, entries, True, config(p), p.rules)
    return res, {x["name"]: res.wish.get(x["name"], x["value"]) for x in res.spec["parameter"]}


def wishes(p: Publication, text) -> list[dict]:
    """Checks holes and cut-outs from the browser against what the publisher allows. The distance to edges is checked on the model itself."""
    allowed, out = {w.part: w for w in config(p).wishes}, []
    base = postprocessing.listing(p.version)
    offset = max([int(x["id"][1:]) for x in base] or [0])
    try:
        entries = [x.model_dump(mode="json", exclude_none=True) for x in postprocessing.LISTING.validate_json(text or "[]")]
    except ValidationError as e:
        raise ValueError(error_text(e)) from e
    if len(entries) > MOST:
        raise ValueError(f"More than {MOST} holes and cut-outs in one position are not possible.")
    for n, x in enumerate(entries, 1):
        w = allowed.get(x["part"])
        if x["kind"] == "file" or not w:
            raise ValueError(f"{x['part'] or 'This design'} cannot be changed in this configurator. Please describe it as a wish to the project.")
        size = x["d"] if x["kind"] == "hole" else max(x["b"], x["h"])
        if size > w.largest:
            raise ValueError(f"{postprocessing.short(x)} is too large, at most {w.largest:g} mm are allowed there.")
        out.append(x | {"id": f"H{offset + n}", "edge": w.edge})
    return out


def same(p: Publication, values, hand=()) -> Version | None:
    """The same configuration was already built for this configurator."""
    for x in Position.objects.filter(customer_order__publication=p).select_related("version"):
        if x.values == values and x.hand == list(hand) and x.version.status in (*FINISHED, *Version.ACTIVE_RUN) and not x.version.stop:
            return x.version
    return None


def add(p: Publication, order: CustomerOrder | None, entries, label="", qty=1, hand="", request="") -> Position:
    """A new position. Its exact model is built in the background, with drawings and bill of materials."""
    if order and (not order.draft or order.publication_id != p.pk):
        raise ValueError("This order can no longer be changed.")
    if p.closed and not order:
        raise ValueError("This configurator version no longer takes new orders.")
    if not 0 < qty <= 100000:
        raise ValueError("The quantity must be between 1 and 100000.")
    res, values = wish(p, entries)
    hand = wishes(p, hand)
    v = p.version if res.unchanged and not hand else same(p, values, hand)
    fresh = not v
    if fresh:
        v = workflow.create_version(p.design, res.instruction() + "".join(f". {postprocessing.short(x)}" for x in hand), p.version, only_parameter=True, for_order=True)
        (v.folder / "spec.json").write_text(json.dumps(res.spec, ensure_ascii=False, indent=2), encoding="utf-8")
        rulebook.write(v.folder, res.rules, res.wish)
        if hand:
            postprocessing.write(v.folder, [*postprocessing.listing(v), *hand])
    with transaction.atomic():
        order = order or CustomerOrder.objects.create(number=CustomerOrder.following_number(), publication=p)
        nr = (order.positions.aggregate(n=Max("number"))["n"] or 0) + 1
        x = Position.objects.create(customer_order=order, number=nr, label=label.strip()[:80], qty=qty, values=values, hand=hand, request=request.strip()[:2000], version=v)
    if fresh:
        workflow.launch(v, ab=3)
    return x


def remove(x: Position):
    """Takes the position out. Its version goes with it unless something else still uses it."""
    if not x.customer_order.draft:
        raise ValueError("This order can no longer be changed.")
    v = x.version
    x.delete()
    if v.for_order and not v.positions.exists() and not v.orders.exists():
        if v.running:
            Version.objects.filter(pk=v.pk).update(stop=True)   # the build notices it by itself
        else:
            folder = v.folder
            storage.forget(folder)
            v.delete()
            shutil.rmtree(folder, ignore_errors=True)


def view(x: Position, k=None) -> dict:
    """What the order page shows of a position: dimensions as entered and as built, bill of materials, state of the model."""
    v, p = x.version, x.customer_order.publication
    param = {q["name"]: q for q in p.version.data("spec.json")["parameter"]}
    built = {q["name"]: q["value"] for q in (v.data("spec.json") or {}).get("parameter", [])}
    fields = [f for g in configurator.view(k or config(p), p.version.data("spec.json"), x.values, only_visible=True) for f in g["fields"]]
    m = v.data("measurement.json") if v.status in FINISHED else None
    hidden = {n for r in [*p.rules, *blocks.hiding(p.version.data("spec.json"))] if r.get("hide") and rulebook.core.applies(r, built) for n in r["hide"]}
    return {"x": x, "v": v, "fields": [f | {"built": built.get(f["name"], f["value"]), "built_text": rulebook.amount(param[f["name"]], built.get(f["name"], f["value"]))} for f in fields if f["name"] not in hidden], "measurement": m, "bom": (m or {}).get("bom") or [],
            "obstacles": _obstacles(x) if m else {"blocked": [], "confirm": []}, "hand": [postprocessing.text(h) for h in x.hand], "drawing": v.has("drawing.pdf"), "step": v.has("model.step")}


def _obstacles(x: Position) -> dict:
    """What the version itself brings along, plus the wishes that the project has to agree to."""
    out = production.obstacles(x.version)
    loaded = {w.part for w in config(x.customer_order.publication).wishes if w.allowed == "confirm"}
    out["confirm"] += [{"id": h["id"], "text": f"Wish on a part that carries load: {postprocessing.short(h)}"} for h in x.hand if h["part"] in loaded]
    if x.request:
        out["confirm"].append({"id": "", "text": f"Settled with the user: {x.request}"})
    return out


# ---------------------------------------------------------------- Way of an order
def submit(order: CustomerOrder):
    if not order.draft:
        raise ValueError("This order can no longer be changed.")
    if not order.positions.exists():
        raise ValueError("The order has no position yet.")
    if bad := [str(x.number) for x in order.positions.select_related("version") if x.version.status not in (*FINISHED, *Version.ACTIVE_RUN)]:
        raise ValueError(f"These positions could not be built. Please remove or change them: {', '.join(bad)}")
    order.status, order.reply = O.REQUESTED, ""
    order.save(update_fields=["status", "reply"])


def answer(order: CustomerOrder, status, reply):
    """The project declines the request or gives it back for changes."""
    if order.status != O.REQUESTED:
        raise ValueError("Only a request that was sent can be answered.")
    order.status, order.reply = status, reply.strip()[:2000]
    order.save(update_fields=["status", "reply"])


def release(order: CustomerOrder, confirmed=frozenset()) -> list[dict]:
    """Turns every position into a production order, all or none. Returns what stands in the way, empty if released."""
    if order.status != O.REQUESTED:
        raise ValueError("Only a request that was sent can be answered.")
    errors = []
    with transaction.atomic():
        for x in order.positions.select_related("version__design__project"):
            if x.pk not in confirmed and _obstacles(x)["confirm"]:
                errors.append({"number": x.number, "text": "Please confirm what the app cannot verify."})
                continue
            try:
                x.production = production.release_version(x.version, x.qty, order.due_date, confirmed=x.pk in confirmed)
                x.save(update_fields=["production"])
                x.production.confirmed = _obstacles(x)["confirm"]
                x.production.save(update_fields=["confirmed"])
            except ValueError as e:
                errors.append({"number": x.number, "text": str(e)})
        if errors:
            transaction.set_rollback(True)
        else:
            order.status = O.RELEASED
            order.save(update_fields=["status"])
    return errors


def read_wish(publication, text, llm=None):
    """Turns the wish of a configurator user into holes and cut-outs of the form. No code, the app checks and draws the result."""
    v = publication.version
    names, boxes = {z["id"]: z for z in v.data("measurement.json").get("bom") or []}, v.data("identifiers.json") or {}
    listing = [{"part": w.part, "name": names.get(w.part, {}).get("name", publication.title), "instances": names.get(w.part, {}).get("qty", 1), "largest_mm": w.largest, "least_distance_to_edges_mm": w.edge}
               | ({"size_xyz_mm": [round(b - a, 1) for a, b in zip(boxes[w.part]["min"], boxes[w.part]["max"])]} if w.part in boxes else {}) for w in config(publication).wishes]
    order = f"Product: {publication.title}\n\nParts that may be changed:\n{json.dumps(listing, ensure_ascii=False, indent=1)}\n\nOther parts: {', '.join(z['name'] for k, z in names.items() if k not in {x['part'] for x in listing}) or 'none'}\n\nWish of the user:\n<wish>\n{text}\n</wish>"
    chain = (llm or agents.language_model(Task.PARTS)).with_structured_output(WishAnswer, method="json_schema")
    return chain.invoke([{"role": "system", "content": prompts.WISH}, {"role": "user", "content": order}])
