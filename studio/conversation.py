"""Agent conversations on disk: after every step the state is written to a file. If a run aborts, it continues at the same point.

The file only grows at the end, one store entry per line. It lies next to the version folder and not inside it so that the agents do not read it.
"""
import base64
import json
import shutil
import threading
from importlib.metadata import version as package_version

from langgraph.checkpoint.memory import InMemorySaver


def _pack(x):
    if isinstance(x, bytes):
        return {"b": base64.b64encode(x).decode()}
    return [_pack(y) for y in x] if isinstance(x, (tuple, list)) else x


def _unpack(x):
    if isinstance(x, dict):
        return base64.b64decode(x["b"])
    return tuple(_unpack(y) for y in x) if isinstance(x, list) else x


REVISION_ = [package_version("langgraph-checkpoint"), package_version("deepagents")]   # with other packages the step starts anew


class Conversation(InMemorySaver):
    def __init__(self, file):
        super().__init__()
        self.file, self.lock, self.known = file, threading.RLock(), set()
        self._load()

    def _records(self):
        for t, ns in self.storage.items():
            for n, d in ns.items():
                for c, w in d.items():
                    yield ("storage", t, n, c), w
        for name in ("writes", "transcript_entries"):
            for k, d in getattr(self, name).items():
                for i, w in d.items():
                    yield (name, k, i), w
        for name in ("blobs", "transcripts"):
            for k, w in getattr(self, name).items():
                yield (name, k), w

    def _load(self):
        if not self.file.exists():
            return
        item_rows, usable = self.file.read_text(encoding="utf-8").splitlines(keepends=True), []
        for z in item_rows:
            try:
                if not z.endswith("\n"):
                    break
                usable.append(json.loads(z))
            except ValueError:
                break   # aborted while writing
        if not usable or usable[0] != REVISION_:
            self.file.unlink()
            return
        if len(usable) < len(item_rows):   # cut off the rest, otherwise the next entry would be attached to half a line
            self.file.write_text("".join(item_rows[:len(usable)]), encoding="utf-8")
        for key, value in map(_unpack, usable[1:]):
            kind, *travel = key
            if kind == "storage":
                self.storage[travel[0]][travel[1]][travel[2]] = value
            elif len(travel) == 2:
                getattr(self, kind).setdefault(travel[0], {})[travel[1]] = value
            else:
                getattr(self, kind)[travel[0]] = value
            self.known.add(key)

    def _write(self):
        new = [(k, w) for k, w in self._records() if k not in self.known]
        if not new:
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file, "a", encoding="utf-8") as f:
            if not self.known:
                f.write(json.dumps(REVISION_) + "\n")
            f.writelines(json.dumps(_pack(x)) + "\n" for x in new)
        self.known |= {k for k, _ in new}

    def put(self, *a, **kw):
        with self.lock:
            res = super().put(*a, **kw)
            self._write()
            return res

    def put_writes(self, *a, **kw):
        with self.lock:
            res = super().put_writes(*a, **kw)
            self._write()
            return res


def folder(version):
    return version.folder.with_name(version.folder.name + "_conversations")


def file(version, name):
    return folder(version) / f"{name}.jsonl"


def open_items(version) -> set[str]:
    """Names of the steps with a saved conversation."""
    return {d.stem for d in folder(version).glob("*.jsonl")}


def forget(version, name=None):
    """A finished step no longer needs its conversation. Without a name, all of them."""
    if name:
        file(version, name).unlink(missing_ok=True)
    else:
        shutil.rmtree(folder(version), ignore_errors=True)


def state(agent, worker_thread) -> tuple[str, str]:
    """("new" | "pending" | "done", last text of the agent). pending means that something is still pending in the middle of the conversation."""
    s = agent.get_state({"configurable": {"thread_id": worker_thread}})
    texts = [n.text for n in s.values.get("messages") or [] if n.type == "ai"]
    return ("pending" if s.next else "done" if texts else "new"), str(texts[-1]) if texts else ""
