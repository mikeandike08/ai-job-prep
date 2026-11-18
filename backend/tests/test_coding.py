from jobprep.db.models import InterviewTurn
from jobprep.grading.rubric import dimensions_for, overall_score, rubric_version
from jobprep.services.interviews import code_block, public_problem
from tests.fixtures import CODING_PLAN, PLAN, PROBLEM, grade_reply
from tests.test_m1_flow import drain_turn, make_job, upload


def create(client, fake, **body):
    fake.json_replies = [{"name": "", "headline": "", "seniority": "mid", "skills": [],
                          "experience": [], "projects": [], "education": []}]  # fmt: skip
    upload(client)
    from tests.fixtures import PERSONA_MD

    fake.replies = [PERSONA_MD]
    job = make_job(client).json()
    payload = {"job_id": job["id"], "difficulty": "medium", "planned_minutes": 45, **body}
    return client.post("/api/interviews", json=payload)


def test_create_validation(client, fake):
    assert create(client, fake, type="behavioral", include_coding=True).status_code == 422
    r = create(client, fake, type="coding", planned_minutes=15)
    assert r.status_code == 422
    ok = create(client, fake, type="coding")
    assert ok.status_code == 201 and ok.json()["include_coding"] is True
    tech = create(client, fake, type="technical", include_coding=True).json()
    assert tech["include_coding"] is True and tech["problem"] is None


def test_public_problem_hides_private_fields():
    from jobprep.services.interviews import CodingProblem

    pub = public_problem(CodingProblem.model_validate(PROBLEM))
    assert set(pub) == {"title", "statement", "examples", "constraints"}


def test_code_block_numbers_lines():
    assert code_block("python", "a = 1\nb = 2") == (
        "[Editor (python), with line numbers]\n```python\n  1 | a = 1\n  2 | b = 2\n```"
    )


def test_coding_interview_flow(app, client, fake):
    iv = create(client, fake, type="coding").json()
    fake.json_replies = [CODING_PLAN]
    fake.replies = ["Let's do a problem.", "What's the complexity?", "Good.", "Thanks."]
    code1 = {"language": "python", "content": "def merge(xs):\n    xs.sort()\n"}
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        msgs = drain_turn(ws)
        problem_msg = next(m for m in msgs if m["type"] == "problem")
        assert problem_msg["problem"]["title"] == "Merge intervals"
        assert "hints" not in problem_msg["problem"]

        ws.send_json({"type": "answer", "text": "I'll sort first.", "code": code1})
        drain_turn(ws)
        # Same code again: not stored or resent.
        ws.send_json({"type": "answer", "text": "O(n log n).", "code": code1})
        drain_turn(ws)
        # Code-only update, with an invalid language ignored.
        ws.send_json({"type": "answer", "text": "", "code": {"language": "cobol", "content": "x"}})
        ws.send_json({"type": "answer", "text": "", "code": {**code1, "content": "pass"}})
        drain_turn(ws)

    prompt = fake.requests[-1].messages
    assert "[Editor (python), with line numbers]" in prompt[2].content
    assert "  2 |     xs.sort()" in prompt[2].content
    assert "[Editor" not in prompt[4].content  # unchanged code not repeated
    assert prompt[6].content.endswith("  1 | pass\n```")
    assert "Includes coding" in fake.requests[-1].system[3].text
    assert "## Coding" in fake.requests[-1].system[0].text  # base persona v2

    detail = client.get(f"/api/interviews/{iv['id']}").json()
    assert detail["problem"]["title"] == "Merge intervals"
    cands = [t for t in detail["turns"] if t["speaker"] == "candidate"]
    assert [t["code_snapshot"] is not None for t in cands] == [True, False, True]
    with app.state.db.session_factory() as db:
        assert db.query(InterviewTurn).filter_by(interview_id=iv["id"]).count() == 7


def test_code_ignored_without_coding(client, fake):
    from tests.test_m1_flow import setup_interview

    iv = setup_interview(client, fake)
    fake.json_replies = [PLAN]
    fake.replies = ["Hello.", "Ok."]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)
        ws.send_json({"type": "answer", "text": "Hi", "code": {"language": "python",
                                                             "content": "x = 1"}})  # fmt: skip
        drain_turn(ws)
    assert "[Editor" not in fake.requests[-1].messages[-1].content


def test_rubric_v2_and_report_with_code(app, client, fake):
    assert {d.group for d in dimensions_for("coding")} == {"coding"}
    assert "correctness" in {d.id for d in dimensions_for("technical", coding=True)}
    assert rubric_version("technical") == "v1" and rubric_version("both", True) == "v2"
    assert overall_score({"correctness": 5, "complexity": 1}, "coding") == 60.0

    iv = create(client, fake, type="coding").json()
    fake.json_replies = [CODING_PLAN]
    fake.replies = ["Problem.", "Next?", "Done."]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)
        for i in range(2):
            code = {"language": "go", "content": f"func f() int {{ return {i} }}"}
            ws.send_json({"type": "answer", "text": f"step {i}", "code": code})
            drain_turn(ws)
        ws.send_json({"type": "end"})
        ws.receive_json()
    fake.json_replies = [grade_reply(score=4, extra_dims=("correctness", "approach"))]
    rep = client.post(f"/api/interviews/{iv['id']}/report").json()
    assert rep["rubric_version"] == "v2"
    assert "correctness" in rep["scores"] and "communication" not in rep["scores"]
    assert rep["final_code"] == {"language": "go", "code": "func f() int { return 1 }"}
    grader = fake.requests[-1]
    assert "<problem>" in grader.messages[0].content
    assert "func f() int { return 0 }" in grader.messages[0].content
    assert "`correctness`" in grader.system[0].text and "no tests were run" in grader.system[0].text
