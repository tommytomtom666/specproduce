import json

from django import template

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
