"""Long work outside the web request: AI runs, CAD builds, previews.

The other modules only know the functions below. Who does the work is a setting: threads of the server (Threads, the default on your own machine) or
workers that take their jobs from a message broker (Broker, in Docker). See backends.py for writing another one.

    @jobs.task("preview.build", queue=jobs.QUICK)
    def _build(folder): ...

    jobs.submit("preview.build", "a/b", key="preview:7")     # starts it, arguments have to be JSON
    jobs.current("preview:7")                                # the job while it waits or runs, otherwise None
    jobs.cancel("preview:7")                                 # asks it to stop, inside the function jobs.cancelled() is true from then on

The state of every job is a row in the database, so that the web server knows it no matter where the job runs. A running job gives a sign of life every few
seconds. If that stops, the job counts as lost.
"""
from __future__ import annotations

import contextvars
import logging
import threading
import time
from collections.abc import Callable
from datetime import timedelta

from django.conf import settings
from django.db import close_old_connections, connection, transaction
from django.utils import timezone
from django.utils.module_loading import import_string

log = logging.getLogger(__name__)
AI, BUILD, QUICK = QUEUES = ("ai", "build", "quick")   # hours with a language model, minutes of CAD, seconds while someone is waiting
SIGN_OF_LIFE = 10   # seconds between two signs of life
LOST_AFTER = 60
KEEP_DAYS = 14

_tasks: dict[str, tuple[Callable, str]] = {}
_current: contextvars.ContextVar[str | None] = contextvars.ContextVar("job", default=None)


def task(name: str, queue: str = BUILD):
    if queue not in QUEUES:
        raise ValueError(f"Unknown queue {queue}")

    def enter(f):
        _tasks[name] = (f, queue)
        return f
    return enter


def backend():
    return import_string(settings.SPECPRODUCE_JOBS)()


# ---------------------------------------------------------------- For the modules that want something done
def submit(name: str, *args, key: str = "", queue: str = ""):
    """Starts as soon as the surrounding database transaction is through. Returns the job."""
    from .models import Job
    job = Job.objects.create(task=name, args=list(args), key=key, queue=queue or _tasks[name][1])
    transaction.on_commit(lambda: _hand_over(job))
    return job


def _hand_over(job):
    from .models import Job
    try:
        backend().send(job)
    except Exception as e:   # the page shows the job as failed, the request itself has worked
        log.exception("Job %s could not be handed over", job.pk)
        Job.objects.filter(pk=job.pk, state=Job.State.WAITING).update(state=Job.State.FAILED, finished=timezone.now(), error=f"The job could not be handed over: {e}"[:2000])


def last(key: str):
    from .models import Job
    return Job.objects.filter(key=key).last()


def current(key: str):
    """The latest job with this key while it waits or runs."""
    job = last(key)
    return job if job and job.active else None


def busy(without: str = "") -> bool:
    """Does any job wait or run, apart from those of one task?"""
    from .models import Job
    return any(j.active for j in Job.objects.filter(state__in=[Job.State.WAITING, Job.State.RUNNING]).exclude(task=without))


def cancel(key: str):
    """What still waits never starts, what runs is asked to stop."""
    from .models import Job
    mine = Job.objects.filter(key=key)
    mine.filter(state=Job.State.WAITING).update(state=Job.State.CANCELLED, finished=timezone.now())
    mine.filter(state=Job.State.RUNNING).update(cancel=True)


def wait(key: str, seconds: float) -> bool:
    """Until no job with this key is active any more. False if the time was not enough."""
    from .models import Job
    until = time.monotonic() + seconds
    while any(j.active for j in Job.objects.filter(key=key, state__in=[Job.State.WAITING, Job.State.RUNNING])):
        if time.monotonic() > until:
            return False
        time.sleep(0.05)
    return True


# ---------------------------------------------------------------- For the function that does the work
def cancelled() -> bool:
    """Has someone asked the job this code runs in to stop? False outside of a job."""
    from .models import Job
    pk = _current.get()
    return bool(pk) and not Job.objects.filter(pk=pk, cancel=False).exists()


# ---------------------------------------------------------------- For the backends
def run(pk: str):
    """Does one job. A job that is delivered twice only runs once."""
    from .models import Job
    if not Job.objects.filter(pk=pk, state=Job.State.WAITING).update(state=Job.State.RUNNING, started=timezone.now(), beat=timezone.now()):
        return
    job, over = Job.objects.get(pk=pk), threading.Event()
    threading.Thread(target=_signs_of_life, args=(pk, over), daemon=True).start()
    token, error = _current.set(pk), ""
    try:
        _tasks[job.task][0](*job.args)
    except Exception as e:
        log.exception("Job %s %s", job.task, job.key)
        error = f"{type(e).__name__}: {e}"[:2000]
    finally:
        over.set()
        _current.reset(token)
        state = Job.State.FAILED if error else Job.State.CANCELLED if Job.objects.filter(pk=pk, cancel=True).exists() else Job.State.DONE
        Job.objects.filter(pk=pk).update(state=state, error=error, finished=timezone.now())


def _signs_of_life(pk, over):
    from .models import Job
    while not over.wait(SIGN_OF_LIFE):
        try:
            Job.objects.filter(pk=pk).update(beat=timezone.now())
        except Exception:   # the database is busy for a moment, the next sign follows
            log.warning("No sign of life for job %s", pk, exc_info=True)
        finally:
            connection.close()


def run_in_thread(pk: str):
    close_old_connections()
    try:
        run(pk)
    finally:
        close_old_connections()


def tidy_up():
    """At the start of the server: what nobody works on any more is lost, old rows go."""
    from .models import Job
    now = timezone.now()
    gone = Job.objects.filter(state=Job.State.RUNNING, beat__lt=now - timedelta(seconds=LOST_AFTER))
    if not backend().outlives_the_server:
        gone = Job.objects.filter(state__in=[Job.State.WAITING, Job.State.RUNNING])
    gone.update(state=Job.State.LOST, finished=now)
    Job.objects.filter(finished__lt=now - timedelta(days=KEEP_DAYS)).delete()
