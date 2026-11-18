from datetime import UTC, datetime, timedelta

import pytest

from jobprep.db.models import Interview
from jobprep.grading.grader import GradeOut, normalise_scores, overall_from
from jobprep.grading.rubric import dimensions_for, overall_score
from tests.fixtures import PLAN, grade_reply
from tests.test_m1_flow import drain_turn, setup_interview


def test_dimensions_by_type():
    groups = lambda t: {d.group for d in dimensions_for(t)}  # noqa: E731
    assert groups("behavioral") == {"behavioral", "resume"}
    assert groups("technical") == {"technical", "resume"}
    assert groups("both") == {"behavioral", "technical", "resume"}


def test_overall_score_mapping_and_weights():
    assert overall_score({"communication": 1}, "both") == 0.0
    assert overall_score({"communication": 5}, "both") == 100.0
    assert overall_score({"communication": 3, "self_awareness": None}, "both") == 50.0
    # technical_depth weighs 1.5x
    assert overall_score({"technical_depth": 5, "communication": 1}, "both") == 60.0
    assert overall_score({}, "both") is None
    assert overall_score({"unknown": 5}, "both") is None


def test_normalise_clamps_and_fills():
    out = GradeOut.model_validate(grade_reply(score=9, extra_dims=("made_up",)))
    scores = normalise_scores(out, "behavioral")
    assert "made_up" not in scores and "technical_depth" not in scores
    assert all(v["score"] == 5 for v in scores.values())
    out.dimensions = out.dimensions[:1]
    scores = normalise_scores(out, "behavioral")
    assert scores["communication"]["score"] is None
    assert overall_from(scores, "behavioral") == 100.0


def run_interview(app, client, fake, answers=2, minutes=30, used=29):
    iv = setup_interview(client, fake, minutes=minutes)
    fake.json_replies = [PLAN]
    fake.replies = ["Q1. Tell me about yourself."] + [f"Q{i + 2}. Next?" for i in range(answers)]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)
        for i in range(answers):
            ws.send_json({"type": "answer", "text": f"Answer {i}: I cut latency 40%."})
            drain_turn(ws)
        ws.send_json({"type": "end"})
        ws.receive_json()
    with app.state.db.session_factory() as db:
        row = db.get(Interview, iv["id"])
        row.started_at = datetime.now(UTC) - timedelta(minutes=used)
        row.ended_at = datetime.now(UTC)
        db.commit()
    return iv


def test_report_generation_and_progress(app, client, fake):
    iv = run_interview(app, client, fake)
    assert client.get(f"/api/interviews/{iv['id']}/report").json() is None

    fake.json_replies = [grade_reply(score=4)]
    r = client.post(f"/api/interviews/{iv['id']}/report")
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["overall_score"] == 75.0
    assert rep["rubric_version"] == "v1" and rep["partial"] is False
    assert rep["scores"]["technical_depth"]["name"] == "Technical depth"
    assert rep["improvements"][0]["better_answer"]
    assert rep["next_focus"] == ["Trade-offs"]

    grader_req = fake.requests[-1]
    assert grader_req.effort == "high"
    assert "<transcript>" in grader_req.messages[0].content
    assert "Candidate: Answer 0" in grader_req.messages[0].content
    assert "[App" not in grader_req.messages[0].content  # notes stripped from transcript
    assert "`technical_depth`" in grader_req.system[0].text

    # idempotent unless regenerate
    again = client.post(f"/api/interviews/{iv['id']}/report").json()
    assert again["id"] == rep["id"]
    fake.json_replies = [grade_reply(score=3)]
    regen = client.post(f"/api/interviews/{iv['id']}/report?regenerate=true").json()
    assert regen["overall_score"] == 50.0

    listed = client.get("/api/interviews").json()[0]
    assert listed["report_score"] == 50.0

    prog = client.get("/api/progress").json()
    assert len(prog) == 1 and prog[0]["overall_score"] == 50.0
    assert prog[0]["grader"] == "fake:claude-opus-5-5"
    assert prog[0]["scores"]["communication"] == 3


def test_partial_and_too_short(app, client, fake):
    iv = run_interview(app, client, fake, used=5)
    fake.json_replies = [grade_reply()]
    assert client.post(f"/api/interviews/{iv['id']}/report").json()["partial"] is True

    short = run_interview(app, client, fake, answers=1)
    r = client.post(f"/api/interviews/{short['id']}/report")
    assert r.status_code == 400 and "too short" in r.json()["detail"]


def test_report_requires_finished_interview(client, fake):
    iv = setup_interview(client, fake)
    assert client.post(f"/api/interviews/{iv['id']}/report").status_code == 409


@pytest.mark.parametrize("score", [None])
def test_nothing_assessed_is_rejected(app, client, fake, score):
    iv = run_interview(app, client, fake)
    fake.json_replies = [grade_reply(score=score)]
    assert client.post(f"/api/interviews/{iv['id']}/report").status_code == 422
