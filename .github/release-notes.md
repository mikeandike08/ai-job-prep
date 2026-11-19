## What's new in v0.3.0
- **System design interviews.** A new interview type with a shared whiteboard. Draw boxes and arrows while the interviewer probes your design. Prompts are classics or tailored to the company, and reports have a System design score group and show your final board.
- **New home page.** A step-by-step start (connect AI → resume → start), clearer buttons, and a guide to getting a Claude API key and pay-as-you-go credits.
- **Review spoken answers.** Optionally edit what you said before it's sent (Settings → Voice).
- **Automatic updates.** From this version on, the desktop app offers to update itself. Updates are signed.
- **Hosted mode.** The app can run as a website with accounts: each user brings their own Claude key, and voice runs in the browser. It supports Postgres and S3-compatible storage. See `fly.toml`.
- **Security.** The local app is protected against malicious websites (DNS rebinding, cross-site requests, a strict Content Security Policy).
- **Fixes.**
  - Reports now show coding scores.
  - The Progress page can filter by Coding and System design.
  - The app's engine shuts down if the app is force-quit.

## Downloads
- **macOS (Apple Silicon)**: `*_aarch64.dmg` · **macOS (Intel)**: `*_x64.dmg`
- **Windows**: `*_x64-setup.exe` (or the `.msi`)

These builds are unsigned. On macOS, right-click the app and choose **Open** the first time. On Windows, choose **More info → Run anyway**. The first launch downloads the app engine (about 300 MB).

Docker: `docker compose up -d` (see README). Image: `ghcr.io/mikeandike08/ai-job-prep`.
