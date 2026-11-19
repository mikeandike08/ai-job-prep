"""File storage: local folder or an S3-compatible bucket (vault: ADR-012)."""

import io
import zipfile

import boto3
import pytest
from moto import mock_aws
from sqlalchemy import select

from jobprep.config import Settings
from jobprep.db.models import Resume
from jobprep.main import create_app
from jobprep.storage import LocalStorage, S3Storage, is_legacy_path, read_file
from tests.conftest import LocalTestClient, fake_validator
from tests.test_m1_flow import PROFILE, upload


@pytest.fixture
def s3():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="jobprep-test")
        yield client


def test_s3_storage(s3):
    st = S3Storage("jobprep-test", "prod/", client=s3)
    st.put("resumes/a.pdf", b"%PDF", "application/pdf")
    assert st.get("resumes/a.pdf") == b"%PDF"
    obj = s3.head_object(Bucket="jobprep-test", Key="prod/resumes/a.pdf")
    assert obj["ContentType"] == "application/pdf"
    assert st.get("resumes/missing.pdf") is None
    st.delete("resumes/a.pdf")
    st.delete("resumes/a.pdf")  # deleting twice is fine
    assert st.get("resumes/a.pdf") is None
    for bad in ("../x", "/abs", "a/../../b", "a//b", ""):
        with pytest.raises(ValueError):
            st.put(bad, b"x")


def test_local_storage(tmp_path):
    st = LocalStorage(tmp_path)
    st.put("resumes/a.txt", b"hi")
    assert (tmp_path / "resumes" / "a.txt").read_bytes() == b"hi"
    assert st.get("resumes/a.txt") == b"hi" and st.get("resumes/b.txt") is None
    st.delete("resumes/a.txt")
    assert st.get("resumes/a.txt") is None
    with pytest.raises(ValueError):
        st.get("../outside.txt")


def test_legacy_rows_still_work(tmp_path):
    settings = Settings(data_dir=tmp_path)
    settings.ensure_dirs()
    old = settings.resumes_dir / "old.pdf"
    old.write_bytes(b"old resume")
    assert is_legacy_path(str(old)) and not is_legacy_path("resumes/x.pdf")
    assert is_legacy_path("C:\\Users\\me\\AppData\\x.pdf")
    st = LocalStorage(tmp_path)
    assert read_file(st, settings, str(old)) == b"old resume"
    outside = tmp_path / "secret.txt"
    outside.write_bytes(b"nope")
    assert read_file(st, settings, str(outside)) is None  # only inside the resumes folder


def test_app_keeps_resumes_in_the_bucket(s3, tmp_path, secrets):
    settings = Settings(data_dir=tmp_path / "data", storage_backend="s3", s3_bucket="jobprep-test",
                        s3_region="us-east-1")  # fmt: skip
    app = create_app(settings, secrets=secrets, key_validator=fake_validator)
    from jobprep.llm.fake_provider import FakeProvider
    from jobprep.llm.types import Capabilities

    fake = FakeProvider(capabilities=Capabilities(structured_output=True))
    app.state.providers.register("anthropic", fake)
    with LocalTestClient(app, base_url="http://localhost") as client:
        fake.json_replies = [PROFILE]
        assert upload(client).status_code == 201
        with app.state.db.session_factory() as db:
            key = db.scalars(select(Resume)).one().file_path
        assert key.startswith("resumes/") and key.endswith(".txt")
        assert s3.get_object(Bucket="jobprep-test", Key=key)["Body"].read()
        assert not any((settings.resumes_dir).glob("*"))  # nothing on the server's disk

        export = client.get("/api/data/export")
        names = zipfile.ZipFile(io.BytesIO(export.content)).namelist()
        assert f"resumes/{key.split('/')[1]}" in names

        assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204
        assert s3.list_objects_v2(Bucket="jobprep-test").get("KeyCount", 0) == 0


def test_s3_needs_a_bucket(tmp_path):
    with pytest.raises(RuntimeError, match="S3_BUCKET"):
        create_app(Settings(data_dir=tmp_path, storage_backend="s3"))
