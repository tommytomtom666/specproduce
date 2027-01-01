import json
import re

from django import template
from django.utils.formats import number_format

from studio import wording

register = template.Library()


@register.filter
def safe_json(value):
    """JSON for an HTML attribute, Django escapes the special characters."""
    return json.dumps(value, ensure_ascii=False)


@register.filter
def diff(new, old):
    """Difference with sign, empty if unchanged."""
    d = (new or 0) - (old or 0)
    if abs(d) < 5e-4:
        return ""
    return f"{d:+.{0 if abs(d) >= 100 else 1 if abs(d) >= 1 else 3}f}".replace("-", "−")


@register.filter
def mandatory(checks):
    """Only fixed and minimum requirements, without wishes."""
    return [p for p in checks if p["kind"] != "W"]


@register.filter
def rule_value(w):
    """Number without superfluous decimals, formulas unchanged."""
    return f"{w:.10g}" if isinstance(w, float) else w


@register.filter
def say(text):
    """Text that comes from Python, in the language of the interface."""
    return wording.say(text)


@register.filter
def same(a, b):
    return a == b


@register.filter
def several(listing):
    return len(listing) > 1


@register.filter
def neat(value):
    """Up to three decimals in the format of the language, without trailing zeros."""
    try:
        text = number_format(round(float(value), 3), 3, use_l10n=True)
    except (TypeError, ValueError):
        return value
    return re.sub(r"[.,]?0+$", "", text) if re.search(r"[.,]\d{3}$", text) else text


@register.filter
def total_mass(rows):
    """Of all projects of a combination."""
    return sum(x["mass"] or 0 for x in rows)
