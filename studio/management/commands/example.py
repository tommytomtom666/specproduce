import json
import os
import shutil
from pathlib import Path

import yaml
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from studio.design import changes, rebuild
from studio.electronics import controls
from studio.engine import toolbox
from studio.pipeline import workflow
from studio.spec import rulebook
from studio.models import Design, Project

SOURCE = Path(__file__).resolve().parents[2] / "example"


class Command(BaseCommand):
    help = "Creates bundled examples that do not exist yet (without a language model). Examples with a file ON_REQUEST take long and are only built when named."

    def add_arguments(self, parser):
        parser.add_argument("folder", nargs="?", help="Build only this one, such as 10_octopus_night_light")

    def handle(self, *args, folder=None, **kw):
        if folder:
            chosen = next((p for p in SOURCE.iterdir() if p.name == folder and (p / "spec.json").exists()), None)
            if not chosen:
                raise CommandError(f"There is no example {folder}")
            if (chosen / "ON_REQUEST").exists():
                settings.SPECPRODUCE_TIME_LIMIT = max(settings.SPECPRODUCE_TIME_LIMIT, 7200)
                os.environ.setdefault("SPECPRODUCE_PROCESSES", "3")   # each needs up to 4 GB for it
            return self.load(chosen)
        # Remembered list, so that a deleted example stays deleted and a new one is added after an update
        listing = settings.DATA_DIR / "examples.json"
        known = json.loads(listing.read_text(encoding="utf-8")) if listing.exists() else []
        for folder in sorted(p for p in SOURCE.iterdir() if (p / "spec.json").exists() and not (p / "ON_REQUEST").exists()):
            title = json.loads((folder / "spec.json").read_text(encoding="utf-8"))["designation"]
            if folder.name not in known:
                if not Design.objects.filter(example=True, title=title).exists():
                    self.load(folder)
                known.append(folder.name)
                listing.write_text(json.dumps(known), encoding="utf-8")
            else:
                self.catch_up(folder, title)
        for d in sorted((SOURCE / "combinations").glob("*.yaml")):
            if f"combinations/{d.stem}" not in known and self.combine(d):
                known.append(f"combinations/{d.stem}")
                listing.write_text(json.dumps(known), encoding="utf-8")

    def catch_up(self, folder, title):
        """After an update of the app an example may have got connections and further changes. One that somebody has worked on stays as it is."""
        design = Design.objects.filter(example=True, title=title).first()
        if not design or not (folder / "connections.yaml").exists() or (design.folder / "connections.yaml").exists():
            return
        later = [v for v in design.versions.filter(for_order=False).order_by("number") if v.number > 1]
        steps = sorted((folder / "changes").glob("*"))
        titles = [yaml.safe_load((d / "change.yaml").read_text(encoding="utf-8"))["title"] for d in steps]
        if [(changes.head(v) or {}).get("title") if v.change else None for v in later] != titles[:len(later)] or any(changes.is_open(v) for v in later):
            return
        if all([self.change(design, d) for d in steps[len(later):]]):
            shutil.copy2(folder / "connections.yaml", design.folder / "connections.yaml")

    def combine(self, file):
        """A combination of two examples, connected and built like one put together on the page."""
        from studio.combining import assembly
        job = yaml.safe_load(file.read_text(encoding="utf-8"))
        designs = [Design.objects.filter(example=True, title=x["design"]).first() for x in job["members"]]
        if None in designs:
            return False
        self.stdout.write(f"Building combination: {job['name']}")
        self.stdout.flush()
        try:
            c = assembly.start(job["name"], designs[0])
            members = list(c.members.all())
            for x, design in zip(job["members"][1:], designs[1:]):
                members.append(assembly.attach(c, members[x["parent"] - 1], x["onto"], design, x["own"]))
        except ValueError as e:
            self.stdout.write(f"  skipped: {e}")
            return False
        assembly.run_build(c.pk)
        return True

    def load(self, folder):
        text = (folder / "description.txt").read_text(encoding="utf-8").strip()
        title = json.loads((folder / "spec.json").read_text(encoding="utf-8"))["designation"]
        self.stdout.write(f"Building example: {title}. This takes a few minutes on the first start.")
        self.stdout.flush()
        p = Project.create_new(title, text, example=True)
        for d in (folder / "knowledge").glob("*.md"):
            shutil.copy2(d, p.folder / "knowledge" / d.name)
        if (folder / "parts").is_dir():
            shutil.copytree(folder / "parts", p.folder / "parts", dirs_exist_ok=True)
        if (folder / "rulebook.yaml").exists():
            shutil.copy2(folder / "rulebook.yaml", rulebook.file(p))
        b = Design.objects.create(project=p, title=title, description=text, example=True)
        b.folder.mkdir(parents=True, exist_ok=True)
        for name in ("configurator.yaml", "connections.yaml"):
            if (folder / name).exists():
                shutil.copy2(folder / name, b.folder / name)
        v = workflow.create_version(b, text)
        for name in workflow.TAKEOVER:
            shutil.copy2(folder / name, v.folder / name)
        controls.adopt(folder, v.folder)
        if (folder / "blocks").is_dir():
            shutil.copytree(folder / "blocks", v.folder / "blocks", ignore=shutil.ignore_patterns("__pycache__"))
        if (folder / "original").is_dir():   # Rebuild: uploaded files and findings belong to it
            shutil.copytree(folder / "original", rebuild.folder(v))
            rebuild.survey(rebuild.folder(v))
        rulebook.pass_along(v)
        if (folder / "agent_run.json").exists():   # Log of a real agent run
            shutil.copy2(folder / "origin.txt", v.folder / "origin.txt")
            job = json.loads((folder / "agent_run.json").read_text(encoding="utf-8"))
            v.tokens_in, v.tokens_out = job["tokens_in"], job["tokens_out"]
            v.web_research = job["web_research"]
            v.save(update_fields=["tokens_in", "tokens_out", "web_research"])
            for stage, kind, item_row in job["events"]:
                v.log(stage, item_row, kind)
        else:
            v.log(1, "Bundled example: Claude wrote the analysis and code in advance, not the agent of this app. Stage 3 runs for real.")
        workflow.run_pass(v, ab=3)
        for d in sorted((folder / "changes").glob("*")):
            if not self.change(b, d):   # the next change builds on this one
                break

    def change(self, design, folder):
        """A change that was specified and built in advance goes through the same way as a new one: apply, build, accept."""
        head = yaml.safe_load((folder / "change.yaml").read_text(encoding="utf-8"))
        self.stdout.write(f"  with the change: {head['title']}")
        self.stdout.flush()
        try:
            v = changes.create(design, head["wish"], head["title"])
        except ValueError as e:   # the first version could not be built, its page says why
            self.stdout.write(f"  skipped: {e}")
            return False
        for name in changes.DOCUMENTS:
            if (folder / name).exists():
                changes.store(v, name, (folder / name).read_text(encoding="utf-8"))
        changes.apply(v)
        toolbox.adopt(folder, v.folder)
        shutil.copy2(folder / "model.py", v.folder / "model.py")
        controls.adopt(folder, v.folder)
        v.log(1, "Bundled example: Claude wrote the change and its code in advance, not the agent of this app. The checks run for real.")
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        if changes.is_open(v) and v.status in ("done", "deviation"):
            changes.accept(v)
            return True
        self.stdout.write(f"  The change could not be accepted, status {v.status}")
        return False
