"""Small example terminal in Django, a single file. It shows how the existing app can use the interface.

    SPECPRODUCE_URL=http://127.0.0.1:8000 SPECPRODUCE_TOKEN=... python interface/example_terminal.py runserver 8002

The token stays on this app's server, the browser at the workstation never sees it. Your own project needs specproduce_client.py
and the four views. Login and staff come from there, which is why there is none here.
"""
import os
import sys

import django
from django.conf import settings

if not settings.configured:
    settings.configure(DEBUG=True, SECRET_KEY="only-example", ROOT_URLCONF=__name__, ALLOWED_HOSTS=["127.0.0.1", "localhost"], USE_TZ=True, TIME_ZONE="Europe/Rome",
                       LANGUAGE_CODE="en", MIDDLEWARE=["django.middleware.csrf.CsrfViewMiddleware"], X_FRAME_OPTIONS="SAMEORIGIN",
                       TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates", "OPTIONS": {"context_processors": ["django.template.context_processors.csrf"]}}])
    django.setup()

from django.http import Http404, HttpResponse  # noqa: E402
from django.shortcuts import redirect  # noqa: E402
from django.template import engines  # noqa: E402
from django.urls import path  # noqa: E402
from django.views.decorators.http import require_POST  # noqa: E402

from specproduce_client import SpecProduce, SpecProduceError  # noqa: E402

FRAME = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Terminal {{ station }}</title><style>
body{margin:0;font:18px/1.45 system-ui,sans-serif;background:#1b2428;color:#eef3f3}a{color:inherit}header{padding:14px 22px;background:#10171a;display:flex;gap:18px;align-items:center;flex-wrap:wrap}
header b{font-size:1.3rem}main{padding:20px 22px;display:grid;gap:20px;grid-template-columns:minmax(300px,400px) 1fr}.listing a{display:block;padding:13px 15px;margin-bottom:8px;border-radius:6px;background:#27343a;text-decoration:none}
.listing a.an{outline:3px solid #6fc3c0}.listing small,.muted{color:#a9bcbf}.waiting{opacity:.55}h1{margin:.1em 0 .3em;font-size:1.7rem}dl{display:grid;grid-template-columns:max-content 1fr;gap:5px 22px;margin:14px 0}dt{color:#a9bcbf}dd{margin:0}
button,.doc{font:inherit;padding:13px 22px;border:0;border-radius:6px;background:#3a4c53;color:#fff;text-decoration:none;display:inline-block;cursor:pointer}.primary{background:#1f8a5b}form{display:flex;gap:12px;flex-wrap:wrap;align-items:end;margin:18px 0}
input{font:inherit;width:6em;padding:10px;border-radius:6px;border:0}iframe{width:100%;height:56vh;border:0;background:#fff;border-radius:6px;margin-top:14px}.error{background:#7d2a22;padding:12px 16px;border-radius:6px}select{font:inherit;padding:8px}
@media(max-width:800px){main{grid-template-columns:1fr}}</style>
<header><b>Shop floor terminal</b><form style="margin:0"><select name="station" aria-label="Workstation" onchange="location='/'+this.value+'/'">{% for p in stations %}<option value="{{ p.id }}" {% if p.id == station %}selected{% endif %}>{{ p.name }} ({{ p.open_steps }})</option>{% endfor %}</select></form><span class="muted">Interface example</span></header>
<main><nav class="listing">{% for s in steps %}<a href="/{{ station }}/{{ s.id }}/" class="{% if s.id == pending.id %}an{% endif %} {% if not s.ready %}waiting{% endif %}"><strong>{{ s.qty }} × {{ s.part }} {{ s.part_name|default:"Whole assembly" }}</strong><br><small>{{ s.order }}, {{ s.process_name }}{% if s.status == "running" %}, running{% elif not s.ready %}, waiting for previous step{% endif %}</small></a>{% empty %}<p>No open steps.</p>{% endfor %}</nav>
<section>{% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}{% if pending %}<h1>{{ pending.process_name }}: {{ pending.part }} {{ pending.part_name|default:"Whole assembly" }}</h1>
<dl><dt>Order</dt><dd>{{ pending.order }}, step {{ pending.number }}</dd><dt>Quantity</dt><dd>{{ pending.good }} of {{ pending.qty }} finished</dd>{% if pending.material %}<dt>Material</dt><dd>{{ pending.material }}</dd>{% endif %}{% if pending.article_number %}<dt>Article number</dt><dd>{{ pending.article_number }}</dd>{% endif %}<dt>Dimensions</dt><dd>{{ pending.mass }}</dd>{% if pending.guideline_min %}<dt>Standard time</dt><dd>{{ pending.guideline_min|floatformat:"0" }} min</dd>{% endif %}
{% for h in pending.details.notes %}<dt>{{ h.part }}</dt><dd>{{ h.text }}</dd>{% endfor %}</dl>
<form method="post" action="/reporting/{{ station }}/{{ pending.id }}/">{% csrf_token %}{% if pending.status != "running" %}<button name="kind" value="started" class="main">Start</button>{% else %}<label>Good<br><input name="good" type="number" min="0" value="{{ rest }}"></label><label>Scrap<br><input name="scrap" type="number" min="0" value="0"></label><button name="kind" value="done" class="main">Report finished</button><button name="kind" value="interrupted">Interrupt</button>{% endif %}</form>
{% for d in pending.documents %}<a class="doc" href="/document/{{ pending.id }}/{{ d.file }}" {% if ".pdf" in d.file %}target="sheet_page"{% endif %}>{{ d.title }}</a> {% endfor %}{% if sheet_page %}<iframe name="sheet_page" title="Drawing" src="/document/{{ pending.id }}/{{ sheet_page }}"></iframe>{% endif %}{% else %}<p>Select a step on the left.</p>{% endif %}</section></main>"""


def cad():
    return SpecProduce(os.environ["SPECPRODUCE_URL"], os.environ["SPECPRODUCE_TOKEN"])


def start(request):
    return redirect(f"/{cad().workstations()[0]['id']}/")


def listing(request, station, id_=None, error=None):
    c = cad()
    pending = c.step(id_) if id_ else None
    context = {"station": station, "stations": c.workstations(), "steps": c.steps(station), "pending": pending, "error": error}
    if pending:
        context |= {"rest": max(0, pending["qty"] - pending["good"]), "sheet_page": next((d["file"] for d in pending["documents"] if d["file"].endswith(".pdf")), None)}
    return HttpResponse(engines["django"].from_string(FRAME).render(context, request))


@require_POST
def reporting(request, station, id_):
    try:
        num = lambda n: int(request.POST.get(n) or 0)  # noqa: E731
        s = cad().report_(id_, request.POST["kind"], good=num("good"), scrap=num("scrap"), person="Example")
    except (SpecProduceError, ValueError) as e:
        return listing(request, station, id_, error=str(e))
    return redirect(f"/{station}/" if s["status"] == "done" else f"/{station}/{id_}/")


def document(request, id_, name):
    c = cad()
    d = next((d for d in c.step(id_)["documents"] if d["file"] == name), None)
    if not d:
        raise Http404
    pdf = name.endswith(".pdf")
    r = HttpResponse(c.document(d), content_type="application/pdf" if pdf else "application/octet-stream")
    r["Content-Disposition"] = f'{"inline" if pdf else "attachment"}; filename="{name}"'
    return r


urlpatterns = [path("", start), path("reporting/<str:station>/<int:id_>/", reporting), path("document/<int:id_>/<str:name>", document),
               path("<str:station>/", listing), path("<str:station>/<int:id_>/", listing)]

if __name__ == "__main__":
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
