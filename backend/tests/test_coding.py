import json

from jobprep.db.models import Interview, InterviewTurn
from jobprep.grading.rubric import dimensions_for, overall_score, rubric_version
from jobprep.services.interviews import code_block
from tests.fixtures import CODING_PLAN, PLAN, PROBLEM, grade_reply
from tests.test_m1_flow import drain_turn, make_job, upload


def create(client, fake, **body):
    fake.json_replies = [{"name": "", "headline": "", "seniority": "mid", "skills": [],
                          "experience": [], "projects": [], "education": []}]  # fmt: skip
    upload(client)
    from tests.fixtures import PERSONA_MD

    fake.replies = [PERSONA_MD]
    job = make_job(client).json()
    payload = {"job_id": job["id"], "difficulty": "medium", "planned_minutes": 45,
               "problem_style": "tailored", **body}  # fmt: skip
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
    from jobprep.coding.problems import GeneratedProblem, from_generated
    from jobprep.coding.spec import public_view

    pub = public_view(from_generated(GeneratedProblem.model_validate(PROBLEM), "medium", "p1"))
    assert "hints" not in pub and "reference_solution_python" not in pub and "tests" not in pub
    assert pub["examples"][0] == {
        "input": "intervals = [[1, 3], [2, 4]]",
        "output": "[[1, 4]]",
        "explanation": "They overlap.",
    }
    assert pub["test_count"] == 5 and pub["source"] == "generated"
    assert pub["starters"]["python"].startswith("def merge(intervals: list[list[int]])")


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
        assert "reference_solution_python" not in json.dumps(problem_msg)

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
    plan_text = fake.requests[-1].system[3].text
    assert "Includes coding" in plan_text
    assert "reference_solution_python" in plan_text  # the interviewer may see the solution
    assert "problem_private" not in plan_text and "args_json" not in plan_text  # tests stay out
    with app.state.db.session_factory() as db:
        row = db.get(Interview, iv["id"])
        assert row.plan["problem_private"]["source"] == "generated"
        assert len(row.plan["problem_private"]["tests"]) == 5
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
    assert "`correctness`" in grader.system[0].text and "[Test run" in grader.system[0].text


def test_interview_falls_back_to_bank_without_repeats(app, client, fake):
    seen = []
    for _ in range(2):
        iv = create(client, fake, type="coding", difficulty="easy").json()
        fake.json_replies = [{**PLAN, "coding_problem": None}]
        fake.replies = ["Let's code."]
        with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
            ws.receive_json()
            ws.send_json({"type": "start"})
            msgs = drain_turn(ws)
        problem = next(m for m in msgs if m["type"] == "problem")["problem"]
        assert problem["source"] == "bank"
        assert problem["starters"]["go"].startswith("func ")
        seen.append(problem["id"])
        with app.state.db.session_factory() as db:
            assert db.get(Interview, iv["id"]).plan["coding_problem_fallback"]
    assert seen[0] != seen[1]
