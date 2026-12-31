"""Deep Agents (LangChain) for stage 1 and stage 2. Which language model does which task: language_models.py."""
from __future__ import annotations

import json
import os
import urllib.request
import uuid
from importlib.metadata import version as package_version

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission
from django.conf import settings
from langchain_anthropic import ChatAnthropic
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from . import changes, circuit, language_models, prompts, rebuild, rulebook, specification, parts, tools, knowledge
from .language_models import OPENROUTER, Task

ONLY_READING = [FilesystemPermission(operations=["write"], paths=["/**"], mode="deny")]


class Chat(ChatAnthropic):
    """ChatAnthropic plus what OpenRouter adds to the Messages API: the billed amount and web search for all models."""

    @property
    def _client_params(self):
        """With both keys set, LangChain would read the one from Anthropic too. It must not go to OpenRouter."""
        params = dict(super()._client_params)
        if "auth_token" in params:
            params.pop("api_key", None)
        return params

    def _get_request_payload(self, *a, **kw):
        """Models other than Claude do not sign their thinking. OpenRouter still insists on the field when the thinking is sent back."""
        payload = super()._get_request_payload(*a, **kw)
        for m in payload["messages"]:
            if isinstance(m["content"], list):
                m["content"] = [{"signature": "", **x} if isinstance(x, dict) and x.get("type") == "thinking" else x for x in m["content"]]
        return payload

    def _make_message_chunk_from_anthropic_event(self, event, **kw):
        chunk, block = super()._make_message_chunk_from_anthropic_event(event, **kw)
        if chunk is not None and event.type == "message_delta" and (cost := getattr(event.usage, "cost", None)) is not None:
            chunk.response_metadata["cost"] = cost
        return chunk, block

    def bind_tools(self, tools, **kw):
        own = [t for t in tools if isinstance(t, dict) and str(t.get("type", "")).startswith("openrouter:")]
        if not own:
            return super().bind_tools(tools, **kw)
        bound = super().bind_tools([t for t in tools if t not in own], **kw)
        return bound.bind(tools=[*bound.kwargs["tools"], *own])


def key_present(*tasks) -> bool:
    """Without tasks: everything a complete run needs."""
    return not language_models.missing_key(*tasks)


def credit(*tasks) -> float | None:
    """What can still be spent at OpenRouter, in dollars: the smallest of deposited credit, key limit and budgets.
    None if it cannot be determined or none of the tasks uses OpenRouter."""
    if not os.environ.get("OPENROUTER_API_KEY") or not any(language_models.over_openrouter(language_models.of(t)[0]) for t in tasks or language_models.RUN):
        return None
    basis = os.environ.get("OPENROUTER_BASE_URL", OPENROUTER)

    def fetch(path):
        query = urllib.request.Request(f"{basis}/v1/{path}", headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"})
        try:
            with urllib.request.urlopen(query, timeout=15) as a:
                return json.load(a)["data"]
        except (OSError, ValueError, KeyError):
            return {}

    key, account = fetch("key"), fetch("credits")
    limits = [key.get("limit_remaining"), *(x.get("remaining_usd") for x in key.get("budgets") or [])]
    if "total_credits" in account:
        limits.append(account["total_credits"] - account["total_usage"])
    return min((g for g in limits if g is not None), default=None)


def web_search_(task=Task.SPECIFICATION) -> dict:
    model = language_models.of(task)[0]
    if not language_models.over_openrouter(model):
        return {"type": "web_search_20260318", "name": "web_search", "max_uses": 8}
    if language_models.is_claude(model):   # OpenRouter only accepts the older version of the tool
        return {"type": "web_search_20260209", "name": "web_search", "max_uses": 8}
    return {"type": "openrouter:web_search", "parameters": {"max_uses": 8}}


def language_model(task):
    """The model set for this task. Streaming, so that long answers do not hit a time limit."""
    if missing := language_models.missing_key(task):
        raise language_models.NoKey(missing)
    model, effort = language_models.of(task)
    access = {}
    if language_models.over_openrouter(model):
        access = {"base_url": os.environ.get("OPENROUTER_BASE_URL", OPENROUTER), "auth_token": os.environ["OPENROUTER_API_KEY"]}
        if not language_models.is_claude(model):   # many providers offer the same model: stay with one per conversation, otherwise its cache is lost
            access["default_headers"] = {"x-session-id": uuid.uuid4().hex}
    return Chat(model=language_models.name_for(model), max_tokens=64000, effort=effort, streaming=True, max_retries=4, **access)


def _write_permissions(*files):
    return [FilesystemPermission(operations=["write"], paths=list(files), mode="allow"),
            FilesystemPermission(operations=["write"], paths=["/**"], mode="deny")]


def analysis_agent(version, llm=None, cache=None):
    @tool
    def specification_checking() -> str:
        """Checks /spec.json against the schema and calculates the utility values of the variants. Call without arguments."""
        try:
            s = specification.load(version.text("spec.json") or "null")
        except ValueError as e:
            return "ERROR in spec.json:\n" + specification.error_text(e)
        nw = s.utility_values()
        t = "spec.json is valid." + (" Utility values in percent of the ideal variant: " + ", ".join(f"{n} {x:g}" for n, x in nw) if nw else "")
        if nw and nw[0][0] != s.chosen_variant:
            t += ". Note: the chosen variant is not the one with the highest utility value. Justify this or change the choice."
        error, notes = parts.check(version.data("spec.json"), parts.all_items(version.design.project))
        f, h = s.v_model()
        f += scope_error(version, s) + specification.untested_options(version.data("spec.json"), version.data("previous/spec.json")) + ([] if rebuild.first(version) else s.interfaces())
        rf, rh = rulebook.check_specification(rulebook.state(version)["rules"], version.data("spec.json"))
        error, notes = [*f, *error, *rf], [*h, *notes, *rh]
        t += "".join(f"\nERROR: {x}" for x in error) + "".join(f"\nNote: {x}" for x in notes)
        if not version.text("analysis.md").strip():
            t += " ERROR: analysis.md is still missing."
        return t

    schema = json.dumps(specification.Specification.model_json_schema(), ensure_ascii=False)
    market = prompts.MARKET_WITH if version.web_research else prompts.MARKET_WITHOUT
    return create_deep_agent(
        model=llm or language_model(Task.SPECIFICATION),
        tools=[specification_checking, tools.change(version, "analysis.md", "spec.json", "variants.md")] + ([web_search_()] if version.web_research else []),
        system_prompt=prompts.ANALYSIS.replace("{market}", market).replace("{scope}", prompts.SCOPE[version.scope]).replace("{schema}", schema),
        subagents=[{"name": "concept-reviewer", "description": "Evaluates variants or reviews the concept independently. Only reads files.",
                    "model": llm or language_model(Task.CONCEPT_REVIEW), "system_prompt": prompts.CONCEPT_REVIEWER, "tools": [], "permissions": ONLY_READING}],
        backend=FilesystemBackend(root_dir=version.folder, virtual_mode=True),
        permissions=_write_permissions("/analysis.md", "/spec.json", "/variants.md"),
        checkpointer=cache,
        name="analysis",
    )


def change_agent(version, llm=None, cache=None):
    """Specifies a change to a finished design. Writes only the documents of the change."""
    market = prompts.MARKET_WITH if version.web_research else prompts.MARKET_WITHOUT
    schema = json.dumps(changes.Delta.model_json_schema(), ensure_ascii=False)
    return create_deep_agent(
        model=llm or language_model(Task.SPECIFICATION),
        tools=tools.change_tools(version) + ([web_search_()] if version.web_research else []),
        system_prompt=prompts.CHANGE.replace("{market}", market).replace("{schema}", schema),
        backend=FilesystemBackend(root_dir=version.folder, virtual_mode=True),
        permissions=_write_permissions(*(f"/change/{n}" for n in changes.DOCUMENTS)),
        checkpointer=cache or InMemorySaver(),
        name="change",
    )


def scope_error(version, spec) -> list[str]:
    """A short analysis chosen by the agent itself has to fit a simple part."""
    if version.scope == "full" and spec.scope == "short":
        return ["The user wants the full analysis, scope must be full"]
    moved = any(a.test and a.test.method == "mbs" for a in spec.requirements)
    if version.scope == "auto" and spec.scope == "short" and (len(spec.components) > 3 or moved):
        return ["A short analysis only suits at most three different parts without motion. Do the full analysis"]
    return []


def code_agent(version, llm=None, cache=None):
    """One conversation covers one step. The store keeps it on disk so that it can continue after an abort."""
    return create_deep_agent(
        model=llm or language_model(Task.CODE),
        tools=tools.code_tools(version),
        system_prompt=prompts.CODE.replace("{b3d}", package_version("build123d")),
        backend=FilesystemBackend(root_dir=version.folder, virtual_mode=True),
        permissions=_write_permissions("/model.py"),
        checkpointer=cache or InMemorySaver(),
        name="code",
    )


def control_agent(version, trade, llm=None, cache=None):
    """Electronics agent or software agent. Each may only write its own result."""
    market = prompts.MARKET_WITH if version.web_research else prompts.MARKET_WITHOUT
    text = {"electronics": lambda: prompts.ELECTRONICS.replace("{schema}", json.dumps(circuit.Circuit.model_json_schema(), ensure_ascii=False)), "software": lambda: prompts.SOFTWARE}[trade]()
    files = {"electronics": ["/circuit.json"], "software": ["/software/**"]}[trade]
    permissions = [FilesystemPermission(operations=["write"], paths=["/software/board.py"], mode="deny"), *_write_permissions(*files)]
    return create_deep_agent(
        model=llm or language_model(Task(trade)),
        tools=tools.control_tools(version, trade) + ([web_search_(Task(trade))] if version.web_research else []),
        system_prompt=text.replace("{market}", market),
        backend=FilesystemBackend(root_dir=version.folder, virtual_mode=True),
        permissions=permissions,
        checkpointer=cache or InMemorySaver(),
        name=trade,
    )


def check_agent(version, role, store, llm=None):
    """Independent reviewer with an empty conversation. Its report ends up in store."""
    tests = [a["id"] for a in prompts.visual_tests(version.data("spec.json"))] if role == "visibility" else []
    return create_deep_agent(
        model=llm or language_model(Task.CONTROL_REVIEW if role == "control" else Task.MODEL_REVIEW),
        tools=[tools.inspect(version), tools.trial(version), *(tools.control_tools(version, "") if role == "control" else []), tools.reporting(store, tests)],
        system_prompt=prompts.REVIEWER.replace("{role}", prompts.ROLES[role][1]),
        backend=FilesystemBackend(root_dir=version.folder, virtual_mode=True),
        permissions=ONLY_READING,
        checkpointer=InMemorySaver(),
        name=f"reviewer_{role}",
    )


def wish(publication, text, llm=None):
    """Turns the wish of a configurator user into holes and cut-outs of the form. No code, the app checks and draws the result."""
    from . import publishing   # publishing needs the workflow, which needs this file

    v = publication.version
    names, boxes = {z["id"]: z for z in v.data("measurement.json").get("bom") or []}, v.data("identifiers.json") or {}
    listing = [{"part": w.part, "name": names.get(w.part, {}).get("name", publication.title), "instances": names.get(w.part, {}).get("qty", 1), "largest_mm": w.largest, "least_distance_to_edges_mm": w.edge}
               | ({"size_xyz_mm": [round(b - a, 1) for a, b in zip(boxes[w.part]["min"], boxes[w.part]["max"])]} if w.part in boxes else {}) for w in publishing.config(publication).wishes]
    order = f"Product: {publication.title}\n\nParts that may be changed:\n{json.dumps(listing, ensure_ascii=False, indent=1)}\n\nOther parts: {', '.join(z['name'] for k, z in names.items() if k not in {x['part'] for x in listing}) or 'none'}\n\nWish of the user:\n<wish>\n{text}\n</wish>"
    chain = (llm or language_model(Task.PARTS)).with_structured_output(publishing.WishAnswer, method="json_schema")
    return chain.invoke([{"role": "system", "content": prompts.WISH}, {"role": "user", "content": order}])


def rule_suggestion(project, text, llm=None) -> rulebook.RuleSuggestion:
    """Turns a sentence into the form of the rulebook. The user checks, tries out and saves it."""
    designs = [{"design": b.title, "parameters": [{"name": p["name"], "meaning": p["description"], "unit": p.get("unit", "mm"), "min": p["min"], "max": p["max"], "now": p["value"]} | ({"whole_number": True} if p.get("integer") else {}) for p in v.data("spec.json")["parameter"]]}
               for b in project.designs.all() if (v := b.built)]
    known = {p["name"] for d in designs for p in d["parameters"]}
    metrics = {n: m for n, m in rulebook.sizes(project).items() if n not in known}
    rules = [r.model_dump(exclude={"assumption", "active"}) for r in rulebook.load(project).rules]
    order = (f"Project: {project.name}\n\nDesigns and their parameters:\n{json.dumps(designs, ensure_ascii=False, indent=1)}\n\nMetrics measured on the finished model:\n{json.dumps(metrics, ensure_ascii=False, indent=1)}\n\n"
             f"Rules so far:\n{json.dumps(rules, ensure_ascii=False)}\n\nSentence of the user:\n<rule>\n{text}\n</rule>")
    chain = (llm or language_model(Task.PARTS)).with_structured_output(rulebook.RuleSuggestion, method="json_schema")
    return chain.invoke([{"role": "system", "content": prompts.RULE}, {"role": "user", "content": order}])


def part_suggestion(project, file_name, geometry, keywords, llm=None) -> parts.Suggestion:
    """Pre-fills the details of an uploaded part. The user checks and saves them."""
    memos = "\n\n".join(f"## {d['name']}\n{(project.folder / 'knowledge' / d['name']).read_text(encoding='utf-8', errors='replace')[:6000]}" for d in knowledge.listing(project)[:10])
    order = (f"Project: {project.name}\n{project.description}\n\nFile name: {file_name or 'without'}\nMeasured on the STEP model (mm): "
               f"{json.dumps(geometry, ensure_ascii=False) if geometry else 'no model'}\n\nDetails from the user or text from the data sheet:\n{keywords or 'none'}\n\n"
               f"Knowledge base of the project:\n{memos or 'empty'}")
    # Claude Opus 5.6 does not allow forced tool calls, hence the JSON schema as output format
    chain = (llm or language_model(Task.PARTS)).with_structured_output(parts.Suggestion, method="json_schema")
    return chain.invoke([{"role": "system", "content": prompts.PART}, {"role": "user", "content": order}])
