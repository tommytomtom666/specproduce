"""One row per job, see __init__.py."""
from datetime import timedelta

from django.db import models
from django.utils import timezone

from . import LOST_AFTER


class Job(models.Model):
    class State(models.TextChoices):
        WAITING = "waiting", "Waiting"
        RUNNING = "running", "Running"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        LOST = "lost", "Lost"

    task = models.CharField(max_length=60)
    args = models.JSONField(default=list)
    key = models.CharField(max_length=120, blank=True, db_index=True, help_text="What the job is about, such as version:12")
    queue = models.CharField(max_length=10)
    state = models.CharField(max_length=10, choices=State.choices, default=State.WAITING)
    cancel = models.BooleanField(default=False, help_text="Someone asked it to stop")
    error = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)
    started = models.DateTimeField(null=True)
    beat = models.DateTimeField(null=True, help_text="Last sign of life")
    finished = models.DateTimeField(null=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.task} {self.key}".strip()

    @property
    def active(self):
        """Waiting, or running with a recent sign of life."""
        return self.state == self.State.WAITING or self.state == self.State.RUNNING and self.beat > timezone.now() - timedelta(seconds=LOST_AFTER)
