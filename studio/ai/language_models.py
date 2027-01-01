"""Which language model does which task? Set in the admin under "AI models"; until then the defaults below apply.

Claude runs with a key from Anthropic or from OpenRouter, every other model only through OpenRouter.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from functools import lru_cache

from django.conf import settings
from django.core.exceptions import ValidationError

from ..models import AIModel

Task = AIModel.Task
KIMI, OPUS = "moonshotai/kimi-k3.1-pro", "anthropic/claude-opus-5.6"
DEFAULTS = {Task.SPECIFICATION: (KIMI, "high"), Task.CONCEPT_REVIEW: (KIMI, "high"), Task.PARTS: (KIMI, "high"),
            Task.CODE: (OPUS, "medium"), Task.MODEL_REVIEW: (OPUS, "medium"),
            Task.ELECTRONICS: (KIMI, "high"), Task.SOFTWARE: (OPUS, "medium"), Task.CONTROL_REVIEW: (OPUS, "medium")}
RUN = (Task.SPECIFICATION, Task.CONCEPT_REVIEW, Task.CODE, Task.MODEL_REVIEW)   # what a complete run needs
CONTROLS = {"electronics": (Task.ELECTRONICS, Task.CONTROL_REVIEW), "software": (Task.SOFTWARE, Task.CONTROL_REVIEW)}   # on top, if the product has these sections
WITH_IMAGES = (Task.CODE, Task.MODEL_REVIEW)   # these agents look at pictures of the model
OPENROUTER = "https://openrouter.ai/api"   # speaks the same Messages API there as Anthropic, for all models


class NoKey(ValueError):
    """Message for the user: which key is missing for which model."""


def default(task) -> tuple[str, str]:
    """SPECPRODUCE_MODEL and SPECPRODUCE_EFFORT from the .env file are the starting values for all tasks."""
    model, effort = DEFAULTS[task]
    return settings.SPECPRODUCE_MODEL or model, settings.SPECPRODUCE_EFFORT or effort


def ensure():
    """One row per task, so that the admin shows them all."""
    present = set(AIModel.objects.values_list("task", flat=True))
    for task in Task:
        if task not in present:
            model, effort = default(task)
            AIModel.objects.get_or_create(task=task, defaults={"model": model, "effort": effort})


def of(task) -> tuple[str, str]:
    """(model, effort) of a task."""
    row = AIModel.objects.filter(task=task).first()
    return (row.model, row.effort) if row else default(task)


def is_claude(model) -> bool:
    return model.removeprefix("anthropic/").startswith("claude")


def over_openrouter(model) -> bool:
    """For Claude a key from Anthropic takes precedence if both are set."""
    return not (is_claude(model) and os.environ.get("ANTHROPIC_API_KEY"))


def name_for(model) -> str:
    """claude-opus-5-6 at Anthropic is called anthropic/claude-opus-5.6 at OpenRouter. Both spellings are accepted."""
    if not is_claude(model):
        return model
    bare = model.removeprefix("anthropic/")
    return "anthropic/" + re.sub(r"-(\d+)-(\d+)$", r"-\1.\2", bare) if over_openrouter(model) else bare.replace(".", "-")


def missing_key(*tasks) -> str:
    """Empty if every task has a key for its model, otherwise what to do. Without tasks: a complete run."""
    models = dict.fromkeys(of(t)[0] for t in tasks or RUN)
    without = [m for m in models if over_openrouter(m) and not os.environ.get("OPENROUTER_API_KEY")]
    if not without:
        return ""
    others = [m for m in without if not is_claude(m)]
    if others:
        return (f"The API key for {', '.join(others)} is missing. This model runs through OpenRouter: enter OPENROUTER_API_KEY=… in the file {settings.ENV_LOCATION} "
                "and restart the server, or choose another model in the admin under AI models.")
    return (f"The API key for {', '.join(without)} is missing. Enter OPENROUTER_API_KEY=… or ANTHROPIC_API_KEY=… in the file {settings.ENV_LOCATION} "
            "and restart the server.")


@lru_cache(maxsize=1)
def _catalogue() -> dict:
    with urllib.request.urlopen(f"{OPENROUTER}/v1/models", timeout=8) as a:   # public, without a key
        return {m["id"]: m for m in json.load(a)["data"]}


def check(task, model, effort):
    """Raises ValidationError if OpenRouter does not know the model or it cannot do the task. Without a connection the entry is accepted."""
    if not over_openrouter(model):
        return
    try:
        listing = _catalogue()
        if name_for(model) not in listing:   # perhaps newer than the list in memory
            _catalogue.cache_clear()
            listing = _catalogue()
    except (OSError, ValueError, KeyError):
        return
    m = listing.get(name_for(model))
    if not m:
        raise ValidationError({"model": f"OpenRouter does not know {name_for(model)}. The names are listed at https://openrouter.ai/models"})
    if "tools" not in (m.get("supported_parameters") or []):
        raise ValidationError({"model": "This model cannot call tools, the agents need that."})
    if task in WITH_IMAGES and "image" not in ((m.get("architecture") or {}).get("input_modalities") or []):
        raise ValidationError({"model": "This model cannot look at images, this task needs that."})
    efforts = (m.get("reasoning") or {}).get("supported_efforts")
    if efforts and effort not in efforts:
        raise ValidationError({"effort": f"This model knows: {', '.join(e for e in AIModel.Effort.values if e in efforts)}"})
