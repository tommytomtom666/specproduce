"""Checks generated model code before it is executed.

This is a layer of protection against mistakes and simple attacks, not a full sandbox.
"""
import ast

IMPORTS = {"build123d", "math", "copy", "typing", "dataclasses", "itertools", "functools", "__future__", "sheet_metal", "parts", "blocks"}
NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "getattr", "setattr", "delattr",
         "input", "breakpoint", "exit", "quit", "__builtins__", "__loader__", "__spec__"}
ATTRIBUTE = {"os", "sys", "subprocess", "importlib", "shutil", "pathlib", "socket", "builtins", "ctypes", "pickle"}


def _allowed(name, allowed):
    """tools is the tool folder of the project. Its files go through this check as well."""
    return name in allowed or (name or "").split(".")[0] == "tools" and (name or "").count(".") <= 1


def check(code: str, probe: bool = False) -> list[str]:
    """probe: small test script, may import from model and needs neither build nor metrics."""
    allowed = IMPORTS | ({"model"} if probe else set())
    try:
        tree = ast.parse(code)
        compile(tree, "model.py", "exec")  # also finds errors that ast.parse lets through
    except SyntaxError as e:
        return [f"Syntax error in line {e.lineno}: {e.msg}"]
    f = []
    for n in ast.walk(tree):
        item_row = getattr(n, "lineno", "?")
        if isinstance(n, ast.Import):
            f += [f"Line {item_row}: import of {a.name} is not allowed" for a in n.names if not _allowed(a.name, allowed)]
        elif isinstance(n, ast.ImportFrom):
            if n.level or not _allowed(n.module, allowed):
                f.append(f"Line {item_row}: import from {n.module} is not allowed")
            f += [f"Line {item_row}: import of {a.name} is not allowed" for a in n.names
                  if a.name in ATTRIBUTE | NAMES or a.name.startswith(("export", "import", "Export", "Import"))]
        elif isinstance(n, ast.Name) and n.id in NAMES:
            f.append(f"Line {item_row}: {n.id} is not allowed")
        elif isinstance(n, ast.Name) and n.id.startswith(("export", "import")):
            f.append(f"Line {item_row}: {n.id} is not allowed, the app does the export")
        elif isinstance(n, ast.Attribute) and (n.attr.startswith("_") or n.attr in ATTRIBUTE
                                                or n.attr.startswith(("export", "import"))):
            f.append(f"Line {item_row}: access to .{n.attr} is not allowed")
    if probe:
        return f
    function_list = {n.name: len(n.args.args) for n in tree.body if isinstance(n, ast.FunctionDef)}
    if function_list.get("build") != 1:
        f.append("The function build(p) is missing")
    if function_list.get("metrics") != 2:
        f.append("The function metrics(p, part) is missing")
    return f
