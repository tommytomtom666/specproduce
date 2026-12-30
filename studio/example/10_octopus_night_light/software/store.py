"""Keeps a few values over a power cut. The switch cuts the power without warning, so a file is either old or new, never half."""
import json
import os
from pathlib import Path


class Store:
    def __init__(self, path):
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.data = data if isinstance(data, dict) else {}
        except (OSError, ValueError):   # missing or damaged: start without, never fail because of it
            self.data = {}

    def get(self, name, otherwise=None):
        return self.data.get(name, otherwise)

    def put(self, **values):
        """Returns False if it could not be written, for example on a read-only system. The device goes on anyway."""
        self.data |= values
        new = self.path.with_suffix(".new")
        try:
            with open(new, "w", encoding="utf-8") as f:
                json.dump(self.data, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(new, self.path)
            return True
        except OSError:
            return False
