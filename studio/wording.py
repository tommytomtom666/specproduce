"""Everything Python writes is English: messages, log lines, texts in the database. This module translates it when a page shows it.

That way the agents always read English, and what is already stored follows when somebody switches the language. Fixed texts are looked up in
locale/<language>/LC_MESSAGES/messages.po as they are, the texts of the pages in django.po next to it. Texts with values stand there as patterns: {} is any text, {n} a number, in the translation
{0}, {1} refer to them in order.
"""
from __future__ import annotations

import gettext as catalogues
import re
from functools import lru_cache
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.utils.safestring import SafeData
from django.utils.translation import get_language

HOLE = re.compile(r"(\{n?\})")


@lru_cache(maxsize=8)
def _texts(language) -> tuple[dict, list]:
    """(fixed texts, patterns). Longest fixed part first, so that the most precise pattern wins."""
    known = {}
    for folder in [*(Path(a.path) / "locale" for a in apps.get_app_configs() if a.name.startswith("studio.")), settings.LOCALE_PATHS[0]]:   # a part of the app may bring its own texts
        known |= {k: v for k, v in catalogues.translation("messages", folder, [language], fallback=True).__dict__.get("_catalog", {}).items() if k}
    patterns = sorted((k for k in known if HOLE.search(k)), key=lambda k: -len(HOLE.sub("", k)))
    return known, [(re.compile("".join({"{n}": r"([\d.,]+)", "{}": "(.*?)"}.get(x) or re.escape(x) for x in HOLE.split(k)), re.DOTALL), known[k]) for k in patterns]


def say(text, depth=3):
    """text in the active language, unchanged if there is no translation."""
    if not isinstance(text, str):
        text = "" if text is None else str(text)
    if isinstance(text, SafeData) or not text.strip() or (get_language() or "en").startswith("en"):
        return text
    known, patterns = _texts(get_language())
    if text in known:
        return known[text]
    for pattern, translated in patterns:
        if m := pattern.fullmatch(text):
            return translated.format(*(say(x, depth - 1) if depth and x else x for x in m.groups()))
    if "\n" in text:
        return "\n".join(say(x) for x in text.split("\n"))
    return text


def say_markdown(text):
    """A document with its headings, table cells and short lines translated. What an agent or a person wrote in sentences stays as it is."""
    if (get_language() or "en").startswith("en"):
        return text
    out, code = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            code = not code
        elif not code and line.startswith("|") and not line.startswith("|--"):
            line = "|".join(_inside(x) for x in re.split(r"(?<!\\)\|", line))
        elif not code and line.strip():
            line = _inside(line)
        out.append(line)
    return "\n".join(out)


def _inside(line):
    """Translates the text behind heading marks, bullets and bold, also label and value of "Label: value" on their own."""
    start, body, end = re.fullmatch(r"(\s*(?:#+ |- |\*\*)?)(.*?)((?:\*\*)?\s*)", line, re.DOTALL).groups()
    if (whole := say(body)) != body:
        return start + whole + end
    label, colon, value = body.partition(": ")
    return start + (f"{say(label)}: {say(value)}" if colon else body) + end
