from datetime import UTC, datetime, timedelta

from jobprep.db.models import Interview, InterviewTurn, LLMUsage
from jobprep.llm import Capabilities
from tests.fixtures import PERSONA_MD, PLAN, PROFILE

RESUME_TXT = b"Ada Lovelace\nSoftware Engineer at Analytical Engines\nPython, Kafka"


def upload(client, name="resume.txt", data=RESUME_TXT):
    return client.post("/api/resumes", files={"file": (name, data, "text/plain")})


# ---- resumes ---------------------------------------------------------------------


def test_resume_upload_parses_and_activates(client, fake, settings):
    fake.json_replies = [PROFILE, PROFILE]
    assert client.get("/api/resumes/active").json() is None

    r = upload(client)
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["parsed_profile"]["name"] == "Ada Lovelace"
    assert "<resume>" in fake.requests[0].messages[0].content
    assert list(settings.resumes_dir.iterdir())  # original file kept

    second = upload(client, "cv.md").json()
    assert client.get("/api/resumes/active").json()["id"] == second["id"] != first["id"]


def test_resume_rejects_bad_files(client, fake):
    assert upload(client, "resume.exe").status_code == 400
    assert upload(client, "resume.txt", b"   ").status_code == 400
    assert not fake.requests  # never reached the LLM


def test_resume_without_api_key_gives_clear_error(client):
    r = upload(client)
    assert r.status_code == 502
    assert "API key" in r.json()["detail"]


# ---- jobs & personas ---------------------------------------------------------------


def make_job(client, **body):
    body = body or {"company": "Acme", "role_title": "Backend Engineer", "description": "APIs"}
    return client.post("/api/jobs", json=body)


def test_job_validation_and_dedupe(client):
    assert make_job(client, role_title="Only a title").status_code == 422
    a = make_job(client).json()
    b = make_job(client).json()
    assert a["id"] == b["id"]
    assert len(client.get("/api/jobs").json()) == 1


def test_persona_build_with_research_then_cached(client, fake, settings):
    fake.replies = [PERSONA_MD]
    job = make_job(client).json()
    assert client.get(f"/api/jobs/{job['id']}/persona").json() is None

    p = client.post(f"/api/jobs/{job['id']}/persona").json()
    assert p["content_md"].startswith("---")  # chatter before frontmatter dropped
    assert p["research_sources"] == [
        "https://acme.example/engineering",
        "https://acme.example/values",
    ]
    req = fake.requests[0]
    assert req.web_search_max_uses == 2
    assert "<interviewer>" in req.system[0].text and "450 words" in req.system[0].text
    assert list(settings.personas_dir.glob("acme-backend-engineer-*.md"))

    again = client.post(f"/api/jobs/{job['id']}/persona").json()
    assert again["id"] == p["id"] and len(fake.requests) == 1  # cached, no new LLM call


def test_persona_without_web_search_or_company(client, fake):
    fake.capabilities = Capabilities(structured_output=True)
    fake.replies = [PERSONA_MD]
    job = make_job(client, description="Build APIs in Go").json()
    client.post(f"/api/jobs/{job['id']}/persona")
    assert fake.requests[0].web_search_max_uses is None
    assert "no web access" in fake.requests[0].system[0].text


def test_persona_edit(client, fake):
    fake.replies = [PERSONA_MD]
    job = make_job(client).json()
    assert (
        client.put(f"/api/jobs/{job['id']}/persona", json={"content_md": "x" * 30}).status_code
        == 404
    )
    client.post(f"/api/jobs/{job['id']}/persona")
    edited = client.put(
        f"/api/jobs/{job['id']}/persona",
        json={"content_md": PERSONA_MD + "\n## Extra\nFocus on Go."},
    ).json()
    assert edited["user_edited"] is True
    assert "Focus on Go" in client.get(f"/api/jobs/{job['id']}/persona").json()["content_md"]


# ---- interviews ------------------------------------------------------------------


def setup_interview(client, fake, minutes=30):
    fake.json_replies = [PROFILE]
    upload(client)
    fake.replies = [PERSONA_MD]
    job = make_job(client).json()
    r = client.post(
        "/api/interviews",
        json={"job_id": job["id"], "type": "both", "difficulty": "medium",
              "planned_minutes": minutes},
    )  # fmt: skip
    assert r.status_code == 201, r.text
    return r.json()


def drain_turn(ws):
    """Collect messages until the interviewer's turn is saved."""
    msgs = []
    while True:
        m = ws.receive_json()
        msgs.append(m)
        if m["type"] in ("turn", "error"):
            return msgs


def test_interview_create_validates(client, fake):
    iv = setup_interview(client, fake)
    assert iv["status"] == "setup" and iv["company"] == "Acme"
    bad = client.post(
        "/api/interviews",
        json={"job_id": iv["job_id"], "type": "both", "difficulty": "medium",
              "planned_minutes": 20},
    )  # fmt: skip
    assert bad.status_code == 422


def test_live_interview_flow(app, client, fake):
    iv = setup_interview(client, fake)
    fake.json_replies = [PLAN]
    fake.replies = [
        "Hi, I'm Sam. Thanks for joining. Tell me about yourself.",
        "Great. Why Kafka over a simple queue?",
    ]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "history" and hello["turns"] == []

        ws.send_json({"type": "start"})
        msgs = drain_turn(ws)
        kinds = [m["type"] for m in msgs]
        assert kinds[0] == "status"
        assert "delta" in kinds and "sentence" in kinds
        assert msgs[-1]["turn"]["speaker"] == "interviewer"
        assert msgs[-1]["clock"]["planned_min"] == 30
        sentences = [m["text"] for m in msgs if m["type"] == "sentence"]
        assert sentences == ["Hi, I'm Sam.", "Thanks for joining.", "Tell me about yourself."]

        ws.send_json({"type": "answer", "text": "I build data pipelines."})
        msgs = drain_turn(ws)
        assert msgs[-1]["turn"]["text"] == "Great. Why Kafka over a simple queue?"

        ws.send_json({"type": "end"})
        assert ws.receive_json() == {"type": "ended", "reason": "user"}

    # Prompt structure: stable system, one cache breakpoint at the end, replayable history.
    turn_req = fake.requests[-1]
    assert [p.cache for p in turn_req.system] == [False, False, False, True]
    assert "Ada Lovelace" in turn_req.system[2].text
    assert "Private interview plan" in turn_req.system[3].text
    assert turn_req.messages[0].content.startswith("[App: The candidate has joined")
    assert turn_req.messages[-1].content.startswith("[App: 0 of 30 minutes used.]")
    assert turn_req.messages[-1].content.endswith("I build data pipelines.")
    assert turn_req.effort == "low"

    detail = client.get(f"/api/interviews/{iv['id']}").json()
    assert detail["status"] == "completed"
    assert [t["speaker"] for t in detail["turns"]] == ["interviewer", "candidate", "interviewer"]
    assert "[App" not in detail["turns"][1]["text"]  # app notes never shown to the user

    with app.state.db.session_factory() as db:
        tasks = sorted(u.task for u in db.query(LLMUsage).all())
    assert tasks.count("interviewer_turn") == 2 and "interview_plan" in tasks


def test_time_up_closes_interview(app, client, fake):
    iv = setup_interview(client, fake, minutes=15)
    fake.json_replies = [PLAN]
    fake.replies = ["Hello, tell me about yourself.", "Thanks so much, that's our time."]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)
        with app.state.db.session_factory() as db:
            row = db.get(Interview, iv["id"])
            row.started_at = datetime.now(UTC) - timedelta(minutes=16)
            db.commit()
        ws.send_json({"type": "answer", "text": "Sure."})
        drain_turn(ws)
        assert ws.receive_json() == {"type": "ended", "reason": "time"}
    assert "Time is up" in fake.requests[-1].messages[-1].content


def test_reconnect_gets_history_and_llm_error_is_reported(app, client, fake):
    iv = setup_interview(client, fake)
    fake.json_replies = [PLAN]
    fake.replies = ["Hello there, tell me about yourself."]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        hello = ws.receive_json()
        assert len(hello["turns"]) == 1 and hello["clock"]["phase"] == "normal"
        ws.send_json({"type": "answer", "text": "Hi"})  # fake has no replies left
        err = drain_turn(ws)[-1]
        assert err["type"] == "error"
    with app.state.db.session_factory() as db:
        n = db.query(InterviewTurn).filter_by(interview_id=iv["id"]).count()
    assert n == 2  # candidate turn kept; can retry
