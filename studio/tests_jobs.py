"""Long work outside the request: every backend has to behave the same."""
import sys
import time
from datetime import timedelta
from unittest import mock

from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from . import jobs
from .engine import execution
from .jobs import backends
from .jobs.models import Job
from .models import Version
from .pipeline import workflow
from .tests import Basis

seen = []


@jobs.task("test.note", queue=jobs.QUICK)
def _note(x):
    if x == "broken":
        raise ValueError("does not work")
    seen.append(x)


@jobs.task("test.patient", queue=jobs.QUICK)
def _patient():
    seen.append(execution.run([sys.executable, "-c", "import time; time.sleep(60)"], None, None, 50, jobs.cancelled)[0])


@override_settings(SPECPRODUCE_JOBS="studio.jobs.backends.Threads")
class Jobs(TransactionTestCase):
    def setUp(self):
        seen.clear()

    @override_settings(SPECPRODUCE_JOBS="studio.jobs.backends.Inline")
    def test_result_error_and_double_delivery(self):
        a = jobs.submit("test.note", 1, key="a")
        jobs.submit("test.note", "broken", key="b")
        jobs.run(a.pk)   # a broker may deliver twice
        self.assertEqual(seen, [1])
        self.assertEqual([jobs.last(k).state for k in "ab"], ["done", "failed"])
        self.assertIn("does not work", jobs.last("b").error)
        self.assertIsNone(jobs.current("a"))

    def test_what_waits_never_starts_after_a_cancel(self):
        with mock.patch.object(backends.Threads, "send"):
            j = jobs.submit("test.note", 1, key="a")
        self.assertEqual(jobs.current("a"), j)
        jobs.cancel("a")
        jobs.run(j.pk)
        self.assertEqual((seen, jobs.last("a").state), ([], "cancelled"))

    @override_settings(SPECPRODUCE_JOBS="studio.jobs.backends.Inline")
    def test_cancelling_ends_the_cad_process(self):
        real, start = execution.subprocess.Popen, time.monotonic()

        def popen(*a, **kw):   # cancelled as soon as the process is there
            p = real(*a, **kw)
            jobs.cancel("p")
            return p
        with mock.patch.object(execution.subprocess, "Popen", popen):
            jobs.submit("test.patient", key="p")
        self.assertEqual((seen, jobs.last("p").state), ([None], "cancelled"))
        self.assertLess(time.monotonic() - start, 20)

    def test_a_broker_that_is_away_shows_as_error(self):
        with mock.patch.object(backends.Threads, "send", side_effect=ConnectionError("no broker")):
            jobs.submit("test.note", 1, key="a")
        self.assertEqual(jobs.last("a").state, "failed")
        self.assertIn("no broker", jobs.last("a").error)

    def test_restart(self):
        """Without a broker everything that was pending is lost. With one, waiting jobs are still in it, and running ones count until they give no sign of life."""
        now = timezone.now()
        for broker, left in ((True, ["waiting", "running", "lost"]), (False, ["lost"] * 3)):
            Job.objects.all().delete()
            for state, beat in (("waiting", None), ("running", now), ("running", now - timedelta(minutes=5))):
                Job.objects.create(task="test.note", key=state, queue="ai", state=state, beat=beat)
            with override_settings(SPECPRODUCE_JOBS=f"studio.jobs.backends.{'Broker' if broker else 'Threads'}"):
                jobs.tidy_up()
            self.assertEqual([j.state for j in Job.objects.all()], left)

    def test_a_worker_waits_for_the_database(self):
        from .management.commands import worker
        self.assertTrue(worker.ready())
        with mock.patch.object(worker, "MigrationExecutor") as e:
            e.return_value.migration_plan.return_value = ["pending"]
            self.assertFalse(worker.ready())
            e.side_effect = worker.OperationalError("locked")
            self.assertFalse(worker.ready())

    def test_through_a_message_broker(self):
        """The same with Celery and its broker in memory, including a worker."""
        from celery.contrib.testing.worker import start_worker
        backends.broker.cache_clear()
        self.addCleanup(backends.broker.cache_clear)
        with override_settings(SPECPRODUCE_JOBS="studio.jobs.backends.Broker", SPECPRODUCE_BROKER="memory://"):
            app = backends.broker()
            app.conf.update(worker_disable_prefetch=False, broker_transport_options={})   # only Redis knows these
            jobs.submit("test.note", "sent", key="a")
            self.assertEqual(jobs.last("a").state, "waiting")
            with start_worker(app, pool="solo", perform_ping_check=False, queues=list(jobs.QUEUES), shutdown_timeout=30):
                self.assertTrue(jobs.wait("a", 20))
        self.assertEqual((seen, jobs.last("a").state), (["sent"], "done"))


class Runs(Basis):
    def test_a_run_whose_worker_is_gone_becomes_an_error(self):
        v = self.filled()
        with mock.patch.object(backends.Inline, "send"):
            workflow.launch(v, ab=3)
        self.assertEqual(jobs.current(f"version:{v.pk}").queue, "build")
        self.assertContains(self.client.get(f"/version/{v.pk}/state?to=0&status=waiting"), "")
        self.assertEqual(Version.objects.get(pk=v.pk).status, "waiting")
        Job.objects.update(state="running", beat=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.client.get(f"/version/{v.pk}/state?to=0&status=waiting")["HX-Refresh"], "true")
        v.refresh_from_db()
        self.assertEqual(v.status, "error")
        self.assertIn("server was stopped", v.error)

    def test_stop_while_still_waiting(self):
        v = self.filled()
        with mock.patch.object(backends.Inline, "send"):
            workflow.launch(v)
        self.client.post(f"/version/{v.pk}/stop")
        self.assertEqual((Version.objects.get(pk=v.pk).status, jobs.last(f"version:{v.pk}").state), ("stopped", "cancelled"))
