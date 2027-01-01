"""Knowledge base of a project: Markdown and text files in the folder knowledge/, plus the generated design specifications."""
import re
import shutil

from ..engine import parts
from ..production import production
from ..spec import specification
from ..models import short_name

NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}\.(?:md|txt|csv|yaml)")
MAX_BYTES = 1_000_000


def listing(project):
    """[{name, title, quantity, changed}] by name. The title is the first heading."""
    out = []
    for d in sorted((project.folder / "knowledge").glob("*")):
        if d.is_file() and NAME.fullmatch(d.name):
            head = d.read_text(encoding="utf-8", errors="replace")[:2000]
            t = re.search(r"^#\s+(.+)$", head, re.M) if d.suffix == ".md" else None
            out.append({"name": d.name, "title": t[1].strip() if t else d.stem.replace("-", " ").capitalize(), "changed": d.stat().st_mtime})
    return out


def path(project, name):
    """Path to a knowledge file or ValueError. Prevents names that lead out of the folder."""
    if not NAME.fullmatch(name):
        raise ValueError("The file name may only contain lowercase letters, digits, - and _ and must end in .md, .txt, .csv or .yaml.")
    return project.folder / "knowledge" / name


def file_name(title, suffix_=".md"):
    return (short_name(title, 60) or "memo") + suffix_


def specifications(project):
    """The generated specification.md of the version in force of each design."""
    from . import specs   # needs this module indirectly
    return [(b, v) for b in project.designs.all() if (v := specs.ensure(b)) and v.has("specification.md")]


def pass_along(version):
    """Puts a snapshot of the knowledge base into the version folder for the agent. This keeps traceable what it knew."""
    dest = version.folder / "knowledge"
    dest.mkdir(exist_ok=True)
    for d in listing(version.design.project):
        shutil.copy2(version.design.project.folder / "knowledge" / d["name"], dest / d["name"])
    for b, v in specifications(version.design.project):
        if b.pk != version.design_id:
            shutil.copy2(v.folder / "specification.md", dest / f"design-{short_name(b.title)}.md")
    (version.folder / "machine_park.yaml").write_text(production.park_text(), encoding="utf-8")


def copy_in_project(source, dest):
    """Knowledge base, parts library, tools and rulebook for a project that builds on another one."""
    for name in ("knowledge", "parts", "tools"):
        if (source.folder / name).exists():
            shutil.copytree(source.folder / name, dest.folder / name, dirs_exist_ok=True)
    if (source.folder / "rulebook.yaml").exists():
        shutil.copy2(source.folder / "rulebook.yaml", dest.folder / "rulebook.yaml")


def base_design_pass_along(version, source):
    """Finished version of another design to /previous/: what has been checked and what remained open there. Missing parts go into the library."""
    spec, m = source.data("spec.json") or {}, source.data("measurement.json") or {}
    z = [f"# Result of {spec.get('designation', '')}, version {source.number}", "", "## Checks"]
    for p in m.get("checks") or []:
        value = f", {p['metric']} = {_n(p.get('actual'))}, target {p['op']} {_n(p['target'])}" if p.get("metric") else ""
        z.append(f"- {p['id']} {p['status']}{value}")
    rounds = (source.data("acceptance.json") or {}).get("rounds") or []
    if rounds and rounds[-1]["defects"]:
        z += ["", "## Reviewer findings that remained open", *[f"- {b['severity']}, {b['site']}: {b['findings']} Suggestion: {b['correction']}" for b in rounds[-1]["defects"]]]
    (version.folder / "previous" / "result.md").write_text("\n".join(z) + "\n", encoding="utf-8")
    dest = parts.basis(version.design.project)
    for number in {k.get("article") for k in spec.get("components") or []} - {None}:
        if (part := parts.find(source.design.project, number)) and not (dest / number).exists():
            shutil.copytree(part.folder, dest / number)


# ---------------------------------------------------------------- Design specification
def _s(x):
    return str(x).replace("|", "\\|").replace("\n", " ")


def _tab(head, item_rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(_s(c) for c in z) + " |" for z in item_rows])


def _n(x):
    return f"{x:.4g}" if isinstance(x, (int, float)) else "–"


def write_specification(v):
    """specification.md: readable version from spec.json, measurement and process plan."""
    s, m = v.data("spec.json"), v.data("measurement.json")
    try:
        plan = production.plane(v)
    except ValueError:   # Machine park currently faulty, the specification should still be created
        plan = None
    result = {"manual": "check yourself", "visual check": "check visually", "trial": "physical test needed", "missing": "no measured value"}
    t = [f"# {s['designation']}", f"Generated automatically from version {v.number}. Please make changes to the design, not in this file.", s["dest"], "## Requirements",
         _tab(["No.", "Requirement", "Type", "Level", "Target", "Actual", "Result"], [
             [p["id"], p["text"], p["kind"], " ".join(filter(None, (p.get("level"), p.get("reference")))) or "–", f"{p['op']} {_n(p['target'])}" if "metric" in p else "–", _n(p.get("actual")), result.get(p["status"], p["status"])] for p in m["checks"]]),
         "## Parameter", _tab(["Name", "Meaning", "Value", "from", "to", "Unit"], [
             [f"`{p['name']}`", p["description"], _n(p["value"]), _n(p["min"]), _n(p["max"]), p.get("unit", "mm")] for p in s["parameter"]])]
    if s.get("main_dimensions"):
        t += ["## Main and interface dimensions", _tab(specification.DIMENSION_HEAD, specification.dimension_rows(specification.load(v.text("spec.json"))))]
    if s.get("assumptions"):
        t += ["## Assumptions", "\n".join(f"- {a}" for a in s["assumptions"])]
    if s.get("notes"):
        t += ["## Notes", "\n".join(f"- {a}" for a in s["notes"])]
    buy = [z for z in m.get("bom") or [] if z["kind"] == "Purchased part"]
    if plan:
        t.append("## Made parts" if m.get("bom") else "## Production")
        if plan["sample_park"]:
            t.append("The machine park still contains sample values. Workstations and times are therefore only an illustration.")
        for x in plan["parts"]:
            if m.get("bom") and not x["id"]:
                continue
            t.append(f"### {x['id']} {x['name']}".replace("###  ", "### "))
            item_rows = [f"- Quantity: {x['qty']}", *([f"- Article number: {x['article'].number}"] if x["article"] else []), f"- Material: {x['material']}", f"- Dimensions: {production.description(x['data'])}", f"- Mass per piece: {_n(x['mass_kg'] / x['qty'])} kg"]
            for a in x["steps"]:
                item_rows.append(f"- {a['process_name']}: " + (f"{a['station'].name} ({a['station'].id})" if a["station"] else "no suitable workstation"))
            if not x["steps"]:
                item_rows.append("- Production: process not yet defined")
            t.append("\n".join(item_rows))
    article = parts.all_items(v.design.project)
    in_use = [(z["id"], article[z["article"]].a) for z in m.get("bom") or [] if z.get("article") in article]
    if notes := [f"- {k} {a.designation} ({a.article_number}): {' '.join(x for x in (a.purpose, a.assembly_note) if x)}" for k, a in in_use if a.purpose or a.assembly_note]:
        t += ["## Use and assembly", "From the parts library of the project.", "\n".join(notes)]
    if buy:
        t += ["## Purchased parts", _tab(["Part", "Description", "Article number", "Qty", "Material"], [[z["id"], z["name"], z.get("article") or "–", z["qty"], z["material"]] for z in buy])]
    (v.folder / "specification.md").write_text("\n\n".join(t) + "\n", encoding="utf-8")
