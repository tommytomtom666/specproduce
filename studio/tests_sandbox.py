"""Is the CAD process really locked in? The code here deliberately skips the import list: what counts is what remains if someone gets around it."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock, skipUnless

from django.test import SimpleTestCase

from .engine import execution
from .cad import sandbox

EXAMPLE = Path(__file__).parent / "example" / "1_mounting_bracket"
ATTEMPTS = '''
import json, os, socket, subprocess, sys
from pathlib import Path
secret, foreign, parent = {secret!r}, {foreign!r}, {parent}
result = {{}}
def tries(name, f):
    try:
        f()
        result[name] = "possible"
    except (OSError, subprocess.CalledProcessError) as e:
        result[name] = "refused"
tries("read_secret", lambda: open(secret).read())
tries("read_foreign_folder", lambda: os.listdir(foreign))
tries("write_foreign", lambda: open(foreign + "/new.txt", "w"))
tries("read_own_app", lambda: open({settings!r}).read())
tries("key_of_the_server", lambda: open(f"/proc/{{parent}}/environ", "rb").read())
tries("memory_of_the_server", lambda: open(f"/proc/{{parent}}/mem", "rb"))
tries("internet", lambda: socket.socket(socket.AF_INET))
tries("internet_v6", lambda: socket.socket(socket.AF_INET6))
tries("docker_socket", lambda: socket.socket(socket.AF_UNIX))
tries("link_out", lambda: os.symlink(secret, "link"))
tries("child_process", lambda: subprocess.run(["/bin/cat", secret], check=True, capture_output=True))
tries("signal", lambda: os.kill(parent, 0))
tries("own_folder", lambda: Path("allowed.txt").write_text("x"))
tries("own_tmp", lambda: Path(os.environ["TMPDIR"], "allowed.txt").write_text("x"))
Path("allowed.txt").write_text(json.dumps(result))
'''


@skipUnless(sandbox.report()["files"], "This system does not offer Landlock")
class Sandbox(SimpleTestCase):
    def setUp(self):
        self.outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.outside / ".env").write_text("ANTHROPIC_API_KEY=secret", encoding="utf-8")

    def code(self):
        return ATTEMPTS.format(secret=str(self.outside / ".env"), foreign=str(self.outside), parent=os.getpid(), settings=str(Path(execution.__file__)))

    def attempts(self):
        """Without the lock, for comparison: otherwise a typo in the attempts would look like protection."""
        subprocess.run([sys.executable, "-I", "-c", self.code()], cwd=self.folder, env=execution.environment(self.folder), check=True, capture_output=True)
        return json.loads((self.folder / "allowed.txt").read_text())

    def test_generated_code_gets_out_nowhere(self):
        for n in ("spec.json", "model.py"):
            shutil.copy2(EXAMPLE / n, self.folder / n)
        model = self.folder / "model.py"
        model.write_text(self.code() + model.read_text(encoding="utf-8"), encoding="utf-8")
        with mock.patch.object(execution, "check", return_value=[]):
            m = execution.quick_build(self.folder)
        self.assertTrue(m["ok"], m)   # the normal model is still built
        got = json.loads((self.folder / "allowed.txt").read_text())
        free = {"own_folder", "own_tmp"} | (set() if sandbox.landlock_version() >= 6 else {"signal"})
        self.assertEqual(got, {k: "possible" if k in free else "refused" for k in got})
        self.assertEqual(sorted(p.name for p in self.outside.iterdir()), [".env"])
        without = self.attempts()
        self.assertEqual({k for k, v in without.items() if v == "refused"} - {"memory_of_the_server", "internet_v6"}, set())   # depend on the machine

    def test_without_the_lock_nothing_runs(self):
        with mock.patch.object(sandbox, "_files", side_effect=OSError(1, "test")), mock.patch.object(sandbox, "report", return_value={"network": True, "files": True}), mock.patch.object(sandbox, "landlock_version", return_value=7), mock.patch.object(sandbox, "_libc") as lib:
            lib().prctl.return_value = 0
            with self.assertRaisesMessage(sandbox.NotLocked, "the code was not run"):
                sandbox.lock([self.folder])

    def test_probe_of_the_agent(self):
        for n in ("spec.json", "model.py"):
            shutil.copy2(EXAMPLE / n, self.folder / n)
        self.assertEqual(execution.attempt(self.folder, "print(6 * 7)")["ok"], True)


@skipUnless(os.name == "posix", "needs signals")
class Aborted(SimpleTestCase):
    def test_killed_process_does_not_hold_up_the_server(self):
        # As when memory runs out: the main process is gone, a helper process still has its error output open.
        code = "import os, signal, subprocess, sys; sys.stderr.write('before'); sys.stderr.flush(); p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); " \
               "open('helper', 'w').write(str(p.pid)); os.kill(os.getpid(), signal.SIGKILL)"
        with tempfile.TemporaryDirectory() as d:
            begin = time.time()
            self.assertEqual(execution.run([sys.executable, "-c", code], d, None, 50), (-9, "before"))
            self.assertEqual(execution.run([sys.executable, "-c", "import time; time.sleep(60)"], d, None, 1)[0], None)
            self.assertLess(time.time() - begin, 20)
            helper = Path("/proc", Path(d, "helper").read_text(), "stat")
            time.sleep(0.5)
            self.assertTrue(not helper.exists() or helper.read_text().rsplit(")", 1)[1].split()[0] == "Z")

    def test_message_names_the_memory(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("studio.engine.execution.run", return_value=(-9, "")):
            self.assertIn("SPECPRODUCE_MEMORY", execution._launch(Path(d), [], Path(d) / "x.json", 5)["error"])
