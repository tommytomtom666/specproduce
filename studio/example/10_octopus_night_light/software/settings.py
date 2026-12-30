"""Values of the specification. Nothing here is written twice: board.py holds them with their limits."""
import board


def value(name):
    return board.SETTINGS[name][0]


def within(name, x):
    """Checks a value from outside. Raises ValueError if it is no number or outside the limits."""
    _, low, high, _ = board.SETTINGS[name]
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not low <= x <= high:   # also refuses nan
        raise ValueError(f"{name} has to be between {low:g} and {high:g}")
    return x
