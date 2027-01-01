"""Interface in English and German: the switch, the pages, and catalogues that match the code."""
import ast
import re
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase
from django.utils import translation

from .pipeline import workflow
from .models import Design, Project, Version
from .tests import Basis
from .wording import say, say_markdown

HERE = Path(__file__).resolve().parent
LOCALE = Path(settings.LOCALE_PATHS[0]) / "de/LC_MESSAGES"
# Modules whose errors reach the person. The checks of specification.py and circuit.py speak to the agents and stay English.
SEEN = ("web/block_views", "pipeline/block_writer", "design/building", "cad/blocks", "web/change_views", "design/changes", "spec/configurator", "design/knowledge", "design/memos", "web/order_views", "engine/parts", "engine/postprocessing", "production/production", "web/project_views", "orders/publishing", "design/rebuild", "web/rebuild_views", "spec/rule_overview", "spec/rulebook", "cad/rules", "engine/toolbox", "web/views", "pipeline/workflow")


def catalogue(name) -> dict:
    """msgid: msgstr of a .po file, plural forms joined."""
    out = {}
    for block in (LOCALE / f"{name}.po").read_text(encoding="utf-8").split("\n\n")[1:]:
        lines = [z for z in block.split("\n") if z and not z.startswith("#")]
        parts, current = {}, None
        for z in lines:
            if m := re.match(r'(msg\w+(?:\[\d\])?) (".*")$', z):
                current = m[1]
                parts[current] = ast.literal_eval(m[2])
            elif current:
                parts[current] += ast.literal_eval(z)
        if parts:
            out[parts["msgid"]] = [w for k, w in parts.items() if k.startswith("msgstr")]
    return out


class Catalogues(SimpleTestCase):
    def test_compiled_files_are_current(self):
        for name in ("django", "messages", "page"):
            compiled = (LOCALE / f"{name}.mo").read_bytes()
            for key, texts in catalogue(name).items():
                for t in texts:
                    self.assertTrue(t, f"{name}.po: no translation for {key!r}")
                    self.assertIn(t.encode(), compiled, f"{name}.mo is older than {name}.po, run msgfmt")

    def test_every_template_text_is_translated(self):
        known = catalogue("django")
        for d in (HERE / "templates").rglob("*.html"):
            for t in re.findall(r'(?:translate|_\()\s*"([^"]+)"', d.read_text(encoding="utf-8")):
                self.assertIn(t, known, d.name)

    def test_every_page_script_text_is_translated(self):
        known = catalogue("page")
        for name in ("page", "blocks"):
            for t in re.findall(r'(?:say|fill)\("([^"]+)"', (HERE / f"static/studio/{name}.js").read_text(encoding="utf-8")):
                self.assertIn(t, known)

    def test_measuring_speaks_german_in_the_app_and_on_the_website(self):
        """measure.js chooses between texts inside say() and fill(), so the list of the website is the measure. Both lists must agree."""
        code, known = (HERE / "static/studio/measure.js").read_text(encoding="utf-8"), catalogue("page")
        website = re.search(r"const GERMAN = \{\n(.*?)\n\}", (HERE.parent / "docs/examples/page.js").read_text(encoding="utf-8"), re.DOTALL)[1]
        website = dict(re.findall(r"^  '([^']+)': '([^']+)',$", website, re.MULTILINE))
        for t in re.findall(r'(?:say|fill)\("([^"]+)"', code):
            self.assertIn(t, website)
        for english, german in website.items():
            self.assertIn(f'"{english}"', code)
            self.assertEqual(known.get(english), [german])

    def test_errors_for_people_are_translated(self):
        missing = []
        with translation.override("de"):
            for name in SEEN:
                for k in ast.walk(ast.parse((HERE / f"{name}.py").read_text(encoding="utf-8"))):
                    if isinstance(k, ast.Raise) and isinstance(k.exc, ast.Call) and getattr(k.exc.func, "id", "") in ("ValueError", "BlockError", "Contradiction") and k.exc.args:
                        a = k.exc.args[0]
                        if isinstance(a, ast.Constant):
                            t = a.value
                        elif isinstance(a, ast.JoinedStr):
                            t = "".join(x.value if isinstance(x, ast.Constant) else "7" for x in a.values)
                        else:
                            continue
                        if re.search("[a-z]{3}", t) and say(t) == t:
                            missing.append(f"{name}.py:{k.lineno} {t}")
        self.assertEqual(missing, [])

    def test_patterns(self):
        self.assertEqual(say("Width in X: allowed is 40 to 300 mm"), "Width in X: allowed is 40 to 300 mm")
        with translation.override("de"):
            self.assertEqual(say("Width in X: allowed is 40 to 300 mm"), "Breite in X: erlaubt ist 40 bis 300 mm")
            self.assertEqual(say("Written by a person"), "Written by a person")
            self.assertEqual(say("No interference from the parts, at least 3 mm"), "No interference from the parts, at least 3 mm")
            self.assertEqual(say_markdown("## Requirements\n\n- Quantity: 2\n\n| Type | x |\n|---|---|\n\n```\n## Requirements\n```"),
                             "## Anforderungen\n\n- Menge: 2\n\n| Typ | x |\n|---|---|\n\n```\n## Requirements\n```")


class Pages(Basis):
    def test_switch(self):
        self.assertContains(self.client.get("/"), "New project")
        self.assertContains(self.client.get("/", headers={"accept-language": "de"}), "Neues Projekt")
        self.assertRedirects(self.client.post("/language", {"language": "de", "next": "/configurators"}), "/configurators")
        self.assertContains(self.client.get("/"), "Neues Projekt")
        self.assertContains(self.client.get("/wording.js"), "Notiz senden")
        self.assertContains(self.client.get("/", headers={"accept-language": "en"}), "Neues Projekt")   # the choice counts more than the browser
        self.client.post("/language", {"language": "en", "next": "/"})
        self.assertContains(self.client.get("/"), "New project")

    def test_projects_configurators_and_versions_belong_together(self):
        v = self.filled()
        p = v.design.project
        with mock.patch.object(workflow, "launch", lambda x, ab=1: workflow.run_pass(x, ab)):
            self.client.post(f"/version/{v.pk}/parameter", {"width": "100"})
        w = Version.objects.get(number=2)
        for url in ("/configurators", f"/project/{p.pk}/designs", f"/project/{p.pk}/versions"):
            r = self.client.get(url)
            self.assertContains(r, f"/project/{p.pk}/")
            self.assertContains(r, "Version 2")
        self.assertContains(r, "from version 1")
        self.client.post("/language", {"language": "de", "next": "/"})
        for url in ("/configurators", f"/project/{p.pk}/designs", f"/project/{p.pk}/versions", f"/project/{p.pk}/", f"/design/{v.design_id}/?v={w.number}",
                    f"/version/{w.pk}/touch_up", f"/project/{p.pk}/specifications", f"/project/{p.pk}/production", f"/project/{p.pk}/rulebook", f"/project/{p.pk}/parts",
                    f"/project/{p.pk}/knowledge", f"/project/{p.pk}/tools", "/machine_park", "/interface", f"/design/{v.design_id}/configurator"):
            r = self.client.get(url)
            self.assertContains(r, 'lang="de"')
            self.assertNotContains(r, "Created by")

    def test_projects_without_versions(self):
        p = Project.create_new("Empty")
        for url in ("/", "/configurators", f"/project/{p.pk}/designs", f"/project/{p.pk}/versions"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(Design.objects.count(), 0)
