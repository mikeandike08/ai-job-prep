# ADR-010: Auto-updates (desktop app)

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-18)

## Decision
- **Tauri updater plugin** (`tauri-plugin-updater`), with `bundle.createUpdaterArtifacts: true`. Each release gets signed update bundles (`.app.tar.gz` on macOS, the NSIS/MSI installer on Windows) and a `latest.json` feed, uploaded by `tauri-action`.
- **Signed updates only.** The app ships the updater **public key** (`tauri.conf.json`) and refuses any bundle not signed with the matching private key. That key (minisign, password-protected) lives at `~/.tauri/ai-job-prep.key` on the owner's machine and in the GitHub secrets `TAURI_SIGNING_PRIVATE_KEY` / `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`. **Never commit it; if it's lost, installed apps can't be updated** (users would have to reinstall by hand).
- **Feed:** `https://github.com/mikeandike08/ai-job-prep/releases/latest/download/latest.json`. HTTPS only (the updater rejects http unless `dangerousInsecureTransportProtocol`, which is only used for local tests via `--config`).
- **Ask first.** On launch (after the UI loads), the app checks once. If there's a newer version it shows "Update and restart" / "Later" with the release notes. On accept it stops the backend (so its files aren't in use), installs, and restarts. Windows installs in `passive` mode (progress bar, no wizard).
- **Quiet failures.** Offline, no release, or a bad feed just logs to `<data>/AIJobPrep/logs/updater.log`.
- **The Python runtime updates itself:** the app re-runs `uv sync` against the new bundled lockfile on the next launch, so code and dependency changes arrive with the app update.

## Orphaned backend fix (found while testing)
If the app is killed (SIGKILL, crash, Task Manager), Tauri's exit hook never runs and the backend kept running. The launcher now passes `JOBPREP_PARENT_PID`, and the backend (`jobprep/lifecycle.py`) polls every 2 s and shuts down when the app is gone (works on macOS and Windows).

## Verified (2026-11-18, macOS arm64)
- Built 0.2.0 and a signed 0.2.1 bundle, served a local feed: 0.2.0 fetched `latest.json`, downloaded, verified, installed and **restarted as 0.2.1**, which then reported "up to date".
- `kill -9` on the app: the backend exited 2 s later, nothing left running.
- Testing knobs: `JOBPREP_UPDATE_URL` (feed override), `JOBPREP_UPDATE_AUTO_INSTALL=1` (no dialog; signature still checked).

## Open issue: private repo
The repo is **private**, so `releases/latest/download/latest.json` returns 404 to the app (no auth). Auto-update only works once one of these is true:
1. the repo (or just its releases) is public,
2. releases are mirrored to a **public releases-only repo**, or
3. the feed and bundles are hosted elsewhere (e.g. an S3/R2 bucket or the future web host; see accounts/hosting research).
Until then the check fails quietly. Owner decision pending.

## Not covered
- macOS builds aren't notarized/code-signed with an Apple ID, so Gatekeeper still warns on first install (the update itself is verified by our key).
- No channels (beta/stable) or forced/critical updates.
