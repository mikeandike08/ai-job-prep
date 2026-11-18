from jobprep.config import Settings


def test_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("JOBPREP_DATA_DIR", str(tmp_path / "x"))
    s = Settings()
    assert s.data_dir == tmp_path / "x"
    assert s.database_url.startswith("sqlite:///")
    s.ensure_dirs()
    for d in (s.personas_dir, s.recordings_dir, s.resumes_dir):
        assert d.is_dir()


def test_default_dir_is_per_os():
    s = Settings()
    assert "AIJobPrep" in str(s.data_dir)
