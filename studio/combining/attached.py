"""Other projects attached to one project, shown and set in its own configurator.

Behind it is an ordinary combination whose first member is the project itself ("home"). It is created with the first project that is attached and always follows the
version in force, so nobody has to take over changes by hand.
"""
from . import assembly, contracts, fitting
from .models import Combination


def of(design) -> Combination | None:
    return Combination.objects.filter(home=design).first()


def slots(design, c=None) -> list[dict]:
    """The connections of the project with what is attached there and what would fit."""
    try:
        listing = contracts.load(design)
    except ValueError:   # the page with the connections says what is wrong
        return []
    kinds, known = contracts.types(), assembly.offers() if listing else {}
    there = {m.onto: m for m in c.members.select_related("version__design").filter(parent__parent=None, parent__isnull=False)} if c else {}
    rows = []
    for x in listing:
        if x.type not in kinds:
            continue
        m = there.get(x.name)
        fitting_here = [{"design": d, "own": own.name, "chosen": bool(m) and m.version.design_id == d.pk} for d, own in known.get((x.type, kinds[x.type].other(x.side)), []) if d.pk != design.pk]
        if fitting_here or m:
            rows.append({"c": x, "name": kinds[x.type].sides[kinds[x.type].other(x.side)], "member": m, "fitting": fitting_here})
    return rows


def choose(design, onto, other, own) -> Combination | None:
    """Puts another project on a connection, or takes it off when other is None. Returns the combination, or None once nothing is attached any more."""
    c = of(design)
    first = c.members.get(parent=None) if c else None
    there = first.children.filter(onto=onto).first() if c else None
    if other and there and there.version.design_id != other.pk:
        assembly.swap(there, other)
    elif other and not there:
        new = c is None
        c = c or assembly.start(design.title, design, home=design)
        try:
            assembly.attach(c, first or c.members.get(), onto, other, own)
        except ValueError:
            if new:
                c.discard()
            raise
    elif there and not other:
        assembly.remove(there)
        if c.members.count() == 1:
            c.discard()
            return None
    return c


def follow(c) -> str | None:
    """Takes over what has changed in the projects. Returns what stands in the way."""
    if c.status == Combination.Status.BUILDING:
        return None
    for m in c.members.select_related("version__design__project"):
        if assembly.news(m):
            try:
                assembly.update(m)
            except (ValueError, fitting.DoesNotFit) as e:
                return str(e)
    return None
