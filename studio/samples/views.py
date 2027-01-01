"""The page with the bundled samples."""
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import loading


def _context():
    rows = loading.listing()
    return {"zone": "samples", "rows": rows, "active": any(x["state"] in ("waiting", "running") for x in rows)}


@require_GET
def samples(request):
    return render(request, "samples/samples.html", _context())


@require_GET
def state(request):
    return render(request, "samples/_listing.html", _context())


@require_POST
def load(request, key):
    if key not in loading.catalogue():
        raise Http404
    loading.submit(key)
    return state.__wrapped__(request) if request.headers.get("HX-Request") else redirect("samples")
