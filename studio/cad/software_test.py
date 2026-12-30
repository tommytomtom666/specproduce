"""Runs the tests of the generated software without its hardware. Usage: python -I software_test.py <copy of the software folder> --dest=<result.json>

Locked in like the CAD process: no network, no other files. Unlike there no import list applies, so execution.py starts this only where the lock exists.
"""
import contextlib
import io
import json
import re
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sandbox  # noqa: E402

folder = Path(sys.argv[1]).resolve()
if __name__ == "__main__":
    sandbox.lock_script(folder)

import unittest  # noqa: E402


class Result(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.rows, self.start_time = [], 0.0

    def startTest(self, test):
        super().startTest(test)
        self.start_time = time.monotonic()

    def _row(self, test, status, text=""):
        name = test.id().split(".", 1)[-1]
        self.rows.append({"name": name, "about": (test.shortDescription() or "").strip(), "status": status, "text": text[-1500:], "s": round(time.monotonic() - self.start_time, 2)})

    def addSuccess(self, test):
        self._row(test, "passed")

    def addFailure(self, test, err):
        self._row(test, "failed", self._exc_info_to_string(err, test))

    def addError(self, test, err):
        self._row(test, "failed", self._exc_info_to_string(err, test))

    def addSkip(self, test, reason):
        self._row(test, "skipped", reason)

    def addExpectedFailure(self, test, err):
        self._row(test, "skipped", "expected failure")

    def addUnexpectedSuccess(self, test):
        self._row(test, "failed", "unexpected success")

    def addSubTest(self, test, subtest, err):
        if err:
            self._row(subtest, "failed", self._exc_info_to_string(err, test))


def modules(folder):
    """Each module of the software loads on its own. hardware.py needs the real device and is only compiled."""
    out = []
    for d in sorted(folder.glob("*.py")):
        if d.stem == "hardware":
            compile(d.read_text(encoding="utf-8"), d.name, "exec")
            continue
        try:
            __import__(d.stem)
        except Exception as e:
            out.append(f"{d.name} cannot be loaded without the device: " + "".join(traceback.format_exception_only(e)).strip())
    return out


def main():
    dest = Path(next(a[7:] for a in sys.argv if a.startswith("--dest=")))
    sys.path[:0] = [str(folder), str(folder / "tests")]
    out, res = io.StringIO(), {"ok": True, "rows": [], "error": []}
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            res["error"] = modules(folder)
            loader, result = unittest.TestLoader(), Result()
            loader.discover(str(folder / "tests"), pattern="test_*.py", top_level_dir=str(folder / "tests")).run(result)
            res["rows"] = result.rows
            # A test file that cannot be imported appears as a test of its own
            res["error"] += [re.sub(r"\s+", " ", r["text"])[-400:] for r in result.rows if "_FailedTest" in r["name"]]
    except BaseException as e:   # also sys.exit() in the software
        res |= {"ok": False, "error": ["".join(traceback.format_exception(e))[-2000:]]}
    res["output"] = out.getvalue()[-2000:]
    dest.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
