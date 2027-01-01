"""The bundled samples: nothing is built by itself, each one is loaded when asked for, with what it needs, and goes on after an interruption."""
import re
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase
from django.utils import timezone, translation

from . import jobs
from .combining.models import Combination
from .jobs.models import Job
from .models import Design, Project, Version
from .pipeline import workflow
from .samples import loading
from .tests import Basis
from .tests_language import catalogue
from .wording import say

HERE = Path(__file__).resolve().parent / "samples"
BRACKET, UNIT, FRAME, ROOF, BINDING, BOTH = "1_mounting_bracket", "3_ventilation_unit", "12_base_frame", "13_unit_roof", "9_snowboard_binding", "unit_with_frame_and_roof"


def built(v, ab=3, llm=None):
    """Instead of the CAD run."""
    (v.folder / "measurement.json").write_text('{"ok": true, "metrics": {}, "checks": [], "bom": []}', encoding="utf-8")
    Version.objects.filter(pk=v.pk).update(status="done")


class Samples(Basis):
    def setUp(self):
        super().setUp()
        loading.catalogue()   # is kept, so it must not see the plan from below
        for c in (mock.patch.object(workflow, "run_pass", side_effect=built),
                  mock.patch.object(loading.assembly, "frozen", side_effect=lambda d: (d.versions.first(), {})),
                  mock.patch.object(loading, "_plan", side_effect=self.plan), mock.patch.object(loading.assembly, "run_build")):
            self.addCleanup(c.stop)
            c.start()

    def plan(self, key):
        """Joining real projects is tested in tests_combining."""
        return {"members": []}

    def state(self, key):
        return loading.state(loading.catalogue()[key])

    def test_first_start_builds_nothing(self):
        with mock.patch("waitress.serve"), mock.patch("sys.stdin.isatty", return_value=False):
            call_command("start", in_container=True, stdout=mock.Mock())
        self.assertFalse(Project.objects.exists() or Job.objects.exists())
        self.assertContains(self.client.get("/"), "/samples")
        self.assertContains(self.client.get("/samples"), "Load</button>", count=len(loading.catalogue()))

    def test_load_one(self):
        self.assertRedirects(self.client.post(f"/samples/load/{BRACKET}"), "/samples")
        self.assertEqual([p.name for p in Project.objects.all()], ["Mounting bracket 80 x 60 x 40"])
        r = self.client.get("/samples")
        self.assertContains(r, f"/project/{Project.objects.get().pk}/designs")
        self.assertNotContains(r, "samples/state")   # nothing to wait for
        self.client.post(f"/samples/load/{BRACKET}")
        self.assertEqual((Project.objects.count(), Job.objects.count()), (1, 1))
        self.assertEqual(self.client.post("/samples/load/nothing").status_code, 404)
        Project.objects.get().discard()
        self.assertEqual(self.state(BRACKET)["state"], "available")

    def test_a_combination_brings_its_projects_along(self):
        self.assertEqual([s.key for s in self.state(BOTH)["needs"]], [UNIT, FRAME, ROOF])
        loading.submit(FRAME)
        self.assertEqual([s.key for s in self.state(BOTH)["needs"]], [UNIT, ROOF])
        loading.submit(BOTH)
        self.assertEqual([self.state(k)["state"] for k in (UNIT, FRAME, ROOF, BOTH)], ["loaded"] * 4)
        self.assertEqual(Project.objects.count(), 3)
        self.assertEqual(loading.design_of(loading.catalogue()[UNIT]).versions.count(), 5)
        self.assertTrue((loading.design_of(loading.catalogue()[ROOF]).built.folder / "tools" / "flat_roof.py").exists())
        self.assertContains(self.client.get("/samples"), f"/combination/{Combination.objects.get().pk}/")

    def test_what_comes_along_is_not_offered_a_second_time(self):
        with mock.patch.object(jobs, "_hand_over"):
            loading.submit(BOTH)
            loading.submit(UNIT)
        self.assertEqual([j.key for j in Job.objects.all()], [f"sample:{BOTH}"])
        self.assertEqual(self.state(UNIT)["state"], "waiting")
        self.assertContains(self.client.get("/samples/state"), "Comes with Ventilation unit with base frame and roof", count=3)
        self.assertContains(self.client.get("/samples/state"), "delay:3s")

    def test_goes_on_after_an_interruption(self):
        """The worker dies during the change, the finished first model stays."""
        def dies(v, ab=3, llm=None):
            if v.change:
                Version.objects.filter(pk=v.pk).update(status="model")
                raise RuntimeError("Power out")
            built(v)
        with mock.patch.object(workflow, "run_pass", side_effect=dies):
            loading.submit(BINDING)
        Job.objects.update(state="lost", error="")
        self.assertEqual((self.state(BINDING)["state"], self.state(BINDING)["step"]), ("broken", 0))
        self.assertContains(self.client.get("/samples"), "Loading was interrupted")
        Job.objects.update(key="sample:other")   # also without a job of its own, when a combination brought it along
        self.assertEqual(self.state(BINDING)["state"], "broken")
        first = Design.objects.get()
        loading.submit(BINDING)
        self.assertEqual(self.state(BINDING)["state"], "loaded", Job.objects.last().error)
        self.assertEqual((Design.objects.get(), first.versions.count()), (first, 2))

    def test_an_error_is_shown_and_an_empty_project_starts_again(self):
        with mock.patch.object(workflow, "run_pass", side_effect=lambda v, ab: Version.objects.filter(pk=v.pk).update(status="error", error="Out of memory")):
            loading.submit(BRACKET)
        self.assertContains(self.client.get("/samples"), ">Out of memory<")
        loading.submit(BRACKET)
        self.assertEqual((self.state(BRACKET)["state"], Project.objects.count()), ("loaded", 1))

    def test_work_of_a_person_is_left_alone(self):
        with mock.patch.object(loading, "_changes", return_value=[]):   # loaded with an older app that had no change yet
            loading.submit(BINDING)
        d = Design.objects.get()
        s = loading.catalogue()[BINDING]
        self.assertEqual(len(loading._open_steps(s.folder, d)), 1)
        built(workflow.create_version(d, "wider", d.versions.get(), only_parameter=True))
        self.assertEqual(loading._open_steps(s.folder, d), [])
        self.assertEqual(self.state(BINDING)["state"], "loaded")

    def test_connections_follow_after_an_update(self):
        loading.submit(FRAME)
        file = Design.objects.get().folder / "connections.yaml"
        loading.catch_up()
        self.assertEqual(Job.objects.count(), 1)
        file.unlink()
        loading.catch_up()
        self.assertTrue(file.exists())

    def test_restart_of_the_web_server_leaves_a_running_load_alone(self):
        v = self.version()
        Version.objects.filter(pk=v.pk).update(status="model")
        job = Job.objects.create(task="samples.load", key="sample:x", queue="build", state="running", beat=timezone.now())
        with mock.patch.object(jobs, "tidy_up"):
            workflow.clean_up()
            self.assertEqual(Version.objects.get(pk=v.pk).status, "model")
            Job.objects.filter(pk=job.pk).update(state="lost")
            workflow.clean_up()
        self.assertEqual(Version.objects.get(pk=v.pk).status, "error")


class Listing(SimpleTestCase):
    def test_every_sample_has_picture_text_and_time(self):
        for s in loading.catalogue().values():
            self.assertTrue(s.shows and s.minutes and (HERE / f"static/samples/{s.picture}.jpg").exists(), s.key)

    def test_everything_is_translated(self):
        own = {}
        for name in ("django", "messages"):
            folder = HERE / "locale/de/LC_MESSAGES"
            with mock.patch("studio.tests_language.LOCALE", folder):
                own[name] = catalogue(name)
            compiled = (folder / f"{name}.mo").read_bytes()
            self.assertTrue(all(t.encode() in compiled for texts in own[name].values() for t in texts), f"{name}.mo is older than {name}.po, run msgfmt")
        for d in (HERE / "templates").rglob("*.html"):
            for t in re.findall(r'translate\s*"([^"]+)"', d.read_text(encoding="utf-8")):
                self.assertIn(t, own["django"])
        with translation.override("de"):
            for s in loading.catalogue().values():
                for t in (s.title, s.shows, loading.INTERRUPTED):
                    self.assertNotEqual(say(t), t)
