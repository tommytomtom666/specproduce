"""Machine park and process plan: production.json (geometry) and machine_park.yaml determine where each part is made.

Everything here is traceable rule-based calculation without a language model. Times come from the YAML and are targets, not measurements.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from django.conf import settings
from django.db import transaction
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .. import storage
from ..engine import execution, postprocessing
from ..engine import parts as library
from ..models import WorkStep, Order, Version
from ..spec.specification import PROCESS, error_text

PRESET = Path(__file__).with_name("machine_park.yaml")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MaterialGroup(Strict):
    detection: list[str] = Field(min_length=1)
    tensile_strength_mpa: float = Field(gt=0)


class Limits(Strict):
    thickness_max_mm: dict[str, float] | None = None
    materials: list[str] | None = None
    stock_sheet_mm: tuple[float, float] | None = None
    length_max_mm: float | None = None
    cross_section_max_mm: tuple[float, float] | None = None
    envelope_max_mm: tuple[float, float, float] | None = None
    diameter_max_mm: float | None = None
    bend_length_max_mm: float | None = None
    press_force_max_kn: float | None = None
    flange_min_mm: float | None = None
    mass_max_kg: float | None = None


class Duration(Strict):
    set_up_min: float = Field(default=0, ge=0)
    per_part_min: float = Field(default=0, ge=0)
    per_meter_min: float = Field(default=0, ge=0)
    per_contour_min: float = Field(default=0, ge=0)
    per_bend_min: float = Field(default=0, ge=0)


class Workstation(Strict):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,30}$")
    name: str = Field(max_length=80)
    site: str = ""
    external: bool = False
    process: list[Literal[tuple(PROCESS)]] = Field(min_length=1)
    limits: Limits = Limits()
    duration: Duration | None = None

    @property
    def process_names(self):
        return [PROCESS[v] for v in self.process]

    @property
    def material_names(self):
        return [w.capitalize() for w in self.limits.materials or []]


class MachinePark(Strict):
    example: bool = False
    material_groups: dict[str, MaterialGroup]
    workstations: list[Workstation] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent(self):
        ids = [a.id for a in self.workstations]
        if len(set(ids)) != len(ids):
            raise ValueError("Every id may occur only once")
        for a in self.workstations:
            foreign = (set(a.limits.thickness_max_mm or {}) | set(a.limits.materials or [])) - set(self.material_groups)
            if foreign:
                raise ValueError(f"{a.id}: unknown material group {', '.join(sorted(foreign))}")
        return self

    def group(self, material):
        for name, g in self.material_groups.items():
            if any(e.lower() in material.lower() for e in g.detection):
                return name
        return None

    def station(self, id_):
        return next((a for a in self.workstations if a.id == id_), None)


# ---------------------------------------------------------------- File
def park_file():
    return settings.DATA_DIR / "machine_park.yaml"


def park_text():
    d = park_file()
    return (d if d.exists() else PRESET).read_text(encoding="utf-8")


def lies_park(text) -> MachinePark:
    """Raises ValueError with a message the user understands."""
    try:
        return MachinePark.model_validate(yaml.safe_load(text))
    except yaml.YAMLError as e:
        raise ValueError(f"The YAML is not readable: {e}") from e
    except ValidationError as e:
        raise ValueError(error_text(e)) from e


def park() -> MachinePark:
    return lies_park(park_text())


# ---------------------------------------------------------------- Does a part fit on a machine?
def press_force_kn(tensile_strength, length, thickness):
    """Air bending with die width w = 8 t: F = 1.33 Rm b t² / w."""
    return 1.33 * tensile_strength * length * thickness ** 2 / (8 * thickness) / 1000


def _z(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _quantity(d):
    """Bounding dimensions in descending order, comparable for all part types."""
    t = d.get("category")
    if t in ("sheet_metal", "plate"):
        return [*d["blank"], d["thickness"]]
    if t == "profile":
        return sorted([d["length"], *d["cross_section"]], reverse=True)
    if t == "turned_part":
        return sorted([d["length"], d["diameter"], d["diameter"]], reverse=True)
    return d.get("envelope") or []


def fits(station: Workstation, process, d, material, mass, park: MachinePark) -> str | None:
    """None if the part fits, otherwise the reason."""
    g, group = station.limits, park.group(material)
    if g.thickness_max_mm is not None:
        if group not in g.thickness_max_mm:
            return f"{material} not intended"
        if d.get("thickness", 0) > g.thickness_max_mm[group]:
            return f"{_z(d['thickness'])} mm thick, allowed {_z(g.thickness_max_mm[group])}"
    if g.materials is not None and group not in g.materials:
        return f"{material} not intended"
    if g.mass_max_kg and mass > g.mass_max_kg:
        return f"{_z(mass)} kg heavy, allowed {_z(g.mass_max_kg)}"
    large = _quantity(d)
    if g.stock_sheet_mm and "blank" in d and any(x > y for x, y in zip(d["blank"], sorted(g.stock_sheet_mm, reverse=True))):
        return f"Blank {_z(d['blank'][0])} × {_z(d['blank'][1])} larger than the sheet"
    if g.length_max_mm and large and large[0] > g.length_max_mm:
        return f"{_z(large[0])} mm long, allowed {_z(g.length_max_mm)}"
    # For free-form parts the cross-section of the stock is unknown, the bounding dimension would be misleading here
    if g.cross_section_max_mm and large and d["category"] != "free" and any(x > y for x, y in zip(large[1:], sorted(g.cross_section_max_mm, reverse=True))):
        return f"Cross-section {_z(large[1])} × {_z(large[2])} too large"
    if g.envelope_max_mm and any(x > y for x, y in zip(large, sorted(g.envelope_max_mm, reverse=True))):
        return f"{' × '.join(map(_z, large))} mm does not fit in the working area"
    if g.diameter_max_mm and d.get("diameter", 0) > g.diameter_max_mm:
        return f"Ø{_z(d['diameter'])}, allowed {_z(g.diameter_max_mm)}"
    if process == "bending" and d.get("bends"):
        long_, flat = max(b["length"] for b in d["bends"]), min(b["height"] for b in d["bends"])
        if g.bend_length_max_mm and long_ > g.bend_length_max_mm:
            return f"Bend {_z(long_)} mm long, allowed {_z(g.bend_length_max_mm)}"
        if g.flange_min_mm and flat < g.flange_min_mm:
            return f"Flange {_z(flat)} mm, minimum {_z(g.flange_min_mm)}"
        force = press_force_kn(park.material_groups[group].tensile_strength_mpa, long_, d["thickness"]) if group else 0
        if g.press_force_max_kn and force > g.press_force_max_kn:
            return f"Press force {force:.0f} kN, allowed {g.press_force_max_kn:.0f}"
    return None


# ---------------------------------------------------------------- Process sequence
# Single parts name their process only as text in the specification
WORDS = (("laser", "laser_cutting"), ("bend|fold", "bending"), ("saw|blank|cut", "sawing"), ("turn", "turning"), ("mill|machin", "milling"),
         ("weld", "welding"), ("3d.print|additive|sls|fdm", "printing_3d"), ("injection", "injection_moulding"))


def sequence(d, process, text=""):
    """[(process, alternative process …)] in working order, empty if it cannot be derived."""
    if process:
        return [(v,) for v in process]
    t = d.get("category")
    if t == "sheet_metal":
        return [("laser_cutting", "water_jet_cutting")] + ([("bending",)] if d["bends"] else [])
    if t == "plate":
        return [("laser_cutting", "milling", "water_jet_cutting")]
    if t == "profile":
        return [("sawing",)] + ([("milling", "drilling")] if d["rework"] else [])
    if t == "turned_part":
        return [("turning",)]
    return [(v,) for pattern, v in WORDS if re.search(pattern, text.lower())]


def duration_min(station, d, piece):
    z = station.duration
    if not z:
        return None
    je = (z.per_part_min + z.per_meter_min * d.get("cut_length", 0) / 1000 + z.per_contour_min * d.get("contours", 0)
          + z.per_bend_min * len(d.get("bends", [])))
    return round(z.set_up_min + piece * je, 1)


DOCUMENTS = {
    "laser_cutting": ["flat_pattern_{k}_laser.dxf", "laser_{k}.dxf", "flat_pattern_{k}.pdf", "drawing_{k}.pdf"],
    "water_jet_cutting": ["flat_pattern_{k}_laser.dxf", "laser_{k}.dxf", "flat_pattern_{k}.pdf", "drawing_{k}.pdf"],
    "bending": ["flat_pattern_{k}.pdf", "drawing_{k}.pdf"],
    "sawing": ["drawing_{k}.pdf", "drawing_{k}.dxf", "cutting_plan.pdf", "part_{k}.step"],
    "provide": ["bom.csv"],
    "assembly": ["drawing.pdf", "drawing_inner.pdf", "drawing_section.pdf", "bom.csv", "model.step"],
    "checking": ["drawing.pdf", "specification.md"],
}
TITLE = {"flat_pattern_{k}_laser.dxf": "Laser DXF 1:1", "laser_{k}.dxf": "Laser DXF 1:1", "flat_pattern_{k}.pdf": "Blank with bend table", "drawing_{k}.pdf": "Part drawing",
         "drawing_{k}.dxf": "Part drawing DXF", "part_{k}.step": "3D model", "cutting_plan.pdf": "Cutting plan", "bom.csv": "Bill of materials", "drawing.pdf": "Assembly", "drawing_inner.pdf": "Assembly, open",
         "drawing_section.pdf": "Detail section", "model.step": "3D model", "specification.md": "Specification"}


def _documents(v, process, k):
    presets = DOCUMENTS.get(process) or ["drawing_{k}.pdf", "drawing_{k}.dxf", "part_{k}.step"]
    if not k and process not in ("provide", "assembly", "checking"):   # Single part: the same sheets without component number
        pairs = [("laser.dxf", "Laser DXF 1:1")] if process in ("laser_cutting", "water_jet_cutting") else []
        pairs += [("drawing.pdf", "Part drawing"), ("drawing.dxf", "Part drawing DXF"), ("model.step", "3D model")]
    else:
        pairs = [(x.replace("{k}", k), TITLE[x]) for x in presets]
    hand = postprocessing.replaced_documents(v)
    return [{"file": n, "title": t + (", changed manually" if n in hand else "")} for n, t in pairs if v.has(n)]


def own_choice_file(design):
    return design.folder / "process_plan.yaml"


def own_choice(design) -> dict:
    """Decisions by production planning, valid for all versions: {K12: {process: [...], station: {milling: BAZ-1}}}"""
    d = own_choice_file(design)
    w = yaml.safe_load(d.read_text(encoding="utf-8")) if d.exists() else None
    return w if isinstance(w, dict) else {}


def put_choice(design, part, process=None, station=None):
    w = own_choice(design)
    e = w.setdefault(part or "overall", {})
    if process is not None:
        e.pop("station", None)
        e["process"] = process
        if not process:
            e.pop("process")
    if station is not None:
        e.setdefault("station", {}).update(station)
    if not e:
        w.pop(part or "overall")
    text = "# Decisions by production planning, take precedence over the automatic derivation.\n"
    own_choice_file(design).write_text(text + yaml.safe_dump(w, allow_unicode=True, sort_keys=True), encoding="utf-8")


def plane(v: Version, qty=1, mp: MachinePark | None = None) -> dict | None:
    """Process plan of a built version. None if it has no production data yet."""
    data, spec, m = v.data("production.json"), v.data("spec.json"), v.data("measurement.json")
    if data is None or not spec or not m or not m.get("ok"):
        return None
    mp, choice = mp or park(), own_choice(v.design)
    listing = m.get("bom") or [{"id": "", "name": spec["designation"], "qty": 1, "material": spec["material"], "kind": "Made part",
                                      "mass_kg": m["metrics"]["mass_kg"]}]
    guideline = {k["id"]: k.get("process") or [] for k in spec.get("components") or []}
    # Details from the parts library apply as they are today, only the release freezes them
    bib = library.all_items(v.design.project)
    article = {k["id"]: bib[k["article"]] for k in spec.get("components") or [] if k.get("article") in bib}
    for k, t in article.items():
        guideline[k] = t.a.processing or guideline[k]
    parts, steps, nr = [], [], 10

    def step(part, alternatives, d, piece, material, mass, previous, selection):
        nonlocal nr
        possible, reasons = [], []
        for proc in alternatives:
            for a in sorted(mp.workstations, key=lambda a: a.external):
                if proc in a.process:
                    cause = fits(a, proc, d, material, mass, mp)
                    if cause:
                        reasons.append(f"{a.id}: {cause}")
                    else:
                        possible.append((proc, a))
        possible.sort(key=lambda x: x[1].external)   # stable: own workstations before subcontracting, then the order of the processes
        wished = selection.get("station", {}).get(alternatives[0])
        proc, a = next((x for x in possible if x[1].id == wished), possible[0] if possible else (alternatives[0], None))
        s = {"number": nr, "part": part["id"], "part_name": part["name"], "material": material, "process": proc, "process_name": PROCESS[proc],
             "key": alternatives[0], "station": a, "alternatives": [p for _, p in possible], "reasons": reasons, "piece": piece,
             "guideline_min": duration_min(a, d, piece) if a else None, "details": d, "documents": _documents(v, proc, part["id"]), "predecessor": previous}
        steps.append(s)
        nr += 10
        return s

    latest = []
    for z in listing:
        if z["kind"] != "Made part":
            continue
        d, selection, piece = dict(data.get(z["id"], {})), choice.get(z["id"] or "overall", {}), z["qty"] * qty
        chain = sequence(d, selection.get("process") or guideline.get(z["id"]), "" if z["id"] else spec["production"])
        own, previous, t = [], [], article.get(z["id"])
        if t:
            d |= {"article_number": t.number} | ({"purpose": t.a.purpose} if t.a.purpose else {})
        for alternatives in chain:
            s = step(z, alternatives, d, piece, z["material"], z["mass_kg"] / z["qty"], previous, selection)
            previous = [s["number"]]
            own.append(s)
        latest += previous
        parts.append(z | {"article": t, "data": d, "steps": own, "pending": not own or any(s["station"] is None for s in own), "own_choice": bool(selection)})
    if m.get("bom"):
        whole, choice_g = {"id": "", "name": spec["designation"]}, choice.get("overall", {})
        solid = {"category": "overall", "parts": sum(z["qty"] for z in listing)}
        buy = sum(z["qty"] for z in listing if z["kind"] == "Purchased part")
        overall = []
        if buy:
            fetch_it = [{"part": z["id"], "name": z["name"], "qty": z["qty"] * qty, "article_number": article[z["id"]].number if z["id"] in article else ""}
                     for z in listing if z["kind"] == "Purchased part"]
            overall.append(step(whole, ("provide",), {"category": "purchased_parts", "parts": buy, "article": fetch_it}, qty * buy, "", 0, [], choice_g))
            latest.append(overall[0]["number"])
        notes = [{"part": k, "article_number": t.number, "name": t.a.designation, "text": t.a.assembly_note} for k, t in article.items() if t.a.assembly_note]
        overall.append(step(whole, ("assembly",), solid | {"notes": notes}, qty * solid["parts"], "", 0, latest, choice_g))
        overall[-1]["piece"] = qty   # the time counts joined parts, units are reported
        overall.append(step(whole, ("checking",), solid, qty, "", m["metrics"]["mass_kg"], [overall[-1]["number"]], choice_g))
        parts.append({"id": "", "name": "Whole assembly", "qty": 1, "material": "", "data": solid, "steps": overall, "pending": any(s["station"] is None for s in overall)})
    occupancy = {}
    for s in steps:
        if s["station"]:
            b = occupancy.setdefault(s["station"].id, {"station": s["station"], "steps": 0, "piece": 0, "min": 0.0, "parts": []})
            b["steps"] += 1
            b["piece"] += s["piece"]
            b["min"] += s["guideline_min"] or 0
            b["parts"].append(s["part"] or "overall")
    ordering = [a.id for a in mp.workstations]
    return {"qty": qty, "parts": parts, "steps": steps, "pending": [t for t in parts if t["pending"]],
            "without_blank": [t for t in parts if t["data"].get("external_edited") and not v.has(f"flat_pattern_{t['id']}_laser.dxf")],
            "occupancy": sorted(occupancy.values(), key=lambda b: ordering.index(b["station"].id)), "sample_park": mp.example}


def description(d):
    """One line of dimensions for humans."""
    t = d.get("category")
    if t in ("sheet_metal", "plate"):
        b = len(d.get("bends", []))
        return f"{'Sheet' if t == 'sheet_metal' else 'Plate'} {_z(d['thickness'])} mm, blank {_z(d['blank'][0])} × {_z(d['blank'][1])}" + (f", {b} bends" if b else "")
    if t == "profile":
        return f"{_z(d['cross_section'][0])} × {_z(d['cross_section'][1])}, length {_z(d['length'])}" + (", with rework" if d["rework"] else "")
    if t == "turned_part":
        return f"Ø{_z(d['diameter'])} × {_z(d['length'])}"
    if t == "free":
        return "Bounding dimensions " + " × ".join(map(_z, d["envelope"]))
    return f"{d['parts']} parts" if "parts" in d else ""


def notes(v) -> str:
    """Feedback to the code agent: what cannot be made with the machine park?"""
    try:
        plan = plane(v)
    except ValueError:
        return ""
    if not plan:
        return ""
    z = []
    for t in plan["pending"]:
        g = [x for s in t["steps"] if s["station"] is None for x in s["reasons"]] or ["Process cannot be derived, set it in spec.json under process"]
        z.append(f"  - {t['id'] or 'Design'} {t['name']}: {'; '.join(g)}")
    return "Production: " + ("all made parts can be produced with the machine park" if not z else "no suitable workstation for\n" + "\n".join(z))


# ---------------------------------------------------------------- Release
class NotReleasable(ValueError):
    pass


def obstacles(v: Version) -> dict:
    """What stands in the way of a release: {"blocked": [...], "confirm": [...]}, each a list of {"id", "text"}.
    blocked has to be solved on the model. confirm are fixed and minimum requirements that no virtual test verifies, a person has to answer for them."""
    m = v.data("measurement.json") or {}
    blocked = []
    if v.status not in (Version.Status.DONE, Version.Status.DEVIATION) or not m.get("ok"):
        blocked.append({"id": "", "text": "The version is not finished"})
    if m.get("valid") is False:
        blocked.append({"id": "", "text": "The geometry is invalid: " + (", ".join(m.get("invalid_parts") or []) or "unknown part")})
    for p in execution.violated(m):
        value = f" (actual {_z(p['actual'])}, target {p['op']} {_z(p['target'])})" if isinstance(p.get("actual"), (int, float)) else " (no measured value)" if p["status"] == "missing" else ""
        blocked.append({"id": p["id"], "text": p["text"] + value})
    if v.open_origin():
        blocked.append({"id": "", "text": "The change behind this version has not been accepted yet"})
    a = v.data("acceptance.json")
    if a and a.get("rounds") and a.get("model") == v.fingerprint():
        blocked += [{"id": b["site"], "text": f"Critical defect from the acceptance: {b['findings']}"} for b in a["rounds"][-1]["defects"] if b["severity"] == "critical"]
    # Rows of manual changes have their own hint in the process plan (missing laser file)
    confirm = [{"id": p["id"], "text": p["text"]} for p in m.get("checks", []) if p["kind"] in "FM" and not p.get("hand") and p["status"] not in ("met", "violated", "missing", "not applicable")]
    return {"blocked": blocked, "confirm": confirm}


def release_version(v: Version, qty: int, due_date: date | None = None, confirmed=False) -> Order:
    """Freezes the process plan as a production order. From here on the terminal sees it. Only possible if every mandatory requirement is met
    and a person has confirmed those that cannot be verified virtually."""
    plan = plane(v, qty)
    if not plan:
        raise NotReleasable("This version has no production data yet. Please rebuild it first.")
    pending = obstacles(v)
    if pending["blocked"]:
        raise NotReleasable("Mandatory requirements are not met: " + "; ".join(f"{x['id']} {x['text']}".strip() for x in pending["blocked"]))
    if plan["pending"]:
        raise NotReleasable("These parts still need a workstation: " + ", ".join(t["id"] or t["name"] for t in plan["pending"]))
    if plan["without_blank"]:
        raise NotReleasable("Changed in Inventor but still without a new laser file: " + ", ".join(t["id"] for t in plan["without_blank"]))
    if pending["confirm"] and not confirmed:
        raise NotReleasable("Please confirm the requirements that the app cannot verify: " + ", ".join(x["id"] for x in pending["confirm"]))
    checksum = {}

    def doc(x):
        if x["file"] not in checksum:
            checksum[x["file"]] = hashlib.sha256(storage.read(v.folder, x["file"])).hexdigest()
        return x | {"sha256": checksum[x["file"]]}

    with transaction.atomic():
        a = Order.objects.create(number=Order.following_number(), version=v, qty=qty, due_date=due_date, confirmed=pending["confirm"])
        WorkStep.objects.bulk_create(WorkStep(
            order=a, number=s["number"], part=s["part"], part_name=s["part_name"][:120], material=s["material"][:120], process=s["process"],
            workstation=s["station"].id, workstation_name=s["station"].name, external=s["station"].external, qty=s["piece"], guideline_min=s["guideline_min"],
            details=s["details"], documents=[doc(x) for x in s["documents"]], predecessor=s["predecessor"]) for s in plan["steps"])
    return a
