"""Changes to a finished design, one after another through the same loop as in OpenSpec: describe, specify, review, build, accept.

For what no slider of the configurator can do, such as a flat roof for a weatherproof unit or an intake through ceiling and roof. A change is a folder
openspec/changes/<change>/ in the project:

change.yaml      title, wish, design, state and the questions already answered
proposal.md      why, what changes, what is explicitly not part of it
design.md        how: concept, interfaces to what exists, calculations, decisions
tasks.md         steps with boxes, the code agent ticks them off
delta.yaml       what is added, modified and removed in spec.json. This is what counts, specs/ is generated from it
questions.yaml   what the agent could not know, each with the assumption it works with until answered
specs/<design>/spec.md   the changed requirements in the format of OpenSpec

A version with the field change implements it. Nothing is built before the user has approved the change. Once accepted, the specification of this version
is in force, tools move into the tool folder, and the folder moves to changes/archive/<date>-<change>/.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import circuit, configurator, controls, execution, extract, parts, postprocessing, rulebook, software, specification, specs, toolbox
from .models import Design, Version, short_name

S = Version.Status
DOCUMENTS = ("proposal.md", "design.md", "tasks.md", "delta.yaml", "questions.yaml")
FIELDS = {"parameter": "Parameter", "main_dimensions": "Main dimension", "subassemblies": "Subassembly", "components": "Component", "requirements": "Requirement"}
TASK = re.compile(r"(?m)^(\s*- \[)([ xX])(\] (\d+(?:\.\d+)*)[ .])(.*)$")


# ---------------------------------------------------------------- Schema of delta.yaml and questions.yaml
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Entries(Strict):
    parameter: list[specification.Parameter] = []
    main_dimensions: list[specification.MainDimension] = []
    subassemblies: list[specification.Subassembly] = []
    components: list[specification.Component] = []
    requirements: list[specification.Requirement] = []


class Removed(Strict):
    parameter: list[str] = []
    main_dimensions: list[str] = []
    subassemblies: list[str] = []
    components: list[str] = []
    requirements: list[str] = []
    sections: list[Literal["electronics", "software"]] = Field(default=[], description="Only if the whole section is dropped")
    assumptions: list[str] = Field(default=[], description="Word for word, assumptions that no longer hold")
    notes: list[str] = Field(default=[], description="Word for word, notes that are settled")


class Delta(Strict):
    added: Entries = Field(default=Entries(), description="New entries with numbers that do not exist yet")
    modified: Entries = Field(default=Entries(), description="Existing entries, each complete in its new state, not only the changed field")
    removed: Removed = Field(default=Removed(), description="Numbers or names of dropped entries")
    electronics: specification.Electronics | None = Field(default=None, description="The complete section in its new state, if the change adds electronics or alters them")
    software: specification.Software | None = Field(default=None, description="The complete section in its new state, if the change adds software or alters it")
    rules: list[rulebook.Rule] = Field(default=[], description="New or changed design rules for the rulebook, such as: weatherproof, then a roof")
    assumptions: list[str] = Field(default=[], description="Additional assumptions")
    notes: list[str] = Field(default=[], description="Additional notes and warnings")

    def empty(self):
        return not any(self.model_dump()[k] for k in ("rules", "assumptions", "notes", "electronics", "software")) and not any(any(d.values()) for d in (self.added.model_dump(), self.modified.model_dump(), self.removed.model_dump()))


class Question(Strict):
    question: str = Field(min_length=5, max_length=400)
    assumption: str = Field(max_length=400, description="What the change works with as long as nobody answers")


class Questions(Strict):
    questions: list[Question] = Field(default=[], max_length=6)


def _yaml(text, class_, name):
    try:
        return class_.model_validate(yaml.safe_load(text) or {})
    except yaml.YAMLError as e:
        raise ValueError(f"{name} is not readable: {e}") from e
    except ValidationError as e:
        raise ValueError(f"{name}:\n" + specification.error_text(e).replace("Value error, ", "")) from e


def dump(data) -> str:
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=140)


# ---------------------------------------------------------------- Folder of a change
def root(project) -> Path:
    return specs.basis(project) / "changes"


def _by_name(project, name) -> Path | None:
    if (d := root(project) / name).is_dir():
        return d
    return next((d for d in (root(project) / "archive").glob(f"????-??-??-{name}")), None)


def folder(v) -> Path:
    """Where the documents are, open or archived. Before the first save it is the open folder."""
    return _by_name(v.design.project, v.change) or root(v.design.project) / v.change


def text(v, name) -> str:
    d = folder(v) / name
    return d.read_text(encoding="utf-8") if d.exists() else ""


def head(v) -> dict:
    try:
        return yaml.safe_load(text(v, "change.yaml")) or {}
    except yaml.YAMLError:
        return {}


def is_open(v) -> bool:
    return bool(v.change) and (root(v.design.project) / v.change).is_dir()


def open_origin(v):
    """The version waiting to be accepted that this one is or, as a variant of the configurator, comes from: an open change or a proposal. Otherwise None."""
    while v:
        if v.change:
            return v if is_open(v) else None
        if v.to_accept:
            return v
        v = v.predecessor if v.only_parameter else None
    return None


def accepted(design):
    """Latest finished version that customers, production and later versions may build on: the one in force or a variant of it."""
    force = specs.valid(design)
    return next((v for v in design.versions.filter(status__in=[S.DONE, S.DEVIATION], for_order=False).order_by("-number") if follows(v, force)), None)


def follows(v, force) -> bool:
    """Is it the version in force or a variant of it?"""
    root = v
    while root.only_parameter and not root.to_accept and root.predecessor and root != force:
        root = root.predecessor
    return root == force or not force and not open_origin(v)


def manual_work(v):
    """Holes placed by hand and permitted deviations from an original belong to variants that are not the specification. They move along from the latest one."""
    if latest := accepted(v.design):
        shutil.rmtree(v.folder / "hand", ignore_errors=True)
        (v.folder / "hand.json").unlink(missing_ok=True)
        postprocessing.adopt(latest.folder, v.folder)
        for d in (v.folder / "original" / "exceptions.json",):
            if d.parent.is_dir() and (latest.folder / "original" / d.name).exists():
                shutil.copy2(latest.folder / "original" / d.name, d)


def write(v, name, content):
    """The project folder counts, the version keeps a copy for the agent and as a record."""
    for d in (root(v.design.project) / v.change, v.folder / "change"):
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(content, encoding="utf-8")


def _update_head(v, **fields):
    write(v, "change.yaml", dump(head(v) | fields))


def delta(v, basis=None) -> Delta:
    d = (basis or folder(v)) / "delta.yaml"
    return _yaml(d.read_text(encoding="utf-8") if d.exists() else "", Delta, "delta.yaml")


def questions(v, basis=None) -> list[dict]:
    d = (basis or folder(v)) / "questions.yaml"
    return _yaml(d.read_text(encoding="utf-8") if d.exists() else "", Questions, "questions.yaml").model_dump()["questions"]


def tasks(raw: str) -> list[dict]:
    return [{"number": m[4], "text": m[5].strip(), "done": m[2] != " "} for m in TASK.finditer(raw)]


def _title(wish):
    first = re.split(r"[.!?\n]", wish.strip())[0].strip()
    return first if len(first) <= 70 else first[:70].rsplit(" ", 1)[0]


def create(design, wish: str, title: str = "") -> Version:
    """New change on the specification in force. Nothing runs yet."""
    from . import workflow
    base = specs.ensure(design)
    if not base:
        raise ValueError("A change needs a finished design.")
    title = title.strip()[:80] or _title(wish)
    name, stem, n = short_name(title) or "change", short_name(title) or "change", 2
    while _by_name(design.project, name) or design.project.designs.filter(versions__change=name).exists():
        name, n = f"{stem}-{n}", n + 1
    v = workflow.create_version(design, wish, base, change=name, release_needed=True, web_research=base.web_research)
    write(v, "change.yaml", dump({"title": title, "wish": wish, "design": design.title, "base_version": base.number, "state": "open", "created": date.today().isoformat(), "answers": []}))
    return v


BLANK = {
    "proposal.md": "## Why\n\n{wish}\n\n## What Changes\n\n- \n\n## Not Included\n\n- \n\n## Impact\n\n- Affected subassemblies: \n",
    "design.md": "## Concept\n\n\n## Interfaces to what exists\n\n\n## Calculations\n\n\n## Decisions\n\n",
    "tasks.md": "## 1. Build\n\n- [ ] 1.1 \n\n## 2. Check\n\n- [ ] 2.1 Build and measure every scenario\n",
    "delta.yaml": "added:\n  parameter: []\n  components: []\n  requirements: []\nmodified: {}\nremoved: {}\n"}


def by_hand(v):
    """Empty documents for people who specify themselves or with another tool."""
    for name, content in BLANK.items():
        write(v, name, content.replace("{wish}", v.instruction))
    Version.objects.filter(pk=v.pk).update(status=S.RELEASE)


# ---------------------------------------------------------------- Merging
def _key(x):
    return x.get("id") or x["name"]


def merge(raw: dict, d: Delta, base: dict | None = None) -> dict:
    """spec.json with the change. base is the specification the change was written for, if another one is in force by now. ValueError names every conflict."""
    out, f = dict(raw), []
    added, modified, removed = d.added.model_dump(), d.modified.model_dump(), d.removed.model_dump()
    for field, title in FIELDS.items():
        now = {_key(x): x for x in raw.get(field) or []}
        was = {_key(x): x for x in (base or raw).get(field) or []}
        for x in added[field]:
            if _key(x) in now:
                f.append(f"{title} {_key(x)} is added but already exists")
        for x in [*map(_key, modified[field]), *removed[field]]:
            if x not in now:
                f.append(f"{title} {x} is modified or removed but does not exist")
            elif now[x] != was.get(x):
                f.append(f"{title} {x} was changed by another change in the meantime. Please have this change revised")
        new = {_key(x): x for x in modified[field]}
        out[field] = [new.get(k, x) for k, x in now.items() if k not in removed[field]] + added[field]
    for section in ("electronics", "software"):
        new = getattr(d, section)
        if new or section in d.removed.sections:
            if base and (base.get(section) or None) != (raw.get(section) or None):
                f.append(f"The section {section} was changed by another change in the meantime. Please have this change revised")
            out[section] = new.model_dump() if new else None
    for field, more in (("assumptions", d.assumptions), ("notes", d.notes)):
        existing = raw.get(field) or []
        if unknown := [x for x in removed[field] if x not in existing]:
            f.append(f"{field}: not found word for word: {unknown[0][:80]!r}")
        out[field] = [x for x in existing if x not in removed[field]] + [x for x in more if x not in existing]
    if f:
        raise ValueError("\n".join(f))
    return out


def with_rules(existing: list[dict], d: Delta) -> list[dict]:
    new = {r.id: r.model_dump() for r in d.rules}
    return [new.pop(r["id"], r) for r in existing] + list(new.values())


def _in_force(v):
    """(version whose specification is in force, its spec.json, the one the change was written for or None if it is the same)"""
    now = specs.ensure(v.design) or v.predecessor
    return now, now.data("spec.json"), v.predecessor.data("spec.json") if v.predecessor and now.pk != v.predecessor_id else None


def check(v, basis=None) -> tuple[list[str], list[str], dict | None]:
    """(errors, notes, merged specification): can the change be built like this?"""
    basis = basis or folder(v)
    try:
        d = delta(v, basis)
        questions(v, basis)
        _, raw, other = _in_force(v)
        merged = merge(raw, d, other)
    except ValueError as e:
        return str(e).splitlines(), [], None
    if d.empty():
        return ["delta.yaml is still empty: what is added, modified or removed?"], [], None
    try:
        s = specification.load(json.dumps(merged))
    except ValueError as e:
        return ["With this change spec.json would be invalid:", *specification.error_text(e).splitlines()], [], None
    f, h = s.v_model()
    f += s.interfaces() if raw.get("main_dimensions") else []
    pf, ph = parts.check(merged, parts.all_items(v.design.project))
    rf, rh = rulebook.check_specification(with_rules(rulebook.for_(v.design), d), merged)
    f, h = [*f, *pf, *rf], [*h, *ph, *rh]
    f += specification.untested_options(merged, raw)
    for name in ("proposal.md", "tasks.md"):
        if not (basis / name).exists() or not (basis / name).read_text(encoding="utf-8").strip():
            f.append(f"{name} is missing")
    if (basis / "tasks.md").exists() and not tasks((basis / "tasks.md").read_text(encoding="utf-8")):
        f.append("tasks.md contains no steps. Write them as: - [ ] 1.1 Text")
    return f, h, merged


def delta_md(v) -> str:
    """The changed requirements in the format of OpenSpec, generated from delta.yaml."""
    d, now = delta(v), _in_force(v)[1]
    known = {a["id"]: a for a in now["requirements"]}
    param = [*now["parameter"], *d.added.model_dump()["parameter"]]
    out = []
    for title, listing in (("ADDED", d.added.model_dump()["requirements"]), ("MODIFIED", d.modified.model_dump()["requirements"])):
        if listing:
            out += [f"## {title} Requirements", *[specs.requirement_md(a, param) for a in listing]]
    if gone := [known[x] for x in d.removed.requirements if x in known]:
        out += ["## REMOVED Requirements", *[f"### Requirement: {a['id']} {' '.join(a['text'].split())[:110]}\n**Reason**: see proposal.md\n**Migration**: none" for a in gone]]
    return "\n\n".join(out) + "\n"


def _generate_specs(v):
    try:
        write(v, f"specs/{specs.folder(v.design).name}/spec.md", delta_md(v))
    except ValueError:   # delta.yaml is not readable yet, the check says so
        pass


def store(v, name, content):
    """Saves a document edited by the user. ValueError if it is a YAML file with errors, then nothing is saved."""
    content = content.replace("\r\n", "\n")
    if name == "delta.yaml":
        _yaml(content, Delta, name)
    elif name == "questions.yaml":
        _yaml(content, Questions, name)
    elif name not in DOCUMENTS:
        raise ValueError("Unknown document")
    write(v, name, content)
    _generate_specs(v)


def fetch(v):
    """After the agent has worked in the version folder: its documents into the project folder."""
    for name in DOCUMENTS:
        if v.has(f"change/{name}"):
            write(v, name, v.text(f"change/{name}"))
    _generate_specs(v)


def answer(v, answers: list[dict], remark: str):
    """Keeps answers and remarks for the next pass of the agent."""
    new = [a for a in answers if a["answer"].strip()] + ([{"question": "", "answer": remark.strip()}] if remark.strip() else [])
    if not new:
        raise ValueError("Please answer at least one question or write what should be different.")
    _update_head(v, state="open", answers=[*(head(v).get("answers") or []), *new])


# ---------------------------------------------------------------- What the agents get
def order(v, moved="") -> str:
    """Task for the agent that specifies the change. moved comes from rebase()."""
    h, base = head(v), v.predecessor
    t = [f"The user wants this change to a finished design:\n\n{v.instruction}"]
    if v.has("change/delta.yaml") and h.get("answers"):
        t.append("You have already specified it, your documents are in /change/. The user has answered. Revise the documents with spots_change where the answers require it, "
                 "turn answered assumptions into requirements with source User, and remove answered questions from questions.yaml:")
    if h.get("answers"):
        t.append("\n".join(f"- {a['question']} {a['answer']}".replace("-  ", "- ") for a in h["answers"]))
    if moved:
        t.append(moved)
    t.append("# The design in force\n## Specification without variants and evaluation\n" + json.dumps(extract._spec_short(base.data("spec.json")), **extract.COMPACT)
             + "\n\n## analysis.md\n" + base.text("analysis.md") + extract.rule_part(v) + "\n\n## Outline of the code\n" + extract.outline_(base.text("model.py")))
    t.append("## Tools of the project\n" + (toolbox.overview(v.folder) or "None yet."))
    return "\n\n".join(t)


def for_code(v) -> str:
    """Addition to every step of the code agent. Empty if the version does not implement a change."""
    if not v.change:
        return ""
    return (f"\n\n# This version implements the change “{head(v).get('title', '')}”, approved by the user\n## proposal.md\n{text(v, 'proposal.md')}\n\n## design.md\n{text(v, 'design.md')}\n\n"
            f"## tasks.md\n{text(v, 'tasks.md')}\n\nWork through the open tasks that belong to this step and tick them off with tasks_done as soon as they are really finished. "
            "With the nominal parameters the model stays as it was, unless the change says otherwise. Build every configuration from the scenarios with trial and check it before you finish: "
            "the app builds and measures all of them in the full run. After model_build, model_inspect shows each of them with configuration."
            + (f"\n\n/{BEFORE} is the code of this change from an earlier build on an older state of the design. Take over what still fits." if v.has(BEFORE) else ""))


def _request(v):
    """What the user asked for with this version, in one line."""
    return " ".join((f"{head(v).get('title', '')}: {v.instruction}" if v.change else v.instruction).split())[:600]


def for_reviewer(v) -> str:
    """Addition to the task of every reviewer: what has been agreed since the first description, and the approved change itself."""
    earlier, p, t = [], v.predecessor, ""
    while p and p.predecessor_id:
        if not p.only_parameter or p.to_accept:
            earlier.append(_request(p))
        p = p.predecessor
    if earlier:
        t += "\n\nSince the task was written, the user has accepted these changes. Where they differ from the task, they apply:\n" + "\n".join(f"- {x}" for x in reversed(earlier))
    if v.change:
        t += (f"\n\n# The change under review, approved by the user\n## proposal.md\n{text(v, 'proposal.md')}\n\n## design.md\n{text(v, 'design.md')}\n\n## What changes in the specification\n"
              + "\n".join(f"- {r['kind']} {r['title']} {r['id']}: {r['text']}" + "".join(f" [{x}]" for x in r.get("lines") or []) for r in rows(v)))
        if answers := head(v).get("answers"):
            t += "\n\n## Answers of the user\n" + "\n".join(f"- {a['question']} {a['answer']}".replace("-  ", "- ") for a in answers)
        t += "\n\nFirst check whether the change is implemented as approved, then whether anything else broke in the process."
    return t + "\n\nThe approved /spec.json is binding. What it says differently from the task is not a defect."


def supplement_electronics(v, section: dict, remark: str):
    """The electronics agent has added a forgotten device."""
    raw = delta(v).model_dump()
    raw["electronics"] = section
    raw["notes"].append(remark)
    write(v, "delta.yaml", dump(raw))
    _generate_specs(v)


def tick(v, numbers: list[str]) -> list[str]:
    """Ticks off tasks. Returns the numbers that do not exist."""
    raw, known = text(v, "tasks.md"), {t["number"] for t in tasks(text(v, "tasks.md"))}
    write(v, "tasks.md", TASK.sub(lambda m: f"{m[1]}x{m[3]}{m[5]}" if m[4] in numbers else m[0], raw))
    return [n for n in numbers if n not in known]


def supplement(v, component: dict, subassembly: str, remark: str):
    """The code agent has added a forgotten component. It becomes part of the change, so that the user sees it before accepting."""
    raw, sub = delta(v).model_dump(), next(b for b in v.data("spec.json")["subassemblies"] if b["id"] == subassembly)
    raw["added"]["components"].append(component)
    if own := next((b for kind in ("added", "modified") for b in raw[kind]["subassemblies"] if b["id"] == subassembly), None):
        own["components"] = sub["components"]
    else:
        raw["modified"]["subassemblies"].append(sub)
    raw["notes"].append(remark)
    write(v, "delta.yaml", dump(raw))
    _generate_specs(v)


# ---------------------------------------------------------------- Approve, accept, discard
BEFORE = "built_before.py"
KEEP = {"previous", "change", "knowledge", "parts", "presets", "tools", "blocks", toolbox.STATE, "original", "machine_park.yaml", "hand", "hand.json", BEFORE, circuit.FILE, software.FOLDER}


def rebase(v) -> str:
    """If another specification has come into force since the change was written: continue on its model. Returns what the specifying agent has to know, otherwise ""."""
    now, raw, other = _in_force(v)
    if not other:
        return ""
    try:
        merge(raw, delta(v), other)
        conflicts = ""
    except ValueError as e:
        conflicts = "\nThese conflicts have to be solved:\n" + str(e)
    (v.folder / "previous").mkdir(exist_ok=True)
    for name in ("analysis.md", "spec.json", "model.py"):
        shutil.copy2(now.folder / name, v.folder / "previous" / name)
    for name in (circuit.FILE, software.FOLDER):
        old = v.folder / "previous" / name
        shutil.rmtree(old) if old.is_dir() else old.unlink(missing_ok=True)
    controls.adopt(now.folder, v.folder / "previous")
    toolbox.adopt(now.folder, v.folder)
    toolbox.pass_along(v)
    v.predecessor = now
    v.save(update_fields=["predecessor"])
    _update_head(v, base_version=now.number)
    return ("Since the change was written, another specification has come into force. The design below is the new state. Every entry under modified has to contain the new state of the design "
            "plus this change, nothing that was accepted may get lost." + conflicts)


def reopen(v):
    """A change that is already built goes back to the review, to revise it or because another one was accepted in the meantime. Its documents stay, its code is kept as a template."""
    if not is_open(v) or v.running or head(v).get("state") != "approved":
        raise ValueError("Only an open change that has been approved and is not running can be built again.")
    from . import conversation
    conversation.forget(v)
    _clean_configurator(v)
    Version.objects.filter(pk__in=[x.pk for x in _variants(v)[1:]]).update(status=S.REJECTED)
    if v.has("model.py"):
        (v.folder / "model.py").replace(v.folder / BEFORE)
    for d in v.folder.iterdir():
        if d.name not in KEEP:
            shutil.rmtree(d) if d.is_dir() else d.unlink()
    write(v, "tasks.md", TASK.sub(lambda m: f"{m[1]} {m[3]}{m[5]}", text(v, "tasks.md")))
    _update_head(v, state="open")
    Version.objects.filter(pk=v.pk).update(status=S.RELEASE, error="", stop=False)


def apply(v):
    """The user has approved the change: its specification becomes the task of stage 2. ValueError if it cannot be built like this."""
    if f := check(v)[0]:
        raise ValueError("\n".join(f))
    rebase(v)
    now, raw, _ = _in_force(v)
    d = delta(v)
    _update_head(v, state="approved")
    (v.folder / "spec.json").write_text(json.dumps(merge(raw, d), ensure_ascii=False, indent=2), encoding="utf-8")
    (v.folder / "analysis.md").write_text(specification.tables_remove(now.text("analysis.md")).rstrip() + f"\n\n## Change: {head(v).get('title', v.change)}\n\n{v.instruction}\n\n"
                                          + re.sub(r"(?m)^(#+) ", r"#\1 ", text(v, "design.md")).strip() + "\n", encoding="utf-8")
    rulebook.write(v.folder, with_rules(rulebook.for_(v.design), d))
    manual_work(v)


def after_build(v):
    """The configurator gets the new options as a group and the scenarios that only switch options as presets, so that the change can be tried out before it is accepted."""
    d, spec, title = delta(v), v.data("spec.json"), head(v).get("title", v.change)
    new = {p.name: p.value for p in d.added.parameter}
    try:
        k = configurator.load(v.design, spec)
    except ValueError:   # a faulty file stays as the user left it, the page reports it
        return
    if k.groups and k.groups[-1].name == configurator.NEW:
        k.groups[-1].name = title[:60]
    known, options = {x.name for x in k.presets}, {p["name"] for p in spec["parameter"] if configurator.is_option(p)}
    for a in d.added.requirements:
        for s in a.scenarios:
            if s.name[:60] not in known and set(s.when) <= options:
                k.presets.append(configurator.Preset(name=s.name[:60], values=new | s.when))
                known.add(s.name[:60])
    configurator.file(v.design).write_text(configurator.as_text(k), encoding="utf-8")


def _archive(v, state, **fields):
    _update_head(v, state=state, finished=date.today().isoformat(), **fields)
    start, dest = root(v.design.project) / v.change, root(v.design.project) / "archive" / f"{date.today().isoformat()}-{v.change}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(start, dest)
    return dest


def accept(v) -> list[str]:
    """The specification of this version is in force from now on. Returns what else happened."""
    if not (is_open(v) or v.to_accept) or v.status not in (S.DONE, S.DEVIATION):
        raise ValueError("Only an open change with a finished model can be accepted.")
    if stale(v):
        raise ValueError("Another change was accepted in the meantime. Please build this change again so that both are in the model.")
    if v.to_accept:
        done = toolbox.promote(v)
        Version.objects.filter(pk=v.pk).update(to_accept=False)
        v.to_accept = False
        if v.only_parameter:   # uploaded code brings its own name along
            Design.objects.filter(pk=v.design_id).update(title=v.data("spec.json")["designation"])
            v.design.refresh_from_db()
        specs.publish(v)
        for x in (*done, "Accepted. The specification of this version is now in force."):
            v.log(3, x)
        return done
    d, done = delta(v), []
    if d.rules:
        book = rulebook.load(v.design.project)
        book.rules = rulebook.Rulebook.model_validate({"rules": with_rules([r.model_dump() for r in book.rules], d)}).rules
        rulebook.save(v.design.project, book)
        done.append("Rulebook extended: " + ", ".join(r.id for r in d.rules))
    done += toolbox.promote(v)
    open_points = [f"{p['id']} {p['text']}" for p in execution.violated(v.data("measurement.json") or {})]
    _archive(v, "accepted", version=v.number, open_points=open_points, open_tasks=[t["number"] for t in tasks(text(v, "tasks.md")) if not t["done"]])
    specs.publish(v)
    for x in done:
        v.log(3, x)
    v.log(3, "Change accepted. Its specification is now in force.")
    return done


def stale(v) -> bool:
    """Has another specification come into force since this version was started?"""
    now = specs.valid(v.design)
    return bool(now) and now.pk != v.predecessor_id


def _variants(v) -> list:
    """The version and everything the configurator made from it."""
    variants, pending = [v], [v.pk]
    while pending:
        more = list(v.design.versions.filter(predecessor_id__in=pending, only_parameter=True))
        variants, pending = variants + more, [x.pk for x in more]
    return variants


def discard(v):
    """The change is dropped, its model and all variants made from it no longer appear in the configurator."""
    if not (is_open(v) or v.to_accept) or v.running:
        raise ValueError("Only an open change that is not running can be discarded.")
    Version.objects.filter(pk__in=[x.pk for x in _variants(v)]).update(status=S.REJECTED, to_accept=False)
    if v.change:
        _clean_configurator(v)
        _archive(v, "discarded")


def _clean_configurator(v):
    """Takes the options and presets of a change out of the configurator again."""
    d = _yaml_or_none(v)
    names = {s.name[:60] for a in d.added.requirements for s in a.scenarios} if d else set()
    f = configurator.file(v.design)
    if names and f.exists():
        try:
            k = configurator.lies(f.read_text(encoding="utf-8"))
        except ValueError:
            return
        new = {p.name for p in d.added.parameter}
        k.presets = [x for x in k.presets if x.name not in names]
        for g in k.groups:
            g.fields = [x for x in g.fields if x.parameter not in new]
        k.groups = [g for g in k.groups if g.fields]
        f.write_text(configurator.as_text(k), encoding="utf-8")


# ---------------------------------------------------------------- Proposals: notes, larger change, new code
def propose(design, basis, instruction, **fields) -> Version:
    """New version that does not go through the documents of a change, but only counts once it is accepted, too. It has to build on the version in force, otherwise
    accepted changes would get lost or the dimensions of a variant would become the standard. ValueError says where to start."""
    from . import workflow
    force = specs.ensure(design)
    if force and basis.pk != force.pk:
        raise ValueError(f"This only works on version {force.number}, whose specification is in force. Version {basis.number} is a variant, an older state or not accepted yet.")
    v = workflow.create_version(design, instruction, basis, to_accept=bool(force), **fields)
    manual_work(v)
    return v


def can_repeat(v) -> bool:
    return v.to_accept and not v.only_parameter   # uploaded code has to be adapted by whoever wrote it


def repeat(v) -> tuple[Version, int]:
    """The same request on the specification that is in force by now. Returns (new version, stage to start with). The old proposal is discarded."""
    from . import memos
    if not can_repeat(v) or v.running:
        raise ValueError("This version cannot be built again.")
    force = specs.valid(v.design)
    if v.targeted:
        listing = memos.lies(json.dumps(v.data("memos.json")["memos"]), force.data("spec.json"))
        n = propose(v.design, force, v.instruction, targeted=True, web_research=v.web_research)
        memos.keep(n, listing)
        stage = 2
    elif v.has("previous/spec.json"):
        n, stage = propose(v.design, force, v.instruction, release_needed=v.release_needed, web_research=v.web_research), 1
    else:
        n, stage = specs.rebuild(v.design), 2
    discard(v)
    return n, stage


def proposal_rows(v) -> list[dict]:
    """What a proposal changes in the specification in force, in the same rows as a change."""
    base = v.predecessor and v.predecessor.data("spec.json")
    try:
        old, new = (specification.load(json.dumps(x)).model_dump() for x in (base, v.data("spec.json")))
    except (ValueError, TypeError):
        return []
    d = {"added": {}, "modified": {}, "removed": {}}
    for field in FIELDS:
        a, b = ({_key(x): x for x in s[field]} for s in (old, new))
        d["added"][field] = [x for k, x in b.items() if k not in a]
        d["modified"][field] = [x for k, x in b.items() if k in a and a[k] != x]
        d["removed"][field] = [k for k in a if k not in b]
    for section in ("electronics", "software"):
        if old[section] != new[section]:
            if new[section]:
                d[section] = new[section]
            else:
                d["removed"].setdefault("sections", []).append(section)
    for field in ("assumptions", "notes"):
        d[field] = [x for x in new[field] if x not in old[field]]
        d["removed"][field] = [x for x in old[field] if x not in new[field]]
    return _rows(Delta.model_validate(d), old)


def _yaml_or_none(v):
    try:
        return delta(v)
    except ValueError:
        return None


# ---------------------------------------------------------------- Lists for the pages
def listing(project, design=None) -> dict:
    """{"open": [...], "archive": [...]}, each {version, title, state, url}. Proposals only appear as long as they are open."""
    out = {"open": [], "archive": []}
    for v in Version.objects.filter(design__project=project, to_accept=True).select_related("design").order_by("-pk"):
        if design is None or v.design_id == design.pk:
            out["open"].append({"v": v, "title": title(v), "state": "open", "url": url(v)})
    for v in Version.objects.filter(design__project=project).exclude(change="").select_related("design").order_by("-pk"):
        if design is None or v.design_id == design.pk:
            h = head(v)
            out["open" if is_open(v) else "archive"].append({"v": v, "title": h.get("title", v.change), "state": h.get("state", ""), "finished": h.get("finished", ""), "url": url(v)})
    return out


def title(v) -> str:
    return head(v).get("title", v.change) if v.change else _title(v.instruction.removeprefix("Notes on the model:\n"))


def url(v) -> str:
    return f"/version/{v.pk}/change" if v.change else f"/design/{v.design_id}/?v={v.number}"


def rows(v) -> list[dict]:
    """The delta in readable rows for the review: [{kind, title, id, text, lines, fields}]"""
    d = _yaml_or_none(v)
    # Once accepted, the change is part of the specification in force: compare with what it was built on
    return _rows(d, _in_force(v)[1] if is_open(v) or not v.predecessor else v.predecessor.data("spec.json")) if d else []


def _section_rows(d: Delta, now: dict) -> list[dict]:
    """Electronics and software, one row per device, line, voltage, function and setting that is new, changed or gone."""
    say = {"rails": ("Voltage", lambda x: f"{x['voltage_v']:g} V, at most {x['max_a']:g} A, from {x['source']}"),
           "devices": ("Device", lambda x: f"{x['name']}" + (f", sits in {x['component']}" if x["component"] else "") + (f", up to {x['peak_ma']:g} mA" if x["peak_ma"] else "")),
           "signals": ("Signal", lambda x: f"{x['description']} ({x['pin']}, {x['device']})"), "functions": ("Function", lambda x: f"{x['name']}: {x['behaviour']}"),
           "settings": ("Setting", lambda x: f"{x['description']}: {x['value']:g} {x['unit']} ({x['min']:g} to {x['max']:g})")}
    out = []
    for section, fields in (("electronics", ("rails", "devices", "signals")), ("software", ("functions", "settings"))):
        new = getattr(d, section)
        if not new and section not in d.removed.sections:
            continue
        for field in fields:
            a, b = ({_key(x): x for x in (s or {}).get(field) or []} for s in (now.get(section), new and new.model_dump()))
            title, text = say[field]
            out += [{"kind": "modified" if k in a else "added", "title": title, "id": k, "text": text(x), "fields": ", ".join(f.replace("_", " ") for f in x if k in a and a[k].get(f) != x[f])} for k, x in b.items() if a.get(k) != x]
            out += [{"kind": "removed", "title": title, "id": k, "text": x.get("name", ""), "fields": ""} for k, x in a.items() if k not in b]
    return out


def _rows(d: Delta, now: dict) -> list[dict]:
    out = []

    def say(field, x):
        if field == "parameter":
            return x["description"] + (": off by default" if not x["value"] else ": on by default") if configurator.is_option(x) else f"{x['description']}: {x['value']:g} {x['unit']} ({x['min']:g} to {x['max']:g})"
        if field == "requirements":
            return x["text"]
        if field == "components":
            return f"{x['name']}, {x['material']}, {x['kind'].lower()}" + (", only if needed" if x["optional"] else "")
        if field == "subassemblies":
            return f"{x['name']}: {x['task']}"
        return f"{x['description']} = {x['value']} {x['unit']}"

    def lines(field, x):
        """How a requirement is checked, one line per configuration."""
        if field != "requirements":
            return []
        checks = [*map(specification.scenario_text, x.get("scenarios") or []), *map(specification.path_text, x.get("paths") or [])] or [specification.check_text(x["check_spec"]) if x.get("check_spec") else (x.get("test") or {}).get("description", "")]
        return [z.replace(">=", "≥").replace("<=", "≤").replace("==", "=") for z in checks if z]
    known = {field: {_key(x): x for x in now.get(field) or []} for field in FIELDS}
    for kind, entries in (("added", d.added.model_dump()), ("modified", d.modified.model_dump())):
        for field, title in FIELDS.items():
            for x in entries[field]:
                old = known[field].get(_key(x), {})
                what = [f for f in x if f in old and old[f] != x[f]] if kind == "modified" else []
                out.append({"kind": kind, "title": title, "id": _key(x), "text": say(field, x), "lines": lines(field, x), "fields": ", ".join(w.replace("_", " ") for w in what)})
    removed = d.removed.model_dump()
    for field, title in FIELDS.items():
        out += [{"kind": "removed", "title": title, "id": x, "text": known[field].get(x, {}).get("name") or known[field].get(x, {}).get("text", ""), "fields": ""} for x in removed[field]]
    out += _section_rows(d, now)
    out += [{"kind": "added", "title": "Rule", "id": r.id, "text": f"{r.name}. {r.text}", "fields": ""} for r in d.rules]
    for title, more, gone in (("Assumption", d.assumptions, d.removed.assumptions), ("Note", d.notes, d.removed.notes)):
        out += [{"kind": kind, "title": title, "id": "", "text": x, "fields": ""} for kind, listing in (("removed", gone), ("added", more)) for x in listing]
    return out
