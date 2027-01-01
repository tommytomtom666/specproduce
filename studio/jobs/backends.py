"""Who does the jobs. A backend has send(job), which makes sure that jobs.run(job.pk) is called somewhere, and outlives_the_server: does a waiting job survive
a restart of the web server? Choose one with SPECPRODUCE_JOBS in config/settings.py."""
from concurrent.futures import ThreadPoolExecutor
from functools import cache

from django.conf import settings

from . import AI, BUILD, QUICK, run, run_in_thread

AT_ONCE = {AI: 2, BUILD: 1, QUICK: 2}   # jobs at the same time per queue


@cache
def _pool(queue):
    return ThreadPoolExecutor(max_workers=AT_ONCE[queue], thread_name_prefix=f"specproduce-{queue}")


class Threads:
    """In the web server itself. Needs nothing else, for one person on one machine."""
    outlives_the_server = False

    def send(self, job):
        _pool(job.queue).submit(run_in_thread, job.pk)


class Broker:
    """Celery with the message broker under SPECPRODUCE_BROKER, for example Redis. Workers: python manage.py worker."""
    outlives_the_server = True

    def send(self, job):
        broker().send_task("specproduce.run", args=[job.pk], queue=job.queue, retry_policy={"max_retries": 2, "interval_start": 0.2, "interval_step": 0.5})


class Inline:
    """At once and in the same thread, for tests."""
    outlives_the_server = False

    def send(self, job):
        run(job.pk)


@cache
def broker():
    """The Celery application. It only knows one task that runs a job by its number, everything else about a job is in the database."""
    from celery import Celery   # only needed with a broker
    app = Celery("specproduce", broker=settings.SPECPRODUCE_BROKER)
    app.conf.update(task_ignore_result=True, worker_prefetch_multiplier=1, worker_disable_prefetch=True,   # a waiting job must not be stuck behind a long one
                    broker_connection_retry_on_startup=True, worker_hijack_root_logger=False, worker_send_task_events=False,
                    broker_transport_options={"socket_connect_timeout": 3, "socket_timeout": 30})
    app.task(name="specproduce.run", ignore_result=True)(run_in_thread)
    return app
