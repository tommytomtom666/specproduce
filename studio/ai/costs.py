"""What do the language model runs of a version cost, by step and agent? Every answer of the model is counted when it is logged.

Tokens are exact. OpenRouter reports the billed amount with every answer, otherwise the amount is an estimate from the price list below.
"""
from __future__ import annotations

import re

from django.conf import settings
from django.db.models import F, Sum

from ..models import Usage

# Dollars per million tokens: (new input, written to the cache for 5 minutes, read from the cache, output). As of December 2026
# Kimi: price at Moonshot, other providers at OpenRouter differ
PRICES = {"opus-5-6": (4, 5, 0.20, 20), "opus-5-5": (4, 5, 0.20, 20), "sonnet-5-6": (2, 2.5, 0.10, 10), "sonnet-5-5": (2, 2.5, 0.10, 10),
          "fable-5-2": (8, 10, 0.20, 40), "kimi-k3-1-pro": (2, 2, 0.20, 10)}
STEPS = {"analysis": "Analysis", "change": "Specifying the change", "coarse": "Coarse model", "part": "Design", "memos": "Notes on the model", "rebuild": "Rebuild", "overall": "Final assembly", "electronics": "Electronics", "software": "Software", "block": "Building blocks"}


def price(model) -> tuple | None:
    """None if the price of the model is unknown. SPECPRODUCE_PRICES="4,5,0.2,20" overrides the list."""
    if own := settings.SPECPRODUCE_PRICES:
        try:
            p = tuple(float(x) for x in own.split(","))
            return p if len(p) == 4 and min(p) >= 0 else None
        except ValueError:
            return None
    return next((p for name, p in PRICES.items() if re.search(rf"{name}(?!\d)", model.replace(".", "-"))), None)


def split(usage: dict) -> dict:
    """input_tokens of LangChain contains the cache. New input is what remains."""
    d = usage.get("input_token_details") or {}
    written = (d.get("cache_creation") or 0) + (d.get("ephemeral_5m_input_tokens") or 0) + (d.get("ephemeral_1h_input_tokens") or 0)
    read = d.get("cache_read") or 0
    return {"fresh": max(0, (usage.get("input_tokens") or 0) - written - read), "cache_written": written, "cache_read": read, "output": usage.get("output_tokens") or 0}


def record(version, stage, step, agent, usage, model="", billed=None) -> tuple[float, bool]:
    """billed is the amount in dollars that the provider reported itself. Returns the amount of this answer and whether its price is known."""
    model = re.sub(r"-20\d{6}$", "", model)   # OpenRouter appends the date of the release
    n, p = split(usage), price(model)
    cost = billed if billed is not None else (n["fresh"] * p[0] + n["cache_written"] * p[1] + n["cache_read"] * p[2] + n["output"] * p[3]) / 1e6 if p else 0
    row, _ = Usage.objects.get_or_create(version=version, stage=stage, step=step[:40], agent=agent[:60], model=model[:120])
    Usage.objects.filter(pk=row.pk).update(calls=F("calls") + 1, dollars=F("dollars") + cost, unpriced=F("unpriced") + (0 if p or billed is not None else 1),
                                           **{k: F(k) + w for k, w in n.items()})
    return cost, bool(p) or billed is not None


def title(step, names) -> str:
    if m := re.fullmatch(r"improve(\d+)(?:_(\w+))?", step):
        return f"Rework {m[1]}" + (f", {m[2]}" if m[2] else "")
    if step.startswith("acceptance"):
        return f"Acceptance, round {step[10:]}"
    return STEPS.get(step) or f"{step} {names.get(step, '')}".strip()


def overview(version) -> dict | None:
    """Rows and sums for the page. None if no language model ran."""
    rows = list(version.usage.all())
    if not rows:
        return None
    names = {b["id"]: b["name"] for b in (version.data("spec.json") or {}).get("subassemblies") or []}
    for r in rows:
        r.title = title(r.step, names)
    agents = {}
    for r in rows:
        a = agents.setdefault((r.agent, r.model), {"agent": r.agent, "model": r.model, "calls": 0, "dollars": 0.0})
        a["calls"] += r.calls
        a["dollars"] += r.dollars
    return {"rows": rows, "agents": sorted(agents.values(), key=lambda a: -a["dollars"]), "dollars": sum(r.dollars for r in rows), "calls": sum(r.calls for r in rows),
            "incomplete": any(r.unpriced for r in rows)}


def of_design(design) -> float:
    return Usage.objects.filter(version__design=design).aggregate(s=Sum("dollars"))["s"] or 0
