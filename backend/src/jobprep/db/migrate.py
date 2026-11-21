"""Run Alembic migrations programmatically at app startup."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


class DatabaseTooNewError(RuntimeError):
    """The data was saved by a newer version of the app than the one running."""


def _config(database_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", database_url)
    cfg.attributes["configure_logger"] = False
    return cfg


def check_not_newer(database_url: str) -> None:
    """Refuse to start on a database migrated by newer code, with a message people can act
    on (instead of Alembic's "Can't locate revision")."""
    known = {
        rev.revision for rev in ScriptDirectory.from_config(_config(database_url)).walk_revisions()
    }
    engine = create_engine(database_url)
    try:
        with engine.connect() as conn:
            current = MigrationContext.configure(conn).get_current_heads()
    finally:
        engine.dispose()
    unknown = [rev for rev in current if rev not in known]
    if unknown:
        raise DatabaseTooNewError(
            "Your data was saved by a newer version of AI Job Prep. "
            "Install the latest version of the app to open it."
        )


def upgrade_to_head(database_url: str) -> None:
    check_not_newer(database_url)
    command.upgrade(_config(database_url), "head")
