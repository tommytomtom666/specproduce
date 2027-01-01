"""Tool folder of a project: tools/<name>.py. Functions that a project needs again and again, such as a flat roof or a snow load.

It fills up by itself: while building, the agent moves reusable functions into a tool. Once the change is accepted, the tool lands in the
project folder, and from then on every agent and every design of the project can use it with: from tools.flat_roof import roof_sheet.
Every version keeps the tools it was built with in its own folder, so a later change to a tool does not alter finished models.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from ..cad.code_check import check

NAME = re.compile(r"[a-z][a-z0-9_]{1,40}")
STATE = "tools.json"   # in the version folder: which tools of the project it started with


@dataclass
class Tool:
    name: str
    path: Path

    @property
    def code(self):
        return self.path.read_text(encoding="utf-8")

    @property
    def tree(self):
        try:
            return ast.parse(self.code)
        except SyntaxError:   # edited by hand outside the app
            return ast.parse("")

    @property
    def purpose(self):
        return (ast.get_docstring(self.tree) or "").strip()

    @property
    def title(self):
        return self.purpose.splitlines()[0] if self.purpose else ""

    @property
    def functions(self):
        """[(call, first sentence)] of everything another file may use."""
        return [(f"{n.name}({ast.unparse(n.args)})", (ast.get_docstring(n) or "").strip().split("\n")[0]) for n in self.tree.body
                if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]


def folder(project) -> Path:
    return project.folder / "tools"


def listing(basis: Path) -> list[Tool]:
    return [Tool(d.stem, d) for d in sorted((basis / "tools").glob("*.py")) if NAME.fullmatch(d.stem)]


def find(project, name) -> Tool | None:
    return next((t for t in listing(project.folder) if t.name == name), None)


def fingerprint(basis: Path) -> dict[str, str]:
    return {t.name: hashlib.sha256(t.path.read_bytes()).hexdigest() for t in listing(basis)}


def source(basis: Path) -> str:
    """All tools and building blocks as one text, for everything that depends on the code of a version."""
    return "".join(f"\n# tools/{t.name}.py\n{t.code}" for t in listing(basis)) + "".join(f"\n# blocks/{d.name}\n{d.read_text(encoding='utf-8')}" for d in sorted((basis / "blocks").glob("*.py")))


def imported(code: str) -> set[str]:
    """Names of the tools that a piece of code uses."""
    try:
        nodes = list(ast.walk(ast.parse(code)))
    except SyntaxError:
        return set()
    out = {a.name.split(".")[1] for n in nodes if isinstance(n, ast.Import) for a in n.names if a.name.startswith("tools.")}
    for n in nodes:
        if isinstance(n, ast.ImportFrom) and n.module == "tools":
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and (n.module or "").startswith("tools."):
            out.add(n.module.split(".")[1])
    return out


def used(basis: Path, code: str) -> set[str]:
    """Also the tools that a used tool needs itself."""
    known, out, pending = {t.name: t for t in listing(basis)}, set(), imported(code)
    while pending:
        name = pending.pop()
        if name not in out and name in known:
            out.add(name)
            pending |= imported(known[name].code)
    return out


def errors(name: str, code: str) -> list[str]:
    """What prevents a tool from being saved."""
    if not NAME.fullmatch(name):
        return ["The name may only contain lowercase letters, digits and _ and must start with a letter"]
    if f := check(code, probe=True):
        return f
    tree = ast.parse(code)
    f = [] if ast.get_docstring(tree) else ["The first line must be a docstring that says what the tool is for"]
    function_list = [n for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
    if not function_list:
        f.append("A tool needs at least one function")
    f += [f"{n.name} needs a docstring with meaning and unit of the arguments" for n in function_list if not ast.get_docstring(n)]
    if name in imported(code):
        f.append("A tool cannot import itself")
    return f


def save(basis: Path, name: str, code: str):
    code = code.replace("\r\n", "\n").strip() + "\n"
    if f := errors(name, code):
        raise ValueError("\n".join(f))
    (basis / "tools").mkdir(parents=True, exist_ok=True)
    (basis / "tools" / f"{name}.py").write_text(code, encoding="utf-8")


def overview(basis: Path) -> str:
    """For the agents: name, purpose and calls of every tool, not the source."""
    return "\n".join(f"- tools.{t.name}: {t.title}\n" + "\n".join(f"    {call}: {text}" for call, text in t.functions) for t in listing(basis))


# ---------------------------------------------------------------- Way into a version and back
def adopt(start: Path, to: Path):
    """Takes over the tools and building blocks of another version unchanged."""
    if (start / "blocks").is_dir():
        shutil.copytree(start / "blocks", to / "blocks", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    if (start / "tools").is_dir():
        shutil.copytree(start / "tools", to / "tools", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    if (start / STATE).exists():
        shutil.copy2(start / STATE, to / STATE)


def pass_along(version, *earlier):
    """Tools of the previous version, then those of the project on top: what the project has is the newer state."""
    for v in filter(None, earlier):
        adopt(v.folder, version.folder)
    adopt(version.design.project.folder, version.folder)
    (version.folder / STATE).write_text(json.dumps(fingerprint(version.design.project.folder)), encoding="utf-8")


def promote(version) -> list[str]:
    """Tools that this version created or improved go into the project folder, provided its model uses them. Returns what happened, one sentence each."""
    project, start, out = version.design.project, version.data(STATE) or {}, []
    now, own = fingerprint(project.folder), fingerprint(version.folder)
    for name in sorted(used(version.folder, version.text("model.py"))):
        if own[name] == now.get(name):
            continue
        if now.get(name) != start.get(name):   # someone changed it in the project in the meantime, their state stays
            out.append(f"Tool {name} was changed in the project in the meantime. The state of this version stays only in its folder")
            continue
        folder(project).mkdir(parents=True, exist_ok=True)
        shutil.copy2(version.folder / "tools" / f"{name}.py", folder(project) / f"{name}.py")
        out.append(f"Tool {name} {'updated' if name in now else 'added'} in the tool folder of the project")
    return out


def usage(project) -> dict[str, list]:
    """{tool: designs whose latest model uses it}"""
    out = {}
    for b in project.designs.all():
        if v := b.built:
            for name in used(v.folder, v.text("model.py")):
                out.setdefault(name, []).append(b)
    return out


# ---------------------------------------------------------------- For the code agent
def agent_tool(version):
    from langchain_core.tools import tool   # not needed by the CAD process and the start of the server

    @tool
    def tool_save(name: str, code: str) -> str:
        """Creates or replaces the tool /tools/<name>.py, a module with functions that this project will need again: a recurring assembly such as a flat roof,
        a cut-out with collar, a load assumption. Arguments instead of fixed dimensions, no access to p. The module and every function need a docstring."""
        try:
            save(version.folder, name, code)
        except ValueError as e:
            return f"ERROR, not saved:\n{e}"
        t = next(t for t in listing(version.folder) if t.name == name)
        return f"Saved. In model.py: from tools.{name} import {', '.join(c.split('(')[0] for c, _ in t.functions)}"
    return tool_save


# ---------------------------------------------------------------- Building blocks on top of model.py, see design/building.py
def write_blocks(folder: Path, codes: dict[str, str]):
    shutil.rmtree(folder / "blocks", ignore_errors=True)
    if codes:
        (folder / "blocks").mkdir(parents=True)
        for n, c in codes.items():
            (folder / "blocks" / f"{n}.py").write_text(c, encoding="utf-8")
