from jobprep.db.models import Interview
from jobprep.design.diagram import describe, sanitize
from jobprep.design.problems import bank, catalog
from jobprep.grading.rubric import dimensions_for, overall_score, rubric_version
from tests.fixtures import PLAN, grade_reply
from tests.test_coding import create
from tests.test_m1_flow import drain_turn

TAILORED = {
    "title": "Design a booking calendar service",
    "prompt": "Design the service that lets clinics publish open slots and patients book them.",
    "requirements": ["Book a slot", "No double booking"],
    "scale": ["2k clinics", "50 bookings per second at peak"],
    "core_components": ["Slots DB", "Booking API with conditional writes"],
    "deep_dives": ["Two patients book the same slot at once"],
    "pitfalls": ["Read-then-write race"],
    "tags": ["consistency"],
}


def box(id, label, x=0, y=0, kind="rectangle", **extra):
    return [
        {"id": id, "type": kind, "x": x, "y": y, "boundElements": [{"id": f"{id}-t"}], **extra},
        {"id": f"{id}-t", "type": "text", "text": label, "containerId": id, "x": x, "y": y},
    ]


def arrow(id, start, end, label=None, **extra):
    els = [{"id": id, "type": "arrow", "x": 0, "y": 0, "startBinding": {"elementId": start},
            "endBinding": {"elementId": end}, "startArrowhead": None, "endArrowhead": "arrow",
            **extra}]  # fmt: skip
    if label:
        els.append({"id": f"{id}-t", "type": "text", "text": label, "containerId": id})
    return els


SCENE = [
    *box("c", "Client", 0, 0),
    *box("api", "API  Gateway", 200, 0),
    *box("db", "Postgres", 400, 0, kind="ellipse", frameId="f"),
    *box("x", "", 0, 300),
    *arrow("a1", "c", "api", "HTTPS"),
    *arrow("a2", "api", "db"),
    {"id": "a3", "type": "arrow", "startBinding": {"elementId": "db"}, "endBinding": None,
     "startArrowhead": "arrow", "endArrowhead": None},
    {"id": "f", "type": "frame", "name": "us-east", "x": 380, "y": -20},
    {"id": "n", "type": "text", "text": "cache TTL 5 min", "x": 0, "y": 500},
    {"id": "gone", "type": "rectangle", "isDeleted": True},
    {"id": "pic", "type": "embeddable", "link": "https://evil.example"},
    {"id": "s", "type": "freedraw"},
]  # fmt: skip


def test_describe_whiteboard():
    elements = sanitize(SCENE)
    assert elements is not None
    assert not any(e["id"] in ("gone", "pic") for e in elements)
    assert all(e["link"] is None for e in elements)
    text = describe(elements)
    assert text.splitlines()[0] == "[Whiteboard: 4 box(es), 3 connection(s), 1 note(s)]"
    assert '- "Client"' in text and '- "Postgres" (ellipse)' in text
    assert '- "unlabeled rectangle 1"' in text
    assert '- "Client" -> "API Gateway": "HTTPS"' in text
    assert '- "API Gateway" -> "Postgres"' in text
    assert '- (nothing) -> "Postgres"' in text  # arrowhead at the start: direction flipped
    assert '- "us-east": "Postgres"' in text
    assert '- "cache TTL 5 min"' in text
    assert "1 freehand stroke" in text
    assert describe(sanitize(SCENE) or []) == text  # deterministic
    assert describe([]) == "[Whiteboard: empty]"


def test_sanitize_rejects_bad_scenes():
    assert sanitize("nope") is None
    assert sanitize([{"type": "rectangle"}]) is None  # no id
    assert sanitize([{"id": str(i), "type": "line"} for i in range(700)]) is None
    assert sanitize([{"id": "big", "type": "text", "text": "x" * 500_000}]) is None


def test_bank_and_rubric():
    assert len({p.id for p in bank()}) == len(bank())
    for d in ("easy", "medium", "hard"):
        assert len(catalog(d, set())) >= 3
    assert {d.group for d in dimensions_for("system_design")} == {"design"}
    assert rubric_version("system_design") == "v3"
    assert overall_score({"high_level_design": 5, "estimation": 1}, "system_design") == 60.0


def test_create_needs_30_minutes(client, fake):
    assert create(client, fake, type="system_design", planned_minutes=15).status_code == 422
    assert create(client, fake, type="system_design").status_code == 201


def test_design_interview_flow(app, client, fake):
    iv = create(client, fake, type="system_design").json()  # tailored style
    fake.json_replies = [{**PLAN, "design_problem": TAILORED}]
    fake.replies = ["Prompt is on screen.", "Why Postgres?", "And if it dies?", "Thanks."]
    board = sanitize(SCENE)
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        msgs = drain_turn(ws)
        shown = next(m for m in msgs if m["type"] == "problem")["problem"]
        assert shown == {"kind": "design", "id": f"sdgen-{iv['id'][:8]}",
                         "title": TAILORED["title"], "prompt": TAILORED["prompt"],
                         "source": "generated", "tags": ["consistency"]}  # fmt: skip
        ws.send_json({"type": "answer", "text": "Here's my design.", "diagram": SCENE})
        drain_turn(ws)
        # Unchanged board: not stored again; a code payload is ignored on design interviews.
        ws.send_json({"type": "answer", "text": "Postgres for ACID.", "diagram": board,
                      "code": {"language": "python", "content": "x = 1"}})  # fmt: skip
        drain_turn(ws)
        ws.send_json({"type": "answer", "text": "", "diagram": board[:2]})  # board-only update
        drain_turn(ws)
        ws.send_json({"type": "end"})
        ws.receive_json()

    req = next(r for r in reversed(fake.requests) if len(r.messages) == 7)
    assert "## System design" in req.system[0].text
    plan_text = req.system[3].text
    assert "Includes a shared whiteboard" in plan_text
    assert "Read-then-write race" in plan_text  # private expectations reach the interviewer
    msgs = req.messages
    assert '"Client" -> "API Gateway": "HTTPS"' in msgs[2].content
    assert "[Whiteboard" not in msgs[4].content and "[Editor" not in msgs[4].content
    assert msgs[6].content.endswith('[Whiteboard: 1 box(es), 0 connection(s)]\nBoxes:\n- "Client"')

    detail = client.get(f"/api/interviews/{iv['id']}").json()
    cands = [t for t in detail["turns"] if t["speaker"] == "candidate"]
    assert [t["diagram"] is not None for t in cands] == [True, False, True]

    fake.json_replies = [grade_reply(extra_dims=("high_level_design", "estimation"))]
    rep = client.post(f"/api/interviews/{iv['id']}/report").json()
    assert rep.get("rubric_version") == "v3", rep
    assert set(rep["scores"]) >= {"high_level_design", "requirements"}
    assert "communication" not in rep["scores"]
    assert rep["final_diagram"] == board[:2]
    grader = fake.requests[-1]
    assert "<design_prompt>" in grader.messages[0].content
    assert '"API Gateway" -> "Postgres"' in grader.messages[0].content
    assert "`high_level_design`" in grader.system[0].text


def test_classic_design_prompts_rotate(app, client, fake):
    seen = []
    for chosen in ("sd-chat", "sd-chat", "not-a-real-id"):
        iv = create(client, fake, type="system_design", problem_style="classic").json()
        fake.json_replies = [{**PLAN, "classic_design_id": chosen}]
        fake.replies = ["Let's design."]
        with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
            ws.receive_json()
            ws.send_json({"type": "start"})
            msgs = drain_turn(ws)
        problem = next(m for m in msgs if m["type"] == "problem")["problem"]
        assert problem["source"] == "bank" and "requirements" not in problem
        seen.append(problem["id"])
    assert seen[0] == "sd-chat"
    assert seen[1] != "sd-chat"  # already used: the planner's repeat is replaced
    assert len(set(seen)) == 3
    with app.state.db.session_factory() as db:
        row = db.get(Interview, iv["id"])
        assert row.plan["design_problem"]["deep_dives"]


def test_tailored_falls_back_to_bank(client, fake):
    iv = create(client, fake, type="system_design").json()
    fake.json_replies = [{**PLAN, "design_problem": {**TAILORED, "prompt": "short"}}]
    fake.replies = ["Hi."]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        msgs = drain_turn(ws)
    assert next(m for m in msgs if m["type"] == "problem")["problem"]["source"] == "bank"
