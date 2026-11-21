"""Repeat practice for the same job/company varies the questions (vault: Next Round Plan § B)."""

from jobprep.services.interviews import asked_questions
from tests.fixtures import PERSONA_MD, PLAN, grade_reply
from tests.test_m1_flow import PROFILE, drain_turn, upload


def make_interview(client, fake, company="Acme", role="Backend Engineer"):
    fake.replies = [PERSONA_MD]
    job = client.post(
        "/api/jobs", json={"company": company, "role_title": role, "description": "APIs"}
    ).json()
    body = {"job_id": job["id"], "type": "behavioral", "difficulty": "medium",
            "planned_minutes": 30}  # fmt: skip
    r = client.post("/api/interviews", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def run(client, fake, iv, lines, report=True):
    """Start (plans), answer once, end; optionally grade."""
    fake.json_replies = [PLAN]
    fake.replies = list(lines)
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)
        for answer in ("We used Kafka.", "Throughput mattered most."):
            ws.send_json({"type": "answer", "text": answer})
            drain_turn(ws)
        ws.send_json({"type": "end"})
        ws.receive_json()
    if report:
        fake.json_replies = [grade_reply()]
        assert client.post(f"/api/interviews/{iv['id']}/report").status_code in (200, 201)


def plan_request(fake):
    return next(r for r in reversed(fake.requests) if "Produce a private plan" in r.system[0].text)


def test_repeat_interview_gets_earlier_questions(client, fake):
    fake.json_replies = [PROFILE]
    upload(client)
    first = make_interview(client, fake)
    run(client, fake, first, ["Hi, I'm Sam. Tell me about a project you led?",
                              "Why did you pick Kafka over a database queue?",
                              "How did you measure throughput?"])  # fmt: skip
    assert "<previous_interviews>" not in plan_request(fake).messages[0].content

    second = make_interview(client, fake)  # same job (deduplicated by description)
    run(client, fake, second, ["Hello again.", "Thanks.", "Ok."], report=False)
    note = plan_request(fake).messages[0].content
    assert "<previous_interviews>" in note and "same job" in note
    assert "Why did you pick Kafka over a database queue?" in note
    assert "weak areas in its report: Ownership" in note
    assert "At most about one in four" in note

    # Same company, different role: still counted; another company isn't.
    third = make_interview(client, fake, role="Platform Engineer")
    run(client, fake, third, ["Hi.", "Ok.", "Ok."], report=False)
    assert "same company" in plan_request(fake).messages[0].content
    other = make_interview(client, fake, company="Globex")
    run(client, fake, other, ["Hi.", "Ok.", "Ok."], report=False)
    assert "<previous_interviews>" not in plan_request(fake).messages[0].content


def test_asked_questions_extracts_question_sentences():
    class T:
        def __init__(self, speaker, text):
            self.speaker, self.text = speaker, text

    turns = [T("interviewer", "Nice. That makes sense.  How did you measure   the impact? Ok."),
             T("candidate", "What do you mean by impact?"),
             T("interviewer", "Why?")]  # fmt: skip
    assert asked_questions(turns) == ["How did you measure the impact?"]  # too-short "Why?" skipped


def test_plan_asks_for_probe_points():
    from jobprep.services.interviews import PLAN_SYSTEM, InterviewPlan

    assert "probe points" in PLAN_SYSTEM
    fields = InterviewPlan.model_json_schema()["$defs"]["PlanSection"]["properties"]
    assert "probe_points" in fields


def test_interviewer_name_is_exposed_for_the_call_tile(client, fake):
    fake.json_replies = [PROFILE]
    upload(client)
    iv = make_interview(client, fake)
    assert client.get(f"/api/interviews/{iv['id']}").json()["interviewer_name"] is None
    run(client, fake, iv, ["Hi, I'm Sam.", "Ok.", "Ok."], report=False)
    detail = client.get(f"/api/interviews/{iv['id']}").json()
    assert detail["interviewer_name"] == "Sam"
    # ...and the live room is told as soon as the plan exists.
    other = make_interview(client, fake, company="Globex")
    fake.json_replies = [PLAN]
    fake.replies = ["Hi."]
    with client.websocket_connect(f"/api/interviews/{other['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        msgs = drain_turn(ws)
    assert {"type": "interviewer", "name": "Sam"} in msgs  # PLAN's interviewer_first_name
    assert "focus_competencies" not in detail and "plan" not in detail  # plan stays private
