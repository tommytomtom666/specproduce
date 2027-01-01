"""Loads the bundled sample projects, each one only when somebody asks for it. Specification and code come along, model, drawings and checks are calculated here.

    loading.submit("3_ventilation_unit")      # starts it in the background, what it needs is loaded before it
    loading.listing()                         # everything there is with its state, for the page

A load that was interrupted continues where it stopped when it is started again.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml
from django.conf import settings

from .. import jobs
from ..combining import assembly, attached, contracts
from ..combining.models import Combination
from ..design import changes, rebuild
from ..electronics import controls
from ..engine import toolbox
from ..models import Design, Project, Version
from ..pipeline import workflow
from ..spec import rulebook

log = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parents[1] / "example"
FINISHED = (Version.Status.DONE, Version.Status.DEVIATION)
INTERRUPTED = "Loading was interrupted. It continues where it stopped."
LONG = 7200   # seconds for one calculation of a sample with a file ON_REQUEST


class NotLoaded(Exception):
    """Something went wrong on the way, with a message for the person."""


@dataclass(frozen=True)
class Sample:
    key: str
    title: str
    picture: str = ""
    shows: str = ""
    minutes: int = 0
    memory: int = 0
    needs: tuple = ()   # keys of the samples a combination is made of

    @property
    def folder(self):
        return SOURCE / self.key

    @property
    def steps(self):
        """Models that are calculated one after the other: the first version and every change."""
        return 1 + len(_changes(self.folder))


def _changes(folder):
    return sorted(d for d in (folder / "changes").glob("*") if d.is_dir())


def _title(folder):
    return json.loads((folder / "spec.json").read_text(encoding="utf-8"))["designation"]


def _head(step):
    return yaml.safe_load((step / "change.yaml").read_text(encoding="utf-8"))


def _plan(key):
    return yaml.safe_load((SOURCE / "combinations" / f"{key}.yaml").read_text(encoding="utf-8"))


@cache
def catalogue() -> dict[str, Sample]:
    """Everything that is bundled. What listing.yaml does not know comes last."""
    designs = {d.name: _title(d) for d in sorted(SOURCE.iterdir()) if (d / "spec.json").exists()}
    keys = {title: key for key, title in designs.items()}
    about = {x["key"]: x for x in yaml.safe_load(Path(__file__).with_name("listing.yaml").read_text(encoding="utf-8"))}
    there = {key: {"title": title} for key, title in designs.items()}
    for f in sorted((SOURCE / "combinations").glob("*.yaml")):
        plan = _plan(f.stem)
        there[f.stem] = {"title": plan["name"], "needs": tuple(keys[x["design"]] for x in plan["members"])}
    order = [k for k in about if k in there] + [k for k in there if k not in about]
    return {k: Sample(**({"key": k} | about.get(k, {}) | there[k])) for k in order}


# ---------------------------------------------------------------- State
def _key(key):
    return f"sample:{key}"


def design_of(s) -> Design | None:
    return Design.objects.filter(example=True, title=s.title).first()


def _combination(s):
    return Combination.objects.filter(name=s.title).first()


def state(s) -> dict:
    """available, waiting, running, loaded or broken, with the place where it can be seen."""
    found = _combination(s) if s.needs else design_of(s)
    out = {"s": s, "found": found, "state": "loaded" if found else "available", "error": "", "step": 0, "needs": [], "minutes": s.minutes}
    job = jobs.last(_key(s.key))
    if job and job.active:
        return out | {"state": job.state, "step": _step(s, found)}
    if s.needs:
        missing = [catalogue()[k] for k in s.needs if state(catalogue()[k])["state"] != "loaded"]
        broken = {"state": "broken", "error": job.error.removeprefix("NotLoaded: ") or INTERRUPTED} if job and job.state != "done" and not found else {}
        return out | {"needs": missing if not found else [], "minutes": s.minutes + sum(x.minutes for x in missing)} | broken
    if user := next((c for c in catalogue().values() if s.key in c.needs and jobs.current(_key(c.key))), None):   # a combination brings it along
        if not found or not _complete(s, found):
            return out | {"state": "running" if found else "waiting", "step": _step(s, found), "with": user}
    if job and job.state != "done" and not (found and _complete(s, found)):
        return out | {"state": "broken", "error": job.error.removeprefix("NotLoaded: ") or INTERRUPTED}
    if found and (not _finished(found) or _half_changed(s, found)):
        return out | {"state": "broken", "error": INTERRUPTED}
    return out


def _step(s, design):
    return 0 if s.needs or not design else min(s.steps, 1 + design.versions.filter(status__in=FINISHED, for_order=False).count())


def _finished(design):
    return design.versions.filter(status__in=FINISHED).exists()


def _half_changed(s, design):
    """A bundled change was begun and never finished, for example while a combination was being loaded."""
    return bool(_open_steps(s.folder, design)) and any(changes.is_open(v) for v in design.versions.all())


def _complete(s, design):
    return _finished(design) and not _open_steps(s.folder, design)


def listing():
    return [state(s) for s in catalogue().values()]


# ---------------------------------------------------------------- Load
def submit(key):
    """In the background, one after the other like every other build. Nothing happens if it is already there or on its way."""
    s = catalogue()[key]
    if state(s)["state"] in ("available", "broken"):
        jobs.submit("samples.load", key, key=_key(key), queue=jobs.AI if (s.folder / "ON_REQUEST").exists() else jobs.BUILD)   # one that takes an hour must not hold up other builds


@jobs.task("samples.load", queue=jobs.BUILD)
def load(key, say=log.info):
    s = catalogue()[key]
    for k in s.needs:
        if not jobs.wait(_key(k), LONG):   # another worker is busy with it
            raise NotLoaded(f"{catalogue()[k].title} takes too long")
        load(k, say)
    _combine(s, say) if s.needs else _design(s, say)


def _design(s, say):
    design = design_of(s)
    if design and not _finished(design):   # the very first model was interrupted, there is nothing in it yet that could be lost
        design.project.discard()
        design = None
    with _more_time((s.folder / "ON_REQUEST").exists()):
        if not design:
            say(f"Building example: {s.title}")
            design = _first(s)
        steps = _open_steps(s.folder, design)
        for step in steps:   # the next change builds on this one
            say(f"  with the change: {_head(step)['title']}")
            _change(design, step)
        if steps:   # both files describe the finished design, every change has added its own groups in the meantime
            for name in ("configurator.yaml", "connections.yaml"):
                if (s.folder / name).exists():
                    shutil.copy2(s.folder / name, design.folder / name)


@contextmanager
def _more_time(long):
    """Large samples need more than the usual limit, and each of their calculations up to 4 GB."""
    before, processes = settings.SPECPRODUCE_TIME_LIMIT, os.environ.get("SPECPRODUCE_PROCESSES")
    if long:
        settings.SPECPRODUCE_TIME_LIMIT = max(before, LONG)
        os.environ.setdefault("SPECPRODUCE_PROCESSES", "3")
    try:
        yield
    finally:
        settings.SPECPRODUCE_TIME_LIMIT = before
        if long and processes is None:
            os.environ.pop("SPECPRODUCE_PROCESSES", None)


def _first(s):
    """Project with its first version."""
    folder = s.folder
    text = (folder / "description.txt").read_text(encoding="utf-8").strip()
    p = Project.create_new(s.title, text, example=True)
    for d in (folder / "knowledge").glob("*.md"):
        shutil.copy2(d, p.folder / "knowledge" / d.name)
    if (folder / "parts").is_dir():
        shutil.copytree(folder / "parts", p.folder / "parts", dirs_exist_ok=True)
    if (folder / "rulebook.yaml").exists():
        shutil.copy2(folder / "rulebook.yaml", rulebook.file(p))
    b = Design.objects.create(project=p, title=s.title, description=text, example=True)
    b.folder.mkdir(parents=True, exist_ok=True)
    for name in ("configurator.yaml", "connections.yaml"):
        if (folder / name).exists():
            shutil.copy2(folder / name, b.folder / name)
    v = workflow.create_version(b, text)
    for name in workflow.TAKEOVER:
        shutil.copy2(folder / name, v.folder / name)
    controls.adopt(folder, v.folder)
    toolbox.adopt(folder, v.folder)
    if (folder / "blocks").is_dir():
        shutil.copytree(folder / "blocks", v.folder / "blocks", ignore=shutil.ignore_patterns("__pycache__"))
    if (folder / "original").is_dir():   # Rebuild: uploaded files and findings belong to it
        shutil.copytree(folder / "original", rebuild.folder(v))
        rebuild.survey(rebuild.folder(v))
    rulebook.pass_along(v)
    if (folder / "agent_run.json").exists():   # Log of a real agent run
        shutil.copy2(folder / "origin.txt", v.folder / "origin.txt")
        job = json.loads((folder / "agent_run.json").read_text(encoding="utf-8"))
        v.tokens_in, v.tokens_out = job["tokens_in"], job["tokens_out"]
        v.web_research = job["web_research"]
        v.save(update_fields=["tokens_in", "tokens_out", "web_research"])
        for stage, kind, item_row in job["events"]:
            v.log(stage, item_row, kind)
    else:
        v.log(1, "Bundled example: Claude wrote the analysis and code in advance, not the agent of this app. Stage 3 runs for real.")
    _build(v)
    return b


def _build(v):
    workflow.run_pass(v, ab=3)
    v = Version.objects.filter(pk=v.pk).first()
    if not v:
        raise NotLoaded("The project was deleted while it was loading.")
    if v.status not in FINISHED:
        raise NotLoaded(v.error or "Stopped by the user.")
    return v


def _open_steps(folder, design) -> list[Path]:
    """Bundled changes that are still missing. None if somebody has worked on the project, it stays as it is then."""
    steps = _changes(folder)
    later = [v for v in design.versions.filter(for_order=False).order_by("number") if v.number > 1]
    titles = [_head(d)["title"] for d in steps]
    if [(changes.head(v) or {}).get("title") if v.change else None for v in later] != titles[:len(later)]:
        return []
    done = sum(not changes.is_open(v) for v in later)
    if done < len(later) - 1 or done < len(later) and later[-1].status in FINISHED:   # finished, but a person is deciding on it
        return []
    return steps[done:]


def _change(design, folder):
    """A change that was specified and built in advance goes through the same way as a new one: apply, build, accept."""
    head = _head(folder)
    v = next((x for x in design.versions.filter(for_order=False).exclude(change="") if changes.is_open(x)), None)   # interrupted
    try:
        v = v or changes.create(design, head["wish"], head["title"])
        for name in changes.DOCUMENTS:
            if (folder / name).exists():
                changes.store(v, name, (folder / name).read_text(encoding="utf-8"))
        changes.apply(v)
        toolbox.adopt(folder, v.folder)
        shutil.copy2(folder / "model.py", v.folder / "model.py")
        controls.adopt(folder, v.folder)
        v.log(1, "Bundled example: Claude wrote the change and its code in advance, not the agent of this app. The checks run for real.")
        changes.accept(_build(v))
    except ValueError as e:
        raise NotLoaded(f"{head['title']}: {e}") from e


def _combine(s, say):
    """A combination of two samples, connected and built like one put together on the page."""
    if _combination(s):
        return
    say(f"Building combination: {s.title}")
    designs, plan = [design_of(catalogue()[k]) for k in s.needs], _plan(s.key)
    try:   # somebody may have attached something to the project already, then it stands on its own
        c = assembly.assemble(plan | {"name": s.title, "home": bool(plan.get("home")) and not attached.of(designs[0])}, designs)
    except ValueError as e:
        raise NotLoaded(str(e)) from e
    Combination.objects.filter(pk=c.pk).update(status=Combination.Status.BUILDING)
    assembly.run_build(c.pk)   # if this fails, the page of the combination says why and can start it again


# ---------------------------------------------------------------- After an update of the app
def catch_up():
    """A sample that is already there may have got connections and further changes. One that somebody has worked on stays as it is."""
    for s in catalogue().values():
        design = None if s.needs else design_of(s)
        if design and _finished(design) and (_open_steps(s.folder, design) or _connections_missing(s, design)) and not jobs.current(_key(s.key)) and _untouched(s, design):
            jobs.submit("samples.catch_up", s.key, key=_key(s.key))


def _connections_missing(s, design):
    return (s.folder / "connections.yaml").exists() and not (design.folder / "connections.yaml").exists()


def _untouched(s, design):
    later = design.versions.filter(for_order=False, number__gt=1).count()
    return bool(_open_steps(s.folder, design)) or later == s.steps - 1 and not any(changes.is_open(v) for v in design.versions.all())


@jobs.task("samples.catch_up", queue=jobs.BUILD)
def _catch_up(key):
    s, kept = catalogue()[key], {}
    if before := design_of(s):   # what somebody has set up in the meantime stays, the changes only add to it
        kept = {name: text for name in ("configurator.yaml", "connections.yaml") if (text := _text(before.folder / name))}
    load(key)
    if not (design := design_of(s)):
        return
    for name, text in kept.items():
        (design.folder / name).write_text(text, encoding="utf-8")
    if not (s.folder / "connections.yaml").exists():
        return
    new = contracts.read(_text(s.folder / "connections.yaml"))
    try:
        mine = contracts.load(design)
    except ValueError:   # faulty, its page says why
        return
    if {c.name for c in mine} <= {c.name for c in new}:
        shutil.copy2(s.folder / "connections.yaml", design.folder / "connections.yaml")


def _text(file):
    return file.read_text(encoding="utf-8") if file.exists() else ""
