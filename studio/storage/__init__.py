"""Large files: 3D models, meshes, drawings and pictures of finished versions.

While a version is being worked on, everything lies in its folder, because the locked CAD process only sees that folder. Once it is finished, archive() moves the large
results into a store and leaves the list stored.json behind. The small files, such as specification, code and measurements, always stay in the folder.
The other modules ask for a file by folder and name and need not know where it is:

    storage.exists(folder, "model.step")
    storage.open_file(folder, "model.step")        # (file, size)
    storage.fetch(folder, "scene.json", "scene.bin")  # for code that needs them on disk

The store is a setting: Disk leaves everything in the folder (the default on your own machine), Bucket uses any S3 compatible store. See backends.py for writing another one.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from django.conf import settings
from django.utils.module_loading import import_string

log = logging.getLogger(__name__)
LIST = "stored.json"
LARGE = 100_000   # bytes, smaller files are not worth a request of their own
RESULTS = {".step", ".stl", ".bin", ".dxf", ".pdf", ".png", ".zip"}


def backend():
    return import_string(settings.SPECPRODUCE_STORAGE)()


def key(folder: Path, name: str = "") -> str:
    """The same path as on disk, so that a bucket can be read without the app."""
    return folder.relative_to(settings.DATA_DIR).as_posix() + "/" + name


def stored(folder: Path) -> dict[str, int]:
    """{name: size} of the files that were moved into the store."""
    d = folder / LIST
    return json.loads(d.read_text(encoding="utf-8")) if d.exists() else {}


def names(folder: Path) -> list[str]:
    """All files directly in the folder, no matter where they are."""
    return sorted({d.name for d in folder.glob("*") if d.is_file() and d.name != LIST} | set(stored(folder)))


def exists(folder: Path, name: str) -> bool:
    return (folder / name).exists() or name in stored(folder)


def open_file(folder: Path, name: str):
    """(readable file, size in bytes). A file in the folder is newer than the one in the store."""
    d = folder / name
    if d.exists():
        return open(d, "rb"), d.stat().st_size
    size = stored(folder).get(name)
    if size is None:
        raise FileNotFoundError(d)
    return backend().open(key(folder, name)), size


def read(folder: Path, name: str) -> bytes:
    with open_file(folder, name)[0] as f:
        return f.read()


def fetch(folder: Path, *wanted: str) -> Path:
    """Puts files back into the folder if they are not there. Returns the folder."""
    kept = stored(folder)
    for name in wanted:
        if name in kept and not (folder / name).exists():
            tmp = folder / f"{name}.fetched"
            backend().fetch(key(folder, name), tmp)
            tmp.replace(folder / name)   # nobody ever sees half a file
    return folder


def archive(folder: Path) -> list[str]:
    """Moves the large results of a finished folder into the store. If the store cannot be reached, they stay where they are and nothing is lost."""
    store = backend()
    if store.in_folder:
        return []
    kept, moved = stored(folder), []
    try:
        for d in sorted(folder.glob("*")):
            if d.is_file() and d.suffix in RESULTS and d.stat().st_size >= LARGE:
                store.put(key(folder, d.name), d)
                kept[d.name] = d.stat().st_size
                moved.append(d)
    except Exception:
        log.exception("The store cannot be reached, %s keeps its files", folder)
        return []
    tmp = folder / f"{LIST}.new"
    tmp.write_text(json.dumps(kept, indent=1), encoding="utf-8")
    tmp.replace(folder / LIST)
    for d in moved:   # only now, the list knows where they are
        d.unlink()
    return [d.name for d in moved]


def forget(folder: Path):
    """Removes everything the store has of this folder and all folders in it."""
    store = backend()
    if store.in_folder:
        return
    try:
        store.delete(key(folder))
    except Exception:   # a deleted project must not come back because of that
        log.exception("Files of %s are left in the store", folder)
    (folder / LIST).unlink(missing_ok=True)
