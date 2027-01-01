"""Where large files go. A store has in_folder (true: archive() has nothing to do), put(key, path), open(key), fetch(key, path) and delete(prefix).
Choose one with SPECPRODUCE_STORAGE in config/settings.py."""
import shutil
from functools import cache

from django.conf import settings


class Disk:
    """Everything stays in the folder of its version."""
    in_folder = True


class Folder:
    """A second folder, for tests or a network drive."""
    in_folder = False

    def _path(self, key):
        return settings.DATA_DIR / "objects" / key

    def put(self, key, path):
        self._path(key).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, self._path(key))

    def open(self, key):
        return open(self._path(key), "rb")

    def fetch(self, key, path):
        shutil.copyfile(self._path(key), path)

    def delete(self, prefix):
        shutil.rmtree(self._path(prefix), ignore_errors=True)


@cache
def _client(url, key, secret, region, bucket):
    import boto3   # only needed with a bucket
    from botocore.config import Config
    from botocore.exceptions import ClientError
    c = boto3.client("s3", endpoint_url=url or None, aws_access_key_id=key or None, aws_secret_access_key=secret or None, region_name=region,
                     config=Config(s3={"addressing_style": "path"}, connect_timeout=5, retries={"max_attempts": 3},
                                   request_checksum_calculation="when_required", response_checksum_validation="when_required"))   # not every S3 compatible store knows the newer checksums
    try:
        c.head_bucket(Bucket=bucket)
    except ClientError as e:
        if e.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
            raise
        c.create_bucket(Bucket=bucket)
    return c


class Bucket:
    """Any store with the S3 interface: SeaweedFS as in compose.yaml, MinIO, Garage, Ceph or AWS."""
    in_folder = False

    def __init__(self):
        self.bucket = settings.SPECPRODUCE_S3["bucket"]
        self.client = _client(**{k: settings.SPECPRODUCE_S3[k] for k in ("url", "key", "secret", "region", "bucket")})

    def put(self, key, path):
        self.client.upload_file(str(path), self.bucket, key)

    def open(self, key):
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"]

    def fetch(self, key, path):
        self.client.download_file(self.bucket, key, str(path))

    def delete(self, prefix):
        for page in self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix):
            for o in page.get("Contents", []):   # one by one, the call for many at once needs a checksum that differs between stores
                self.client.delete_object(Bucket=self.bucket, Key=o["Key"])
