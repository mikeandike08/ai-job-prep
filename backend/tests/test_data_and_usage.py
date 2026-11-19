import io
import zipfile
from datetime import UTC, datetime, timedelta

from jobprep.db.models import Interview, InterviewTurn, LLMUsage, Report
from tests.fixtures import grade_reply
from tests.test_reports import run_interview


def test_export_zip(app, client, fake, settings):
    iv = run_interview(app, client, fake)
    (settings.recordings_dir / iv["id"]).mkdir(parents=True, exist_ok=True)
    (settings.recordings_dir / iv["id"] / "a.webm").write_bytes(b"audio")
    r = client.get("/api/data/export")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    assert "attachment" in r.headers["content-disposition"]
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    # A SQLite snapshot locally; on Postgres the per-user JSON export.
    assert ("jobprep.db" if settings.uses_sqlite else "data.json") in names
    assert "README.txt" in names
    assert f"recordings/{iv['id']}/a.webm" in names
    assert any(n.startswith("personas/") for n in names)
    assert any(n.startswith("resumes/") for n in names)


def test_delete_one_interview(app, client, fake, settings):
    iv = run_interview(app, client, fake)
    fake.json_replies = [grade_reply()]
    client.post(f"/api/interviews/{iv['id']}/report")
    rec = settings.recordings_dir / iv["id"]
    rec.mkdir(parents=True, exist_ok=True)
    (rec / "a.webm").write_bytes(b"x")

    assert client.delete(f"/api/interviews/{iv['id']}").status_code == 204
    assert client.get(f"/api/interviews/{iv['id']}").status_code == 404
    assert not rec.exists()
    with app.state.db.session_factory() as db:
        assert db.query(InterviewTurn).filter_by(interview_id=iv["id"]).count() == 0
        assert db.query(Report).filter_by(interview_id=iv["id"]).count() == 0
        assert db.query(LLMUsage).count() > 0  # spend history kept
    assert client.get("/api/progress").json() == []


def test_delete_all(app, client, fake, settings, secrets):
    secrets.set("anthropic_api_key", "sk-ant-keep")
    run_interview(app, client, fake)
    assert client.request("DELETE", "/api/data", json={"confirm": "yes"}).status_code == 400
    assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204
    assert client.get("/api/interviews").json() == []
    assert client.get("/api/jobs").json() == []
    assert client.get("/api/resumes/active").json() is None
    assert list(settings.resumes_dir.iterdir()) == []
    assert secrets.get("anthropic_api_key") == "sk-ant-keep"
    assert client.get("/api/settings/voice").status_code == 200


def test_usage_summary_and_budget(app, client, fake):
    s = client.get("/api/usage/summary").json()
    assert s["all_time_usd"] == 0 and s["budget_state"] == "none" and s["months"] == []

    iv = run_interview(app, client, fake)
    with app.state.db.session_factory() as db:
        uid = db.get(Interview, iv["id"]).user_id
        db.add_all([
            LLMUsage(user_id=uid, task="interviewer_turn", provider="anthropic", model="m",
                     cost_usd=0.30, interview_id=iv["id"]),
            LLMUsage(user_id=uid, task="grade_report", provider="anthropic", model="m",
                     cost_usd=0.20, interview_id=iv["id"]),
            LLMUsage(user_id=uid, task="interviewer_turn", provider="ollama", model="q",
                     cost_usd=0.0, created_at=datetime.now(UTC) - timedelta(days=40)),
        ])  # fmt: skip
        db.get(Interview, iv["id"]).cost_usd = 0.5
        db.commit()

    s = client.get("/api/usage/summary").json()
    assert s["this_month_usd"] == 0.5 and s["all_time_usd"] == 0.5
    assert len(s["months"]) == 2 and s["local_calls"] == 1
    assert s["tasks"][0]["task"] == "interviewer_turn"
    assert s["interviews"][0]["cost_usd"] == 0.5 and s["avg_per_interview_usd"] == 0.5

    assert client.put("/api/usage/budget", json={"monthly_budget_usd": 0.6}).status_code == 200
    assert client.get("/api/usage/summary").json()["budget_state"] == "near"
    client.put("/api/usage/budget", json={"monthly_budget_usd": 0.4})
    assert client.get("/api/usage/summary").json()["budget_state"] == "over"
    client.put("/api/usage/budget", json={"monthly_budget_usd": None})
    assert client.get("/api/usage/summary").json()["budget_state"] == "none"
    assert client.put("/api/usage/budget", json={"monthly_budget_usd": -1}).status_code == 422
