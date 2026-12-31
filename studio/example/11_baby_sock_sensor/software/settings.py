"""Limits and defaults from the specification. Runs on the pod (CircuitPython) and on the station.

CircuitPython has a built-in module "board". So on the pod the file board.py is called podboard.py, and main.py
puts it in place of "spec" before anything here is used.
"""
import json

import board as spec

# These are changed on the phone page. The others only matter on the pod.
STATION_SETTINGS = ("warmup_min", "contact_step_c", "cool_threshold_c", "warm_threshold_c",
                    "message_delay_min", "stale_after_s", "push_enabled")


def defaults():
    return {name: entry[0] for name, entry in spec.SETTINGS.items()}


def check(name, raw):
    """Returns the value as a number or raises ValueError with a text for the user."""
    if name not in spec.SETTINGS:
        raise ValueError("unknown setting")
    _, low, high, unit = spec.SETTINGS[name]
    try:
        if isinstance(raw, bool):
            raise ValueError
        value = float(raw.replace(",", ".") if isinstance(raw, str) else raw)
    except (ValueError, TypeError):
        raise ValueError(name + " is not a number")
    if not low <= value <= high:   # also rejects NaN
        raise ValueError("{} must lie between {:g} and {:g} {}".format(name, low, high, unit))
    if name == "push_enabled" and value not in (0, 1):
        raise ValueError("push_enabled must be 0 or 1")
    return value


def merge(data):
    """Stored data over the defaults. Every bad entry falls back to its default; push then stays off."""
    values = defaults()
    problems = []
    if not isinstance(data, dict):
        return values, ["settings file is damaged"]
    for name in data:
        try:
            values[name] = check(name, data[name])
        except ValueError as error:
            problems.append(str(error))
    if problems:
        values["push_enabled"] = 0.0
    return values, problems


def read_json(path):
    """Content of the file, {} if there is none, None if it is damaged or unreadable."""
    try:
        with open(path) as file:
            return json.load(file)
    except OSError as error:
        return {} if error.args and error.args[0] == 2 else None
    except (ValueError, UnicodeError):
        return None


def load(path):
    return merge(read_json(path))
