# ADR-012: Postgres and file storage (more than one server)

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-19) · Builds on [[ADR-011 Hosted Mode]], [[ADR-005 SQLite]]

## Decision
SQLite and the local data folder stay the default (desktop app, Docker, a single hosted machine). Setting these lets a hosted deployment run several servers:
- **`JOBPREP_DATABASE_URL`**: Postgres via psycopg 3. `postgres://` URLs from hosting providers are accepted as-is.
  - The same Alembic migrations run on both databases. A CI job runs the **whole backend suite against Postgres 16**, and autogenerate shows no drift on either database.
- **`JOBPREP_STORAGE_BACKEND=s3`** with `JOBPREP_S3_BUCKET` (and optionally `_ENDPOINT_URL`, `_REGION`, `_PREFIX`): uploaded resumes go to an S3-compatible bucket.
  - Works with AWS S3, Cloudflare R2, Fly Tigris or MinIO.
  - Credentials come from the standard `AWS_*` variables (boto3). Objects are private and read server-side.
- **Sign-in rate limits** are counted in the database (`auth_attempts`, migration 0010), so every server shares them. Keys (ip + email) are stored only as SHA-256 hashes, and rows are pruned after a day.

## Files
- Only **resumes** go through `jobprep.storage`. `Resume.file_path` now holds a key such as `resumes/<id>.pdf`. Rows from before hold an absolute path and keep working from the local disk (only inside the resumes folder).
- **Recordings** stay on the local disk: they only exist with the server voice engine, which the hosted app doesn't run (browser voice never uploads audio).
- **Interviewer notes** live in the database. `.md` copies are written only in local mode.
- **Exports:**
  - Local SQLite with local files: the database snapshot as before.
  - Anything else: per-user JSON plus files, now also with the interviewer notes as `.md`.

## Running several machines (Fly)
- **Postgres:** Fly Managed Postgres, Neon or Supabase.
- **Bucket:** `fly storage create` makes a Tigris bucket and sets the `AWS_*` secrets.
- Then set `JOBPREP_STORAGE_BACKEND=s3` and `JOBPREP_S3_BUCKET`, and scale. Instructions are at the top of `fly.toml`.
- **Interview state** is all in the database, so a reconnect to another machine resumes fine.
- **The volume** then only caches the browser-voice model files.

## Verified (2026-11-19)
- **Real Postgres 16** (embedded via `pgserver`, locally): all 170 backend tests pass on Postgres and on SQLite, and models match migrations on both.
- **S3:** 5 storage tests using `moto`:
  - put/get/delete with a prefix and content type, missing keys, path traversal refused;
  - local backend; legacy rows readable only inside the resumes folder;
  - full app with S3: upload goes to the bucket with nothing on the server's disk, export includes the file, "delete all" empties the bucket;
  - startup refuses `s3` without a bucket.
- **Not yet tried** against a hosted Postgres or a real bucket. That needs the owner's accounts.
