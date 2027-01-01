"""Large files of finished versions in a store instead of the folder."""
import io
import json
import zipfile
from unittest import mock

from django.test import override_settings

from . import storage
from .design import memos, versions
from .models import Design, Version
from .pipeline import workflow
from .storage import backends
from .tests import Basis

BIG = b"%PDF-" + b"x" * storage.LARGE


class Parts:
    """The part of the boto3 client that Bucket uses, kept in a dictionary."""
    def __init__(self):
        self.all = {}

    def upload_file(self, path, bucket, key):
        with open(path, "rb") as f:
            self.all[key] = f.read()

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.all[Key])}

    def download_file(self, bucket, key, path):
        with open(path, "wb") as f:
            f.write(self.all[key])

    def get_paginator(self, _):
        return mock.Mock(paginate=lambda Bucket, Prefix: [{"Contents": [{"Key": k} for k in list(self.all) if k.startswith(Prefix)]}])

    def delete_object(self, Bucket, Key):
        del self.all[Key]


class Storage(Basis):
    def setUp(self):
        super().setUp()
        self.parts = Parts()
        for c in (override_settings(SPECPRODUCE_STORAGE="studio.storage.backends.Bucket"), mock.patch.object(backends, "_client", lambda **_: self.parts)):
            c.__enter__()
            self.addCleanup(c.__exit__, None, None, None)

    def built(self):
        """A real build of the mounting bracket, its mesh and STEP file made large enough."""
        v = self.filled()
        with mock.patch.object(storage, "LARGE", 5_000):
            workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        return v

    def test_a_finished_version_is_complete_without_its_folder_holding_everything(self):
        v = self.built()
        self.assertFalse((v.folder / "model.step").exists())
        self.assertTrue((v.folder / "spec.json").exists() and (v.folder / "measurement.json").exists())   # the small files stay
        self.assertIn(f"projects/test-bench/designs/{v.design_id}/v1/model.step", self.parts.all)
        self.assertTrue(v.has("model.step"))
        r = self.client.get(f"/version/{v.pk}/file/model.step?download")
        content = b"".join(r.streaming_content)
        self.assertEqual((content[:12], int(r["Content-Length"])), (b"ISO-10303-21", len(content)))
        self.assertEqual(self.client.get(f"/design/{v.design_id}/?v=1").status_code, 200)
        package = zipfile.ZipFile(io.BytesIO(b"".join(self.client.get(f"/version/{v.pk}/package").streaming_content)))
        self.assertEqual(package.read("model.step"), content)
        backup = zipfile.ZipFile(io.BytesIO(b"".join(self.client.get(f"/project/{v.design.project_id}/backup").streaming_content)))
        self.assertEqual(backup.read(f"test-bench/designs/{v.design_id}/v1/model.step"), content)
        self.assertFalse([n for n in backup.namelist() if n.endswith(storage.LIST)])

        self.assertEqual(memos.compare(storage.fetch(v.folder, *memos.SCENE), v.folder)["changed"], [])   # the mesh comes back for whoever needs it

        pk, before = v.design_id, len(self.parts.all)
        other = self.version()
        (other.folder / "drawing.pdf").write_bytes(BIG)
        storage.archive(other.folder)
        versions.discard(Design.objects.get(pk=pk))
        self.assertEqual(list(self.parts.all), [storage.key(other.folder, "drawing.pdf")])
        self.assertGreater(before, 0)

    def test_a_newer_file_in_the_folder_counts(self):
        v = self.version()
        (v.folder / "drawing.pdf").write_bytes(BIG)
        self.assertEqual(storage.archive(v.folder), ["drawing.pdf"])
        self.assertEqual(storage.names(v.folder), ["drawing.pdf"] + [n for n in storage.names(v.folder) if n != "drawing.pdf"])
        (v.folder / "drawing.pdf").write_bytes(b"%PDF-new")
        self.assertEqual(storage.read(v.folder, "drawing.pdf"), b"%PDF-new")

    def test_an_unreachable_store_loses_nothing(self):
        v = self.version()
        (v.folder / "drawing.pdf").write_bytes(BIG)
        (v.folder / "drawing_K01.pdf").write_bytes(BIG)
        with mock.patch.object(self.parts, "upload_file", side_effect=[None, ConnectionError("away")]), self.assertLogs("studio.storage", "ERROR"):
            self.assertEqual(storage.archive(v.folder), [])
        self.assertTrue((v.folder / "drawing.pdf").exists() and not (v.folder / storage.LIST).exists())

    def test_without_a_store_everything_stays(self):
        with override_settings(SPECPRODUCE_STORAGE="studio.storage.backends.Disk"):
            v = self.version()
            (v.folder / "drawing.pdf").write_bytes(BIG)
            self.assertEqual(storage.archive(v.folder), [])
            storage.forget(v.folder)
            self.assertTrue((v.folder / "drawing.pdf").exists())

    def test_a_second_attempt_starts_without_old_results(self):
        v = self.built()
        Version.objects.filter(pk=v.pk).update(status="error")
        with mock.patch.object(workflow.execution, "build_version", return_value={"ok": False, "error": "no"}):
            workflow.run_pass(Version.objects.get(pk=v.pk), ab=3)
        self.assertFalse(v.has("model.step"))
        self.assertEqual(json.dumps(list(self.parts.all)), "[]")
