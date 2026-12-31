"""The three stages. Runs in a background thread, the state is kept in the database and the version folder."""
import json
import logging
import queue
import re
import shutil
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import F, Max

from . import agents, building, changes, controls, costs, execution, extract, conversation, configurator, rebuild, postprocessing, memos, prompts, rulebook, software, specification, specs, parts, toolbox, tools, knowledge
from .language_models import NoKey, Task
from .models import Design, Version

log = logging.getLogger(__name__)
S = Version.Status
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="specproduce")
TAKEOVER = ("analysis.md", "spec.json", "model.py")
TOOLS = {"write_file": "writes", "edit_file": "revises", "read_file": "reads", "model_build": "builds and measures the model",
             "specification_checking": "checks the specification", "web_search": "searches the web", "task": "commissioned",
             "spots_change": "revises", "blocks_replace": "revises model.py:", "quick_build": "does a quick build and looks at the pictures", "verification_calculating": "calculates",
             "model_inspect": "looks at the model", "trial": "tries something out", "component_add_missing": "adds a component",
             "look_up": "looks something up", "parameter_set_value": "sets the parameter", "main_dimension_set": "sets the main dimension", "component_remove": "removes a component", "adapt_limit": "adjusts a requirement",
             "tool_save": "saves the tool", "tasks_done": "ticks off", "change_checking": "checks the change",
             "needs_new_analysis": "considers a new analysis necessary", "review_report_submit": "submits the review report", "circuit_checking": "checks the circuit", "software_testing": "tests the software", "device_add_missing": "adds a device", "write_todos": "plans the steps", "glob": "searches for files", "ls": "looks at the folder", "grep": "searches files"}
REVIEWER = {"concept-reviewer": "Concept reviewer", "general-purpose": "Helper agent"}
AGENTS = {1: "Analysis agent", 2: "Code agent"}
CONTROLS = {"electronics": ("Electronics agent", "Circuit and wiring"), "software": ("Software agent", "Software with tests")}
CREDIT_MIN = 2.5   # Dollars, below this no new step starts. For each request OpenRouter requires cover for the longest possible answer


FIRST = {"analysis", "change"}   # conversations of stage 1


class Stopped(Exception):
    pass


class StageError(Exception):
    """Error with a message the user understands."""


# ---------------------------------------------------------------- Creating
def create_version(design: Design, instruction: str, predecessor=None, **fields) -> Version:
    with transaction.atomic():
        nr = (design.versions.aggregate(n=Max("number"))["n"] or 0) + 1
        v = Version.objects.create(design=design, number=nr, instruction=instruction, predecessor=predecessor, **fields)
    v.folder.mkdir(parents=True, exist_ok=True)
    if predecessor:
        dest = v.folder if v.only_parameter else v.folder / "previous"
        dest.mkdir(exist_ok=True)
        for name in TAKEOVER:
            if predecessor.has(name):
                shutil.copy2(predecessor.folder / name, dest / name)
        controls.adopt(predecessor.folder, dest)
        postprocessing.adopt(predecessor.folder, v.folder)
        rebuild.adopt(predecessor.folder, v.folder)
    elif v.base_design:
        (v.folder / "previous").mkdir(exist_ok=True)
        for name in TAKEOVER:
            if v.base_design.has(name):
                shutil.copy2(v.base_design.folder / name, v.folder / "previous" / name)
        controls.adopt(v.base_design.folder, v.folder / "previous")
        knowledge.base_design_pass_along(v, v.base_design)
    if not v.only_parameter:
        knowledge.pass_along(v)
        parts.pass_along(v)
        tools.presets_pass_along(v)
        toolbox.pass_along(v, v.base_design, predecessor)
        if v.targeted:
            rulebook.pass_along(v)
    else:   # only new dimensions: same parts, tools and rules as before
        toolbox.adopt(predecessor.folder, v.folder)
        if predecessor.has("parts"):
            shutil.copytree(predecessor.folder / "parts", v.folder / "parts", dirs_exist_ok=True)
        if predecessor.has("rules.json"):
            shutil.copy2(predecessor.folder / "rules.json", v.folder / "rules.json")
    return v


def launch(version: Version, ab: int = 1):
    Version.objects.filter(pk=version.pk).update(status=S.WAITING, stop=False, error="")
    _pool.submit(_in_thread, version.pk, ab)


def _in_thread(pk, ab):
    close_old_connections()
    try:
        run_pass(Version.objects.get(pk=pk), ab)
    except Version.DoesNotExist:
        pass  # The design has been deleted in the meantime
    finally:
        close_old_connections()


# ---------------------------------------------------------------- Run
def _prepare(v, ab):
    """Clears away what is left of an earlier attempt and provides the version the work builds on.
    An interrupted conversation stays in place with its files and continues at the same point."""
    pending = conversation.open_items(v)
    if ab == 3 or (ab == 1 and pending & FIRST) or (ab == 2 and pending - FIRST):
        return
    if ab == 1:
        for name in (*TAKEOVER, "progress.json", "acceptance.json"):
            (v.folder / name).unlink(missing_ok=True)
        conversation.forget(v)
        for name in TAKEOVER[:2]:
            if v.has(f"previous/{name}"):
                shutil.copyfile(v.folder / "previous" / name, v.folder / name)
        if v.has("analysis.md"):
            (v.folder / "analysis.md").write_text(specification.tables_remove(v.text("analysis.md")), encoding="utf-8")
    elif not v.has("progress.json"):
        for name in (TAKEOVER[2], "acceptance.json"):
            (v.folder / name).unlink(missing_ok=True)
        for name in TAKEOVER if v.targeted else TAKEOVER[2:]:
            if v.has(f"previous/{name}"):
                shutil.copyfile(v.folder / "previous" / name, v.folder / name)
        controls.carry_over(v.folder)


def run_pass(v: Version, ab: int = 1, llm=None):
    stage = ab
    _prepare(v, ab)
    try:
        if ab == 1:
            _status(v, S.ANALYSIS)
            (stage_change if v.change else stage_analysis)(v, llm)
            if v.release_needed:
                v.log(1, ("Change specified." if v.change else "Analysis finished.") + " Work continues as soon as you approve it.")
                return _status(v, S.RELEASE)
        if ab <= 2:
            stage = 2
            _status(v, S.CODE)
            stage_code(v, llm)
        stage = 3
        _status(v, S.MODEL)
        stage_model(v)
    except Stopped:
        if not Version.objects.filter(pk=v.pk).exists():
            return  # The design was deleted during the run
        v.log(stage, "Stopped by the user.")
        _status(v, S.STOPPED, check=False)
    except Exception as e:
        if not Version.objects.filter(pk=v.pk).exists():
            return
        if not isinstance(e, (StageError, NoKey)):
            log.exception("Version %s, stage %s", v.pk, stage)
        if {k.__name__ for k in type(e).__mro__} & {"BadRequestError", "GraphRecursionError"}:
            conversation.forget(v)   # this conversation cannot be continued, the step starts fresh next time
        message = _message(e)
        v.log(stage, message, "error")
        _status(v, S.ERROR, error=message, check=False)


def _work(v, build_agent, name, stage, order, check, before=lambda: None, to=lambda reply: None, who=None):
    """One step with its own saved conversation. order() returns the text, check() the defects as text or "".
    The agent has two attempts to fix things. Returns (open defects, last answer)."""
    agent = build_agent(conversation.Conversation(conversation.file(v, name)))
    state, reply = conversation.state(agent, name)

    def sage(text):
        before()
        latest = _drive(agent, text, v, stage, name, who)
        to(latest)
        return latest

    if state == "new":
        reply = sage(order())
    elif state == "pending":
        v.log(stage, "The interrupted conversation continues at the same point")
        reply = sage(None)
    for _ in range(2):
        if not (flaws := check()):
            return "", reply
        reply = sage(flaws)
    return check(), reply


def stage_analysis(v, llm=None):
    v.log(1, "Stage 1: " + ("analysis based on the previous version" if v.has("previous/spec.json") else "systematic analysis"))
    _rules_pass_along(v)

    def check():
        error = _analysis_error(v)
        return error and "The app has checked the files and cannot continue like this. Please correct:\n\n" + error

    error, _ = _work(v, lambda s: agents.analysis_agent(v, llm, s), "analysis", 1, lambda: rebuild.order_analysis(v) if rebuild.first(v) else prompts.order_analysis(v) + rebuild.note(v), check, before=lambda: _check_credit(Task.SPECIFICATION, Task.CONCEPT_REVIEW))
    conversation.forget(v, "analysis")
    if error:
        raise StageError(_analysis_error(v))
    spec = specification.load(v.text("spec.json"))
    v.log(1, ("Short analysis. " if spec.scope == "short" else "") + spec.v_model()[1][0])
    if not v.predecessor_id:
        Design.objects.filter(pk=v.design_id).update(title=spec.designation)


def stage_change(v, llm=None):
    """Specifies a change to a finished design. Afterwards the user reviews it, only then is anything built."""
    v.log(1, "Stage 1: specifying the change")
    moved = changes.rebase(v)
    _rules_pass_along(v)

    def check():
        error, notes, _ = changes.check(v, v.folder / "change")
        return "The app has checked the change and cannot build it like this. Please correct:\n\n" + "\n".join(error) if error else ""

    error, _ = _work(v, lambda s: agents.change_agent(v, llm, s), "change", 1, lambda: changes.order(v, moved), check, before=lambda: _check_credit(Task.SPECIFICATION, Task.CONCEPT_REVIEW))
    conversation.forget(v, "change")
    changes.fetch(v)   # also an unfinished change stays visible and can be corrected by hand
    if error:
        raise StageError(error)
    pending = len(changes.questions(v))
    v.log(1, f"{len(changes.rows(v))} changes to the specification, {pending} question{'s' * (pending != 1)} for you")


def _analysis_error(v) -> str:
    if not v.text("analysis.md").strip() or not v.has("spec.json"):
        return "The analysis is incomplete: analysis.md or spec.json is missing."
    try:
        spec = specification.load(v.text("spec.json"))
    except ValueError as e:
        return "The specification is invalid:\n" + specification.error_text(e)
    if missing := [*spec.v_model()[0], *agents.scope_error(v, spec), *specification.untested_options(v.data("spec.json"), v.data("previous/spec.json"))]:
        return "The requirements are not fully covered by levels and tests:\n" + "\n".join(missing)
    if missing := [] if rebuild.first(v) else spec.interfaces():
        return "The dimensions that hold the design together are missing:\n" + "\n".join(missing)
    if missing := parts.check(v.data("spec.json"), parts.all_items(v.design.project))[0]:
        return "The specification refers to unknown parts:\n" + "\n".join(missing)
    if rebuild.first(v):   # the original may violate the rulebook, the check on the model shows it
        return ""
    if missing := rulebook.check_specification(rulebook.state(v)["rules"], v.data("spec.json"))[0]:
        return "The specification does not comply with the rulebook:\n" + "\n".join(missing)
    return ""


def _rules_pass_along(v):
    try:
        rulebook.pass_along(v)
    except ValueError as e:
        raise StageError(str(e)) from e


# ---------------------------------------------------------------- Stage 2: from coarse to fine, then acceptance
class Step(NamedTuple):
    name: str
    title: str
    order: Callable[[], str | list]
    group: dict | None   # their requirements count at the gate
    full: bool            # with FEM, MuJoCo and parameter test
    unchanged: bool    # since the previous version, then the check by the app is enough


def stage_code(v, llm=None):
    """llm may be a dictionary: {"code": ..., "visibility": ..., "technical": ...}."""
    llm = llm if isinstance(llm, dict) else {"code": llm}
    v.log(2, "Stage 2: implementing the notes on the model" if v.targeted else "Stage 2: build123d code from coarse to fine")
    if problem := building.renew(v, v.predecessor):
        v.log(2, problem, "error")
    state = {"done": [], "memos": {}} | (v.data("progress.json") or {})
    rebuild.remember_values(v)
    _controls(v, llm, state)
    listing = _steps(v, state)
    for nr, s in enumerate(listing, 1):
        if s.name in state["done"]:
            continue
        if s.unchanged and execution.passed(_measure(v, s.full), s.group):
            v.log(2, f"Step {nr} of {len(listing)}: {s.title} is carried over unchanged, the tests pass")
            _remember(v, state, s.name)
            continue
        v.log(2, f"Step {nr} of {len(listing)}: {s.title}")
        m, reply = _process(v, llm, s.name, s.title, s.order, s.group, s.full)
        if not m["ok"]:
            raise StageError(f"The step “{s.title}” does not yield a buildable model.\n" + m["error"])
        good = execution.passed(m, s.group)
        v.log(2, f"Gate “{s.title}” " + ("passed" if good else "not passed, the open points move on to the next step"))
        _remember(v, state, s.name, reply)
    _acceptance(v, llm)


def _process(v, llm, name, title, order, group, full):
    """Lets the code agent work on a step until the gate passes or the attempts are used up. Returns (measurement, answer)."""
    fixed_requirements = v.data("spec.json")["requirements"]
    # What was already violated before the notes does not have to be fixed along the way
    old = v.predecessor.data("measurement.json") if v.targeted and v.predecessor else None
    tolerated = {p["id"] for p in execution.violated(old)} if old else set()
    if v.targeted and v.predecessor:   # nor what the rulebook only demands since then, it is reported but was not asked for
        known = rulebook.state(v.predecessor)["rules"]
        tolerated |= {r["id"] for r in rulebook.state(v)["rules"] if r not in known}
    untested = lambda: specification.untested_options(v.data("spec.json"), v.data("previous/spec.json")) if v.targeted else []  # noqa: E731

    def check():
        m = _measure(v, full)
        if execution.passed(m, group, tolerated):
            return "\n".join(f"{x}. Add it with option_test_add" for x in untested())
        v.log(2, f"Gate “{title}” not passed yet")
        return "The step has not passed yet. The app measured:\n\n" + execution.report(m, group)

    def to(_):
        if v.has("zu_large.txt"):
            cause = v.text("zu_large.txt")
            (v.folder / "zu_large.txt").unlink()
            conversation.forget(v)
            raise StageError("The notes change more than individual parts, this needs a new analysis: " + cause)
        if not v.targeted and v.data("spec.json")["requirements"] != fixed_requirements:
            raise StageError("The code agent changed the requirements.")
        if not v.has("model.py"):
            raise StageError("The agent did not write any code.")

    _, reply = _work(v, lambda s: agents.code_agent(v, llm["code"], s), name, 2, lambda: _with_context(v, order()), check, before=lambda: _check_credit(Task.CODE), to=to)
    conversation.forget(v, name)
    if missing := untested():
        raise StageError("\n".join(missing))
    return _measure(v, full), reply


def _controls(v, llm, state):
    """Circuit and software before the model: a part that is forgotten here still gets its room in the housing. Nothing happens without electronics."""
    spec, old = v.data("spec.json"), v.data("previous/spec.json")
    if v.targeted:   # notes on the model do not touch them, the final measurement checks them all the same
        return
    for trade in controls.wanted(spec):
        if trade in state["done"]:
            continue
        who, title = CONTROLS[trade]
        method = {"electronics": "circuit", "software": "software"}[trade]
        basis = lambda s: [s.get("electronics"), s.get("software") if trade == "software" else None, [a for a in s["requirements"] if (a.get("test") or {}).get("method") == method]]  # noqa: B023, E731
        if old and basis(old) == basis(spec) and controls.passed(v.folder, trade):
            v.log(2, f"{title}: carried over unchanged, the checks pass")
            _remember(v, state, trade)
            continue
        v.log(2, f"{title}: {who} at work")
        reply = _control(v, llm, trade, trade, lambda: prompts.ORDER_CONTROLS[trade] + (prompts.ORDER_CONTROLS_AGAIN if v.has("previous/spec.json") else "") + extract.for_controls(v, trade) + changes.for_code(v))  # noqa: B023
        v.log(2, f"Gate “{title}” " + ("passed" if controls.passed(v.folder, trade) else "not passed, the open points are listed with the design under Check"))
        _remember(v, state, trade, reply)


def _control(v, llm, trade, name, order) -> str:
    """One task for the electronics or the software agent with the gate of the app behind it. Returns the answer."""
    who, title = CONTROLS[trade]
    fixed = v.data("spec.json")["requirements"]

    def check():
        if controls.passed(v.folder, trade):
            return ""
        v.log(2, f"Gate “{title}” not passed yet")
        return "The step has not passed yet. The app checked:\n\n" + controls.REPORT[trade](v.folder)

    def to(_):
        if v.data("spec.json")["requirements"] != fixed:
            raise StageError(f"The {who.lower()} changed the requirements.")
    if trade == "software":
        software.write_board(v.folder, specification.load(v.text("spec.json")))
    _, reply = _work(v, lambda s: agents.control_agent(v, trade, llm.get(trade) or llm["code"], s), name, 2, order, check, before=lambda: _check_credit(Task(trade)), to=to, who=who)
    conversation.forget(v, name)
    if {"electronics": not v.has("circuit.json"), "software": not software.present(v.folder)}[trade]:
        raise StageError(f"The {who.lower()} did not write any result.")
    return reply


def _with_context(v, order):
    """What every step has to know: is it a rebuild, which tools exist, which change is being implemented? order is text or a list with pictures."""
    order = rebuild.with_note(v, order)
    known = toolbox.overview(v.folder)
    addition = (f"\n\n# Tools of the project in /tools/, use them instead of writing the same again\n{known}" if known else "") + changes.for_code(v)
    if own := building.stored(v):
        addition += f"\n\n# Building blocks\nThe app builds {', '.join(own)} on top of your model from blocks/. Do not build their components, parameters and requirements in model.py: " + ", ".join(k for g in (v.data("spec.json") or {}).get("subassemblies") or [] if g["interfaces"].startswith(building.OWN) for k in g["components"])
    if not addition:
        return order
    return order + addition if isinstance(order, str) else [*order, {"type": "text", "text": addition}]


def _steps(v, state) -> list[Step]:
    """Single parts need no coarse model. Whatever has not changed since the previous version passes without agents if it passes the tests."""
    spec, groups = v.data("spec.json"), tools.groups(v)
    names, moved = {g["id"]: g["name"] for g in groups}, {}
    old = v.data("previous/spec.json") if v.has("previous/model.py") else None
    if v.targeted:
        return [Step("memos", "Notes on the model", lambda: memos.order(v), None, True, False)]
    if rebuild.first(v):   # the shape is already measured, going from coarse to fine would be a detour
        return [Step("rebuild", "Rebuild of the original", lambda: rebuild.order_code(v) + extract.whole(v), None, True, False)]
    if not groups:
        return [Step("part", "Design", lambda: prompts.order_part(v) + extract.whole(v), None, True, False)]
    if old:
        equal, moved = {g["id"] for g in groups if extract.unchanged(old, spec, g)}, extract.affected(old, spec)
        if moved and not state["done"]:
            v.log(2, "Changed main dimensions: " + "; ".join(f"{g} {names[g]} ({', '.join(m)})" for g, m in moved.items() if g in names) + ". The app checks these subassemblies again")
        diff = "\n".join(filter(None, [extract.difference(old, spec), extract.rules_difference(v.predecessor or v.base_design, v)]))
        concerned = [k for g in groups if g["id"] not in equal for k in g["components"]]
        first = Step("coarse", "Rework of the previous version", lambda: prompts.order_conversion(v, diff) + extract.for_whole(v, state, None, concerned), execution.SYSTEM, False, not diff)
    else:
        equal, first = set(), Step("coarse", "Coarse model of the whole system", lambda: prompts.order_coarse(v) + extract.whole(v), execution.SYSTEM, False, False)
    return [first,
            *[Step(g["id"], f"Subassembly {g['id']} {g['name']}", lambda g=g: prompts.order_subassembly(g) + extract.for_group(v, g, state, _measure(v, False), moved.get(g["id"], ())), g, False, g["id"] in equal)
              for g in groups],
            Step("overall", "Final assembly with all verifications", lambda: prompts.ORDER_OVERALL + extract.for_whole(v, state, _measure(v, False)), None, True, bool(old))]


def _acceptance(v, llm):
    """Independent reviewers look at the model with no prior memory. Defects go back until nothing significant remains or the rounds are used up.
    After notes on the model only the visual reviewer checks, the app has already calculated everything."""
    roles, at_most = (["visibility"], min(2, settings.SPECPRODUCE_REVIEW_ROUNDS)) if v.targeted else (prompts.roles(v.data("spec.json")), settings.SPECPRODUCE_REVIEW_ROUNDS)
    old = v.data("acceptance.json") or {}
    rounds = old.get("rounds") or []
    if rounds and (not rounds[-1]["pending"] or len(rounds) >= at_most):
        if old["model"] == v.fingerprint():
            return   # after an abort in stage 3
        rounds = []
    while True:
        reply, prior = "", []
        if rounds:
            prior = rounds[-1]["pending"]
            defects, images = [b for b in prior if "severity" in b], [b for b in prior if "severity" not in b]
            defects, notes, grown = _improve_controls(v, llm, defects, len(rounds))
            places = {k for b in defects for k in re.findall(r"\bK\d\d\b", b["site"])}
            for g in tools.groups(v):
                if any(re.search(rf"\b{g['id']}\b", b["site"]) for b in defects):
                    places |= set(g["components"])
            if defects or images or grown:
                places |= set(grown)
                _, reply = _process(v, llm, f"improve{len(rounds)}", "Rework", lambda: prompts.order_improve(defects, images, grown)
                                    + extract.for_whole(v, {}, _measure(v, True), places), None, True)
            reply = "\n\n".join(filter(None, [reply, *notes]))
        m = _measure(v, True)
        if not m["ok"]:
            raise StageError("The model cannot be built.\n" + m["error"])
        nr = len(rounds) + 1
        v.log(2, f"Acceptance, round {nr} of at most {at_most}")
        _check_credit(Task.MODEL_REVIEW, *([Task.CONTROL_REVIEW] if "control" in roles else []))
        reports = _check(v, llm, roles, prior, reply, nr)
        defects = [b | {"reviewer": prompts.ROLES[role][0]} for role, x in reports.items() for b in x["defects"]]
        verdicts = reports["visibility"]["visual_verdicts"]
        texts = {a["id"]: a for a in prompts.visual_tests(v.data("spec.json"))}
        failed = [u | {"text": texts[u["id"]]["text"]} for u in verdicts if not u["met"] and texts[u["id"]]["kind"] in "FM"]
        pending = [b for b in defects if b["severity"] != "Note"]
        rounds.append({"defects": defects, "visual_verdicts": verdicts, "pending": pending + failed})
        acceptance = {"model": v.fingerprint(), "rounds": rounds} | ({"start": prompts.ROLES["visibility"][0]} if v.targeted else {})
        (v.folder / "acceptance.json").write_text(json.dumps(acceptance, ensure_ascii=False, indent=1), encoding="utf-8")
        v.log(2, f"Acceptance round {nr}: {len(pending)} critical or significant defects, {len(failed)} visual checks not met")
        if not pending and not failed or nr >= at_most:
            return


def _improve_controls(v, llm, defects, nr) -> tuple[list, list, list]:
    """Defects of circuit and software go to the agent that can fix them. Returns (what remains for the code agent, answers, components added in the process)."""
    trade = lambda b: next((t for t in CONTROLS if b["site"].lower().startswith(t)), "electronics" if b["reviewer"] == prompts.ROLES["control"][0] and not b["site"].lower().startswith("mechanics") else "")  # noqa: E731
    known, notes, wanted = {k["id"] for k in v.data("spec.json").get("components") or []}, [], controls.wanted(v.data("spec.json"))
    for t in wanted:
        if own := [b for b in defects if trade(b) == t]:
            notes.append(_control(v, llm, t, f"improve{nr}_{t}", lambda: prompts.order_improve(own, []) + extract.for_controls(v, t)))  # noqa: B023
    return ([b for b in defects if trade(b) not in wanted], notes, [k["id"] for k in v.data("spec.json").get("components") or [] if k["id"] not in known])


def _check(v, llm, roles, prior, reply, nr):
    """All reviewers at the same time. Returns {role: report}."""
    spec, jobs, reports = v.data("spec.json"), [], {}
    for role in roles:
        name = prompts.ROLES[role][0]
        reports[role] = {}
        text = prompts.order_reviewer(role, v, prior, reply) + changes.for_reviewer(v)
        order = [*tools.image_content(tools.image.overview(v.folder, spec), text), *tools.configuration_images(v)] if role == "visibility" else text + (extract.for_controls(v, "software" if "software" in controls.wanted(spec) else "electronics") if role == "control" else tools.configuration_list(v))
        jobs.append((agents.check_agent(v, role, reports[role], llm.get(role) or llm["code"]), order, name))
    _run_all(jobs, v, 2, f"acceptance{nr}")
    missing = [x for x, role in zip(jobs, reports) if not reports[role]]
    if missing:
        _run_all([(a, "You have not submitted a report yet. Call review_report_submit now.", n) for a, _, n in missing], v, 2, f"acceptance{nr}")
    if without := [prompts.ROLES[r][0] for r, x in reports.items() if not x]:
        raise StageError(f"No review report from: {', '.join(without)}. Start stage 2 again, the finished steps are kept.")
    return reports


def _measure(v, full):
    """Measures the model if it has changed since the last measurement."""
    dest, entry = v.folder / ("measurement.json" if full else "quick.json"), [v.folder / "model.py", v.folder / "spec.json", *(t.path for t in toolbox.listing(v.folder)), *(v.folder / "blocks").glob("*.py")]
    if dest.exists() and all(dest.stat().st_mtime > e.stat().st_mtime for e in entry):
        return controls.complete(v.folder, json.loads(dest.read_text(encoding="utf-8")), dest)
    return execution.build_version(v.folder) if full else execution.quick_build(v.folder)


def _remember(v, state, name, reply=""):
    state["done"].append(name)
    if reply:   # the next step does not know the conversation, only this summary
        state["memos"][name] = reply[:700]
    (v.folder / "progress.json").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


def _check_credit(*tasks):
    rest = agents.credit(*tasks)
    if rest is not None and rest < CREDIT_MIN:
        raise StageError(f"OpenRouter only has {rest:.2f} $ left. Please top up or raise the limit and restart the stage, "
                           "it continues at the same point.")


# ---------------------------------------------------------------- Stage 3
def stage_model(v):
    """Without a language model: build fresh, measure, write STEP and DXF."""
    v.log(3, "Stage 3: build and measure the model, export STEP and DXF")
    rebuild.remember_values(v)
    controls.carry_over(v.folder)
    m = execution.build_version(v.folder, export=True)
    if not m["ok"]:
        raise StageError("The model cannot be built.\n" + m["error"])
    critical = _adopt_acceptance(v, m)
    st, pending = m["stress_test"], execution.violated(m)
    v.log(3, f"Parameter test {st['passed']} of {st['cases']} passed, violated requirements: {len(pending)}")
    if m["export_error"]:
        raise StageError("Export incomplete.\n" + "\n".join(m["export_error"]))
    if not m["valid"]:
        raise StageError("The geometry is invalid. Please do not use the files.")
    try:
        (v.folder / "analysis.md").write_text(specification.tables_insert_into(v.text("analysis.md"), specification.load(v.text("spec.json"))), encoding="utf-8")
    except ValueError:   # very old specification, the analysis stays as it is
        pass
    knowledge.write_specification(v)
    configurator.place_an(v)
    rebuild.supplement_preset(v)
    if v.targeted:
        memos.evaluate(v)
    if v.change:
        changes.after_build(v)
    if m["valid"]:
        specs.after_build(v)
        if not v.change and not v.to_accept and not v.only_parameter:   # tools of a change wait until the change is accepted
            for x in toolbox.promote(v):
                v.log(3, x)
    conversation.forget(v)
    for name in ("fem_cache", "configurations"):
        shutil.rmtree(v.folder / name, ignore_errors=True)
    (v.folder / "check_cache.json").unlink(missing_ok=True)
    _status(v, S.DEVIATION if pending or critical else S.DONE)


def _adopt_acceptance(v, m) -> int:
    """Enters the visual verdicts into measurement.json if they belong to exactly this model. Returns the number of critical open defects."""
    a = v.data("acceptance.json")
    if not a or a["model"] != v.fingerprint():
        return 0
    latest = a["rounds"][-1]
    verdicts = {u["id"]: u for u in latest["visual_verdicts"]}
    for p in m["checks"]:
        if p["status"] == "visual check" and p["id"] in verdicts:
            u = verdicts[p["id"]]
            p.update(status="met" if u["met"] else "violated", verdict=u["reason"])
    (v.folder / "measurement.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    return sum(b["severity"] == "critical" for b in latest["defects"])


# ---------------------------------------------------------------- Helpers
def _status(v, status, error="", check=True):
    if check:
        _check_stop(v)
    v.status, v.error = status, error
    Version.objects.filter(pk=v.pk).update(status=status, error=error)


def _check_stop(v):
    # Deleted designs count as stopped
    if Version.objects.filter(pk=v.pk).values_list("stop", flat=True).first() is not False:
        raise Stopped


def _steps_start(agent, order, worker_thread):
    entry = None if order is None else {"messages": [{"role": "user", "content": order}]}   # None continues an interrupted conversation
    for ns, step in agent.stream(entry, stream_mode="updates", subgraphs=True, **({"durability": "sync"} if agent.checkpointer else {}),
                                    config={"recursion_limit": 250, "configurable": {"thread_id": worker_thread},
                                            "max_concurrency": 1}):   # Tools one after another, otherwise changes overwrite each other
        for node_set in step.values():
            messages = node_set.get("messages") if isinstance(node_set, dict) else None
            yield bool(ns), messages if isinstance(messages, list) else []


def _drive(agent, order, v, stage, worker_thread="1", who=None) -> str:
    """Runs the agent and logs every step. Returns its last text."""
    last_one, commissioned = "", "Reviewer"
    for under, messages in _steps_start(agent, order, worker_thread):
        _check_stop(v)
        for n in messages:
            text = _log_entry(v, stage, n, "Reviewer" if under else who or "Agent", worker_thread, commissioned if under else who or AGENTS[stage])
            if not under:   # which sub-agent works next
                commissioned = next((REVIEWER.get(c["args"].get("subagent_type"), "Reviewer") for c in getattr(n, "tool_calls", None) or [] if c["name"] == "task"), commissioned)
            last_one = text if text and not under else last_one
    return last_one


def _run_all(jobs, v, stage, step):
    """[(agent, task, name)] at the same time. Only this thread writes to the database."""
    post, stop_now = queue.Queue(), threading.Event()

    def job(agent, order, name):
        try:
            for _, messages in _steps_start(agent, order, name):
                post.put((name, messages))
                if stop_now.is_set():
                    return
        except Exception as e:
            post.put((name, e))
        finally:
            post.put((name, None))

    for x in jobs:
        threading.Thread(target=job, args=x, daemon=True).start()
    pending = len(jobs)
    try:
        while pending:
            _check_stop(v)
            try:
                name, content = post.get(timeout=2)
            except queue.Empty:
                continue
            if content is None:
                pending -= 1
            elif isinstance(content, Exception):
                raise content
            else:
                for n in content:
                    _log_entry(v, stage, n, name, step)
    finally:
        stop_now.set()


def _log_entry(v, stage, n, who, step, agent=None) -> str:
    if getattr(n, "type", "") != "ai":
        return ""
    u = getattr(n, "usage_metadata", None) or {}
    if u:
        Version.objects.filter(pk=v.pk).update(tokens_in=F("tokens_in") + u.get("input_tokens", 0),
                                               tokens_out=F("tokens_out") + u.get("output_tokens", 0))
        meta = getattr(n, "response_metadata", None) or {}
        costs.record(v, stage, step, agent or who, u, meta.get("model_name") or "", meta.get("cost"))
    text = (n.text if isinstance(n.text, str) else n.text()).strip()
    if text:
        v.log(stage, f"{who}: {text}", "text")
    for c in n.tool_calls:
        v.log(stage, f"{who} {TOOLS.get(c['name'], c['name'])} {_dest(c['args'])}".strip(), "tool")
    return text


def _dest(a) -> str:
    names = lambda listing, input_field: ", ".join(str(x.get(input_field, "")) for x in listing if isinstance(x, dict))  # noqa: E731
    if isinstance(a.get("blocks"), list):
        return names(a["blocks"], "name")
    if isinstance(a.get("cases"), list):
        return ", ".join(map(str, a["cases"]))
    if isinstance(a.get("names"), list):
        return ", ".join(map(str, a["names"]))
    if isinstance(a.get("parameter"), dict):
        return str(a["parameter"].get("name", ""))
    if isinstance(a.get("dimension"), dict):
        return str(a["dimension"].get("name", ""))
    if isinstance(a.get("component"), dict):
        return f"{a['component'].get('id', '')} {a['component'].get('name', '')}"
    dest = a.get("file_path") or a.get("file") or REVIEWER.get(a.get("subagent_type"), a.get("subagent_type")) or a.get("query") or a.get("subassembly") or ""
    return str(dest).lstrip("/")


def _message(e: Exception) -> str:
    text = str(e)
    if isinstance(e, (StageError, NoKey)):
        return text
    fixed = {"AuthenticationError": "The API key is not accepted. Please check it in the .env file and restart the server.",
            "PaymentRequiredError": "The credit or limit at OpenRouter is used up. Please raise it and restart the stage, it continues at the same point.",
            "RateLimitError": "The rate limit of the language model provider has been reached. Please try again later.",
            "APIConnectionError": "The language model provider cannot be reached. Please check the internet connection and proxy.",
            "NotFoundError": "The provider does not know this language model. Please check the name in the admin under AI models.",
            "ModelRefusalError": "The language model declined the request.",
            "GraphRecursionError": "The agent did not find a result after 250 steps."}
    # LangChain derives its own classes such as AnthropicAuthenticationError from those of the SDK
    for class_ in type(e).__mro__:
        if class_.__name__ in fixed:
            return f"{fixed[class_.__name__]}\n({text[:300]})"
    return f"{type(e).__name__}: {text[:1500]}"


def clean_up():
    """After a restart: whatever is still marked as running is no longer running."""
    return Version.objects.filter(status__in=Version.ACTIVE_RUN).update(
        status=S.ERROR, error="The server was stopped during the run. You can restart the stage.")
