import json
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from studio import workflow, configurator, rebuild, rulebook
from studio.models import Design, Project

SOURCE = Path(__file__).resolve().parents[2] / "example"


class Command(BaseCommand):
    help = "Creates bundled examples that do not exist yet (without a language model)."

    def handle(self, *args, **kw):
        # Remembered list, so that a deleted example stays deleted and a new one is added after an update
        listing = settings.DATA_DIR / "examples.json"
        known = json.loads(listing.read_text(encoding="utf-8")) if listing.exists() else []
        for folder in sorted(p for p in SOURCE.iterdir() if (p / "spec.json").exists()):
            title = json.loads((folder / "spec.json").read_text(encoding="utf-8"))["designation"]
            if folder.name not in known:
                if not Design.objects.filter(example=True, title=title).exists():
                    self.load(folder)
                known.append(folder.name)
                listing.write_text(json.dumps(known), encoding="utf-8")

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
        if (folder / "configurator.yaml").exists():
            b.folder.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder / "configurator.yaml", configurator.file(b))
        v = workflow.create_version(b, text)
        for name in workflow.TAKEOVER:
            shutil.copy2(folder / name, v.folder / name)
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
