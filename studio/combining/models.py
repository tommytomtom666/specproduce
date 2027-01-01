import shutil

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .. import storage


class Combination(models.Model):
    """Several projects joined at their connections, such as a ventilation unit on a base frame."""
    class Status(models.TextChoices):
        DRAFT = "draft", "Not built yet"
        BUILDING = "building", "Being built"
        DONE = "done", "Finished"
        DEVIATION = "deviation", "Finished, requirement violated"
        ERROR = "error", "Aborted with error"

    name = models.CharField(max_length=120)
    home = models.OneToOneField("studio.Design", null=True, blank=True, on_delete=models.CASCADE, related_name="attached", help_text="The project whose configurator shows this combination. Empty for one that stands on its own")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    error = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]

    @property
    def folder(self):
        return settings.DATA_DIR / "combinations" / str(self.pk)

    def discard(self):
        with transaction.atomic():
            for m in self.members.order_by("-number"):
                m.delete()
            self.delete()


class Member(models.Model):
    """One project in a combination. It keeps its version, fields, rules and connections until somebody updates it, whatever happens in the project."""
    combination = models.ForeignKey(Combination, on_delete=models.CASCADE, related_name="members")
    number = models.PositiveIntegerField()
    version = models.ForeignKey("studio.Version", on_delete=models.RESTRICT, related_name="combined")
    frozen = models.JSONField(help_text="Fields, rules and connections as on the day it was added or updated")
    values = models.JSONField(default=dict, help_text="What was entered. Values that follow another project are not in here")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.RESTRICT, related_name="children", help_text="The project it is attached to, empty for the first one")
    own = models.CharField(max_length=40, blank=True, help_text="Its own connection used for that")
    onto = models.CharField(max_length=40, blank=True, help_text="The connection of the parent")
    built = models.ForeignKey("studio.Version", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", help_text="Exact model of the last complete build")

    class Meta:
        ordering = ["combination", "number"]
        constraints = [models.UniqueConstraint(fields=["combination", "number"], name="member_unique"),
                       models.UniqueConstraint(fields=["parent", "onto"], name="connection_used_once")]

    @property
    def title(self):
        return self.version.design.title


@receiver(post_delete, sender=Combination)
def _forget_files(instance, **_):
    """Also when it goes together with the project whose configurator showed it."""
    storage.forget(instance.folder)
    shutil.rmtree(instance.folder, ignore_errors=True)


@receiver(post_delete, sender=Member)
def _forget_exact_model(instance, **_):
    from . import assembly
    transaction.on_commit(lambda: assembly.release_if_unused(instance.built_id))
