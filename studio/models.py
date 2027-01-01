import hashlib
import json
import re
import shutil

from django.conf import settings
from django.db import models
from django.db.models import Max
from django.utils import timezone
from django.utils.text import slugify

from . import storage
from .engine import toolbox


def short_name(text, length=50):
    """File-safe name with umlauts written out."""
    return slugify(re.sub("[äöüßÄÖÜ]", lambda m: {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}[m[0].lower()], text))[:length].strip("-")


class Project(models.Model):
    """A project is a folder on disk: designs with code, knowledge base, configurator. The database only holds the index to it."""
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    short_code = models.SlugField(max_length=70, unique=True, help_text="Name of the project folder, stays fixed after creation")
    basis = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, help_text="Project this one builds on")
    example = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created", "-pk"]

    @classmethod
    def create_new(cls, name, description="", **fields):
        basis = short_name(name) or "project"
        short_code, n = basis, 2
        while cls.objects.filter(short_code=short_code).exists() or (settings.DATA_DIR / "projects" / short_code).exists():
            short_code, n = f"{basis}-{n}", n + 1
        p = cls.objects.create(name=name[:120], description=description, short_code=short_code, **fields)
        (p.folder / "knowledge").mkdir(parents=True, exist_ok=True)
        return p

    @property
    def folder(self):
        return settings.DATA_DIR / "projects" / self.short_code

    def discard(self):
        folder = self.folder
        self.delete()   # fails with ProtectedError or RestrictedError as long as production orders or combinations depend on it
        storage.forget(folder)
        shutil.rmtree(folder, ignore_errors=True)


class Design(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="designs")
    title = models.CharField(max_length=120)
    description = models.TextField()
    example = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    @property
    def folder(self):
        return self.project.folder / "designs" / str(self.pk)

    @property
    def newest(self):
        return self.versions.filter(for_order=False).last()

    @property
    def built(self):
        """Latest version with a finished model, basis for configurator and process plan."""
        return self.versions.filter(status__in=[Version.Status.DONE, Version.Status.DEVIATION], for_order=False).last()


class Version(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        ANALYSIS = "analysis", "Analysis running"
        RELEASE = "release", "Waiting for your approval"
        CODE = "code", "Writing code"
        MODEL = "model", "Building model"
        DONE = "done", "Finished"
        DEVIATION = "deviation", "Finished, requirement violated"
        REJECTED = "rejected", "Change discarded"
        ERROR = "error", "Aborted with error"
        STOPPED = "stopped", "Stopped"

    class Scope(models.TextChoices):
        AUTO = "auto", "Automatic, simple parts short"
        SHORT = "short", "Short analysis"
        FULL = "full", "Full analysis with variants"

    ACTIVE_RUN = [Status.WAITING, Status.ANALYSIS, Status.CODE, Status.MODEL]

    design = models.ForeignKey(Design, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    predecessor = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    base_design = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="derived", help_text="Finished version of another design on which the analysis builds")
    targeted = models.BooleanField(default=False, help_text="Notes on the model: change only the affected parts without a new analysis")
    change = models.SlugField(max_length=70, blank=True, help_text="Folder of the change under openspec/changes/ that this version implements, see changes.py")
    to_accept = models.BooleanField(default=False, help_text="Notes, larger change, uploaded or rewritten code: counts only once the user has accepted it, see changes.py")
    scope = models.CharField(max_length=12, choices=Scope.choices, default=Scope.AUTO)
    instruction = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.WAITING)
    only_parameter = models.BooleanField(default=False)
    for_order = models.BooleanField(default=False, help_text="Built for a position of a customer order. Never the basis of anything else in the project")
    release_needed = models.BooleanField(default=False)
    web_research = models.BooleanField(default=False)
    stop = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    tokens_in = models.PositiveIntegerField(default=0)
    tokens_out = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["design", "number"], name="version_unique")]

    @property
    def folder(self):
        return self.design.folder / f"v{self.number}"

    @property
    def running(self):
        return self.status in self.ACTIVE_RUN

    @property
    def variant(self):
        """Made with the configurator or by hand from a version that counts. It never changes the specification."""
        return self.only_parameter and not self.to_accept and bool(self.predecessor_id)

    @property
    def kind(self):
        """How this version came about, in the words of the version list."""
        if self.for_order:
            return "Order"
        if self.change:
            return "Change"
        if self.instruction.startswith("Code written again from the specification"):
            return "Code written again"
        if self.targeted:
            return "Notes on the model"
        if not self.predecessor_id:
            return "Import" if self.has("original") else "First version"
        if self.instruction.startswith("Building blocks: "):
            return "Building blocks"
        if self.only_parameter:
            if self.instruction.startswith("Manual: "):
                return "Manual edit"
            return "Configurator" if self.instruction.startswith(("Dimensions: ", "Components: ", "Rebuilt with the current rulebook")) else "Uploaded code"
        return "Larger change"

    def text(self, name):
        path = self.folder / name
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def data(self, name):
        raw = self.text(name)
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return None

    def has(self, name):
        return storage.exists(self.folder, name)

    def fingerprint(self):
        """Code with its tools and specification. An acceptance only counts for exactly this model."""
        return hashlib.sha256((self.text("model.py") + self.text("spec.json") + toolbox.source(self.folder) + self._controls()).encode()).hexdigest()

    def _controls(self):
        from .electronics import controls
        return controls.source_text(self.folder)

    def change_open(self):
        """Is the change this version implements still under discussion? Its folder moves to the archive once it is decided, see design/changes.py."""
        return bool(self.change) and (self.design.project.folder / "openspec" / "changes" / self.change).is_dir()

    def open_origin(self):
        """The version waiting to be accepted that this one is or, as a variant of the configurator, comes from: an open change or a proposal. Otherwise None."""
        v = self
        while v:
            if v.change:
                return v if v.change_open() else None
            if v.to_accept:
                return v
            v = v.predecessor if v.only_parameter else None
        return None

    def log(self, stage, text, kind="info"):
        return Event.objects.create(version=self, stage=stage, kind=kind, text=text[:4000])


class Event(models.Model):
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="events")
    stage = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=10, default="info")  # info, tool, text, error
    text = models.TextField()
    duration = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]


class AIModel(models.Model):
    """Which language model does a task, one row per task. Edited in the admin, read by language_models.py."""
    class Task(models.TextChoices):
        SPECIFICATION = "specification", "Specification and research"
        CONCEPT_REVIEW = "concept_review", "Concept review"
        PARTS = "parts", "Details of purchased parts"
        CODE = "code", "Writing code"
        MODEL_REVIEW = "model_review", "Review of the finished model"
        ELECTRONICS = "electronics", "Electronics"
        SOFTWARE = "software", "Software for the device"
        CONTROL_REVIEW = "control_review", "Review of electronics and software"

    class Effort(models.TextChoices):
        LOW = "low", "low"
        MEDIUM = "medium", "medium"
        HIGH = "high", "high"
        XHIGH = "xhigh", "xhigh"
        MAX = "max", "max"

    USED_FOR = {"specification": "Stage 1: requirements, concepts, calculations, changes by specification, web search",
                "concept_review": "Stage 1: independent rating of the concepts",
                "parts": "Suggestion for an uploaded part, from STEP file and data sheet",
                "code": "Stage 2: build123d code, rework, notes on the model, building blocks",
                "model_review": "Stage 2: visual and technical reviewer",
                "electronics": "Stage 2: circuit, wiring list and electrical parts, only for products with electronics",
                "software": "Stage 2: program for the controller of the product with its tests, only if it has one",
                "control_review": "Stage 2: independent reviewer for circuit and software together"}

    task = models.CharField(max_length=20, choices=Task.choices, unique=True, editable=False)
    model = models.CharField(max_length=120)
    effort = models.CharField("thinking effort", max_length=10, choices=Effort.choices)

    class Meta:
        verbose_name, verbose_name_plural = "AI model", "AI models"

    def __str__(self):
        return self.get_task_display()


class Usage(models.Model):
    """What one agent consumed in one step, see costs.py."""
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="usage")
    stage = models.PositiveSmallIntegerField()
    step = models.CharField(max_length=40)
    agent = models.CharField(max_length=60)
    model = models.CharField(max_length=120, blank=True)
    calls = models.PositiveIntegerField(default=0)
    fresh = models.PositiveBigIntegerField(default=0, help_text="Input tokens that did not come from the cache")
    cache_written = models.PositiveBigIntegerField(default=0)
    cache_read = models.PositiveBigIntegerField(default=0)
    output = models.PositiveBigIntegerField(default=0)
    dollars = models.FloatField(default=0, help_text="Amount reported by OpenRouter, otherwise an estimate from the price list")
    unpriced = models.PositiveIntegerField(default=0, help_text="Calls for which no price was known")

    class Meta:
        ordering = ["pk"]
        constraints = [models.UniqueConstraint(fields=["version", "stage", "step", "agent", "model"], name="usage_unique")]


class Order(models.Model):
    """Release of a design for production. Work steps and documents are frozen from here on."""
    number = models.CharField(max_length=20, unique=True)
    version = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="orders")
    qty = models.PositiveIntegerField()
    due_date = models.DateField(null=True, blank=True)
    cancelled = models.BooleanField(default=False)
    confirmed = models.JSONField(default=list, help_text="Mandatory requirements that the app cannot verify and that a person confirmed at the release")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]

    @staticmethod
    def following_number():
        year_no = timezone.localdate().year
        latest = Order.objects.filter(number__startswith=f"FA-{year_no}-").aggregate(n=Max("number"))["n"]
        return f"FA-{year_no}-{int(latest.rsplit('-', 1)[1]) + 1 if latest else 1:04d}"

    @property
    def status(self):
        if self.cancelled:
            return "cancelled"
        state = {s.status for s in self.steps.all()}
        return "done" if state == {"done"} else "pending" if state == {"pending"} else "running"


class Publication(models.Model):
    """A published configurator version. It keeps its version, fields, limits and rules, whatever happens in the project afterwards."""
    design = models.ForeignKey(Design, on_delete=models.CASCADE, related_name="publications")
    number = models.PositiveIntegerField()
    key = models.SlugField(max_length=80, unique=True, help_text="Part of the address of its page")
    version = models.ForeignKey(Version, on_delete=models.CASCADE, related_name="publications")
    config = models.JSONField(help_text="Fields, limits and presets as in configurator.yaml on the day of publishing")
    rules = models.JSONField(default=list, help_text="Rules of the rulebook on the day of publishing")
    note = models.CharField(max_length=300, blank=True)
    closed = models.BooleanField(default=False, help_text="No new orders. Existing ones go on")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["design", "number"], name="publication_unique")]

    @property
    def title(self):
        return self.config["title"]


class CustomerOrder(models.Model):
    """What someone wants from a published configurator: several positions with their own dimensions. A request until the project releases it."""
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        REQUESTED = "requested", "Requested"
        RELEASED = "released", "Released"
        DECLINED = "declined", "Declined"

    number = models.CharField(max_length=20, unique=True)
    publication = models.ForeignKey(Publication, on_delete=models.PROTECT, related_name="customer_orders")
    name = models.CharField(max_length=120, blank=True)
    remark = models.TextField(blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    reply = models.TextField(blank=True, help_text="Reason if the project declines or sends it back")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]

    @staticmethod
    def following_number():
        year_no = timezone.localdate().year
        latest = CustomerOrder.objects.filter(number__startswith=f"AU-{year_no}-").aggregate(n=Max("number"))["n"]
        return f"AU-{year_no}-{int(latest.rsplit('-', 1)[1]) + 1 if latest else 1:04d}"

    @property
    def draft(self):
        return self.status == self.Status.DRAFT


class Position(models.Model):
    """One configuration in an order, such as 10 pieces of size 43. Its model, bill of materials and documents are a version of the design."""
    customer_order = models.ForeignKey(CustomerOrder, on_delete=models.CASCADE, related_name="positions")
    number = models.PositiveIntegerField()
    label = models.CharField(max_length=80, blank=True)
    qty = models.PositiveIntegerField()
    values = models.JSONField(help_text="What was entered, before the rulebook")
    hand = models.JSONField(default=list, help_text="Holes and cut-outs wished for this position, as in hand.json")
    request = models.TextField(blank=True, help_text="Wish that needs a change by the project")
    version = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="positions")
    production = models.OneToOneField(Order, null=True, blank=True, on_delete=models.PROTECT, related_name="position", help_text="Production order after the release")

    class Meta:
        ordering = ["customer_order", "number"]
        constraints = [models.UniqueConstraint(fields=["customer_order", "number"], name="position_unique")]


class WorkStep(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Open"
        RUNNING = "running", "Running"
        INTERRUPTED = "interrupted", "Interrupted"
        DONE = "done", "Finished"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="steps")
    number = models.PositiveIntegerField()
    part = models.CharField(max_length=10, blank=True, help_text="Component, empty for the whole design")
    part_name = models.CharField(max_length=120)
    material = models.CharField(max_length=120, blank=True)
    process = models.CharField(max_length=30)
    workstation = models.CharField(max_length=30)
    workstation_name = models.CharField(max_length=80)
    external = models.BooleanField(default=False)
    qty = models.PositiveIntegerField()
    guideline_min = models.FloatField(null=True)
    details = models.JSONField(default=dict)
    documents = models.JSONField(default=list)
    predecessor = models.JSONField(default=list, help_text="Numbers of the steps that should be finished first")
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.PENDING)
    good = models.PositiveIntegerField(default=0)
    scrap = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "number"]
        constraints = [models.UniqueConstraint(fields=["order", "number"], name="step_unique")]


class Feedback(models.Model):
    step = models.ForeignKey(WorkStep, on_delete=models.CASCADE, related_name="feedback_items")
    kind = models.CharField(max_length=14)
    good = models.PositiveIntegerField(default=0)
    scrap = models.PositiveIntegerField(default=0)
    person = models.CharField(max_length=80, blank=True)
    remark = models.TextField(blank=True)
    key = models.CharField(max_length=80, unique=True, null=True, help_text="Assigned by the terminal so that repeats are not counted twice")
    duration = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
