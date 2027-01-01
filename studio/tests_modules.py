"""The modules and their direction. A module may only use what stands before it, so that each one can be exchanged or taken out without touching the ones below."""
import ast
from pathlib import Path

from django.test import SimpleTestCase

HERE = Path(__file__).resolve().parent
# From the bottom up. Names without a folder are single files
ORDER = ["wording", "jobs", "storage", "cad", "spec", "engine", "electronics", "models", "production", "design", "ai", "pipeline", "orders", "combining", "samples", "web"]


def imports(file):
    """(line, first part of the path below studio, also inside functions) of every import of our own code."""
    place = file.relative_to(HERE).parts[:-1]
    for n in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.level:
            base = [*place[:len(place) - n.level + 1], *(n.module or "").split(".")]
            base = [x for x in base if x]
            yield from ((n.lineno, base[0]) for _ in [0] if base)
            if not base:
                yield from ((n.lineno, a.name) for a in n.names)
        elif isinstance(n, ast.ImportFrom) and (n.module or "").startswith("studio"):
            yield n.lineno, (n.module.split(".") + [n.names[0].name])[1]
        elif isinstance(n, ast.Import):
            yield from ((n.lineno, a.name.split(".")[1]) for a in n.names if a.name.startswith("studio."))


class Modules(SimpleTestCase):
    def test_every_module_only_uses_those_below(self):
        wrong = []
        for name in ORDER:
            files = sorted((HERE / name).rglob("*.py")) if (HERE / name).is_dir() else [HERE / f"{name}.py"]
            self.assertTrue(files, name)
            for f in files:
                wrong += [f"{f.relative_to(HERE)}:{line} uses {used}" for line, used in imports(f) if used not in ORDER[:ORDER.index(name) + 1]]
        self.assertEqual(wrong, [], "See ARCHITECTURE.md for the order of the modules")

    def test_every_folder_has_its_place(self):
        """A new module has to be entered in ORDER, otherwise nothing checks it."""
        known = {*ORDER, "example", "management", "migrations", "static", "templates", "templatetags", "__pycache__"}
        self.assertEqual({d.name for d in HERE.iterdir() if d.is_dir() and not d.name.startswith(".")} - known, set())

    def test_the_geometry_kernel_runs_without_the_app(self):
        """cad/ runs in a locked process of its own that sees neither Django nor the other modules."""
        for f in (HERE / "cad").glob("*.py"):
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                names = [n.module or ""] if isinstance(n, ast.ImportFrom) else [a.name for a in n.names] if isinstance(n, ast.Import) else []
                self.assertFalse([x for x in names if x.split(".")[0] in ("django", "studio")], f.name)
