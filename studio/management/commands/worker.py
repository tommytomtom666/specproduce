import time
from importlib import import_module

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.utils import OperationalError

from studio import jobs
from studio.jobs.backends import AT_ONCE, Broker, broker


def wait_for_database(pause=2):
    """The web server sets it up. Building the examples afterwards can take long, the workers need not wait for that."""
    while not ready():
        time.sleep(pause)


def ready():
    try:
        e = MigrationExecutor(connection)
        return not e.migration_plan(e.loader.graph.leaf_nodes())
    except OperationalError:   # being written to right now
        return False
    finally:
        connection.close()


class Command(BaseCommand):
    help = "Takes jobs from the message broker and does them. Start as many as you like, next to the web server or on their own."

    def add_arguments(self, parser):
        parser.add_argument("--queues", default=",".join(jobs.QUEUES), help="ai: runs with a language model, build: complete CAD builds, quick: previews")
        parser.add_argument("--at-once", type=int, help="jobs at the same time")

    def handle(self, *args, queues, at_once, **kw):
        if not isinstance(jobs.backend(), Broker):
            raise CommandError("There is no message broker. Set SPECPRODUCE_BROKER, for example redis://localhost:6379/0. Without one the web server does the jobs itself.")
        if unknown := set(queues.split(",")) - set(jobs.QUEUES):
            raise CommandError(f"Unknown queues: {', '.join(sorted(unknown))}")
        import_module("studio.urls")   # knows every page and with them every module that has jobs
        wait_for_database()
        jobs.tidy_up()
        # Threads are enough: the computing happens in CAD processes of their own, the rest is waiting for language models
        broker().worker_main(["worker", "--pool=threads", f"--concurrency={at_once or sum(AT_ONCE[q] for q in queues.split(','))}", f"--queues={queues}",
                              "--loglevel=INFO", "--without-gossip", "--without-mingle", f"--hostname={queues.replace(',', '-')}@%h"])
