# ADR-005: Database — SQLite now, Postgres-ready

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-17)

## Context
The owner originally asked for Postgres. For a **single-user local app on macOS and Windows**, a database server is extra setup with no benefit. The owner agreed to move to SQLite. Accounts may come later. → [[Requirements]]

## Decision
- **SQLite**, one file in the OS app-data folder (`~/Library/Application Support/AIJobPrep/` on macOS, `%APPDATA%\AIJobPrep\` on Windows).
- Access goes through **SQLAlchemy 2.x** with **Alembic** migrations, so a later switch to Postgres (for hosted multi-user) is a config change plus a data migration, not a rewrite.
- Postgres-friendly from day one:
  - Use only types both databases support (JSON columns through SQLAlchemy's `JSON`, which maps to JSONB on Postgres; UUID primary keys stored as text).
  - Every row that belongs to a user gets a `user_id`, even though there is only one user today.
  - No SQLite-only SQL.
- Turn on WAL mode and foreign keys at connect time.
- Backups: SQLite is a single file, so "Export my data" can simply copy it.

## Trade-offs
- SQLite allows one writer at a time. That's fine for one user.
- Moving to accounts later means hosting the backend, which is a bigger change than the database anyway.

Schema: [[Data Model]]
