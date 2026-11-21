from sqlalchemy import inspect, select

from jobprep.db.base import Database
from jobprep.db.migrate import upgrade_to_head
from jobprep.db.models import Interview, Job, User, UserSettings
from jobprep.deps import ensure_default_user

EXPECTED = {
    "users", "resumes", "jobs", "personas", "interviews", "interview_turns",
    "reports", "llm_usage", "settings",
}  # fmt: skip


def test_migrations_create_schema(settings):
    settings.ensure_dirs()
    upgrade_to_head(settings.database_url)
    upgrade_to_head(settings.database_url)  # idempotent
    db = Database(settings.database_url)
    tables = set(inspect(db.engine).get_table_names())
    assert tables >= EXPECTED
    assert "alembic_version" in tables
    db.dispose()


def test_default_user_and_json_roundtrip(settings):
    settings.ensure_dirs()
    upgrade_to_head(settings.database_url)
    db = Database(settings.database_url)
    ensure_default_user(db)
    ensure_default_user(db)  # idempotent
    with db.session_factory() as s:
        users = s.scalars(select(User)).all()
        assert len(users) == 1
        assert s.get(UserSettings, users[0].id) is not None

        job = Job(user_id=users[0].id, company="Acme", description="Build things")
        s.add(job)
        s.flush()
        iv = Interview(
            user_id=users[0].id,
            job_id=job.id,
            type="both",
            difficulty="medium",
            planned_minutes=30,
            plan={"sections": [{"name": "intro", "minutes": 3}]},
        )
        s.add(iv)
        s.commit()
        loaded = s.get(Interview, iv.id)
        assert loaded.plan["sections"][0]["minutes"] == 3
        assert len(loaded.id) == 36
    db.dispose()


def test_foreign_keys_enforced(settings):
    import pytest
    from sqlalchemy.exc import IntegrityError

    settings.ensure_dirs()
    upgrade_to_head(settings.database_url)
    db = Database(settings.database_url)
    with db.session_factory() as s:
        s.add(Job(user_id="does-not-exist", company="X"))
        with pytest.raises(IntegrityError):
            s.commit()
    db.dispose()


def test_refuses_database_from_a_newer_version(settings, capfd):
    """A dev build or newer app migrated this database: say so, don't crash cryptically."""
    import pytest
    from sqlalchemy import create_engine, text

    from jobprep.db.migrate import DatabaseTooNewError
    from jobprep.main import create_app
    from tests.conftest import LocalTestClient

    settings.ensure_dirs()
    upgrade_to_head(settings.database_url)
    engine = create_engine(settings.database_url)
    with engine.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num = 'ffffffffffff'"))
    engine.dispose()
    with pytest.raises(DatabaseTooNewError, match="newer version"):
        upgrade_to_head(settings.database_url)
    with pytest.raises(DatabaseTooNewError), LocalTestClient(create_app(settings)):
        pass
    assert "JOBPREP_FATAL: Your data was saved by a newer version" in capfd.readouterr().err
