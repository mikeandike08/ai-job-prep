"""Where uploaded files live (vault: Decisions/ADR-012 Postgres and Storage.md).

Keys look like "resumes/<id>.pdf". LocalStorage maps them under the data folder (the layout
the desktop app always had); S3Storage puts them in an S3-compatible bucket so several
servers can share them. Rows saved before this existed hold an absolute path instead of a
key; `is_legacy_path` tells them apart and they keep working from the local disk.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Protocol

from jobprep.config import Settings

_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)*$")


def check_key(key: str) -> str:
    if not _KEY.match(key) or ".." in key:
        raise ValueError(f"bad storage key: {key!r}")
    return key


def is_legacy_path(value: str) -> bool:
    """Old rows stored an absolute file path rather than a key."""
    return Path(value).is_absolute() or value.startswith(("/", "\\")) or ":" in value[:3]


class Storage(Protocol):
    name: str

    def put(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> None: ...
    def get(self, key: str) -> bytes | None: ...
    def delete(self, key: str) -> None: ...


class LocalStorage:
    name = "local"

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        path = (self.root / check_key(key)).resolve()
        if self.root.resolve() not in path.parents:
            raise ValueError(f"bad storage key: {key!r}")
        return path

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(path)

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path.is_file() else None

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class S3Storage:
    """Any S3-compatible bucket. Objects are private; the app reads them server-side."""

    name = "s3"

    def __init__(self, bucket: str, prefix: str = "", client: Any = None, **client_args) -> None:
        if client is None:
            try:
                import boto3
            except ImportError as e:  # the "hosted" extra isn't installed
                raise RuntimeError(
                    "S3 storage needs boto3: install the backend with the 'hosted' extra"
                ) from e

            client = boto3.client("s3", **{k: v for k, v in client_args.items() if v})
        self.client, self.bucket, self.prefix = client, bucket, prefix

    def _key(self, key: str) -> str:
        return self.prefix + check_key(key)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=self._key(key), Body=data, ContentType=content_type
        )

    def get(self, key: str) -> bytes | None:
        try:
            obj = self.client.get_object(Bucket=self.bucket, Key=self._key(key))
        except self.client.exceptions.NoSuchKey:
            return None
        return obj["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=self._key(key))  # no error if missing


def make_storage(settings: Settings) -> Storage:
    if settings.storage_backend == "s3":
        if not settings.s3_bucket:
            raise RuntimeError("JOBPREP_S3_BUCKET is required with JOBPREP_STORAGE_BACKEND=s3")
        return S3Storage(
            settings.s3_bucket,
            settings.s3_prefix,
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
        )
    return LocalStorage(settings.data_dir)


# ---- resume files (the only uploads stored this way) ------------------------------------


def resume_key(resume_id: str, suffix: str) -> str:
    return check_key(f"resumes/{resume_id}{suffix}")


def read_file(storage: Storage, settings: Settings, stored: str) -> bytes | None:
    if is_legacy_path(stored):
        path = Path(stored)
        inside = settings.resumes_dir.resolve() in path.resolve().parents
        return path.read_bytes() if inside and path.is_file() else None
    return storage.get(stored)


def delete_file(storage: Storage, settings: Settings, stored: str) -> None:
    if is_legacy_path(stored):
        path = Path(stored)
        if settings.resumes_dir.resolve() in path.resolve().parents:
            path.unlink(missing_ok=True)
        return
    storage.delete(stored)
