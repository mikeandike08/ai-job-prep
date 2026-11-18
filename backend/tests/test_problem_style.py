"""Problem style: tailored (generated), classic (LeetCode-style from the bank), or mix."""

from jobprep.coding.problems import bank, classic_catalog, coding_note, pick_classic
from jobprep.db.models import Interview
from tests.fixtures import CODING_PLAN, PLAN
from tests.test_coding import create
from tests.test_m1_flow import drain_turn


def run(client, fake, plan, **body):
    iv = create(client, fake, type="coding", **body).json()
    fake.json_replies = [plan]
    fake.replies = ["Let's code."]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        msgs = drain_turn(ws)
    return iv, next(m for m in msgs if m["type"] == "problem")["problem"]


def test_catalog_and_note():
    medium = classic_catalog("medium", set())
    assert medium and all(p.leetcode and p.difficulty == "medium" for p in medium)
    note = coding_note("classic", "medium", set(), "Stripe")
    assert "CLASSIC" in note and "Stripe" in note and "merge-intervals: LeetCode 56" in note
    assert "TAILORED" in coding_note("tailored", "medium", set(), None)
    assert pick_classic("merge-intervals", "medium", set(), "s").id == "merge-intervals"
    assert pick_classic("not-real", "medium", set(), "s").leetcode is not None
    assert pick_classic("two-sum", "medium", set(), "s").difficulty == "medium"  # wrong level


def test_classic_uses_planner_pick(app, client, fake):
    plan = {**PLAN, "coding_problem": None, "classic_problem_id": "lru-cache"}
    iv, problem = run(client, fake, plan, problem_style="classic", difficulty="hard")
    assert problem["id"] == "lru-cache" and problem["source"] == "bank"
    assert problem["leetcode"] == {"number": 146, "slug": "lru-cache", "variant": True,
                                   "url": "https://leetcode.com/problems/lru-cache/"}  # fmt: skip
    plan_req = fake.requests[-2]  # the planning call (before the interviewer turn)
    assert "CLASSIC" in plan_req.messages[0].content
    assert "lru-cache: LeetCode 146" in plan_req.messages[0].content
    with app.state.db.session_factory() as db:
        row = db.get(Interview, iv["id"])
        assert row.problem_style == "classic" and row.plan["problem_style"] == "classic"
        assert "coding_problem_fallback" not in row.plan


def test_classic_ignores_generated_problem(client, fake):
    _, problem = run(client, fake, CODING_PLAN, problem_style="classic")
    assert problem["source"] == "bank" and problem["leetcode"]


def test_mix_alternates(client, fake):
    styles = []
    for _ in range(3):
        _, problem = run(client, fake, {**CODING_PLAN, "classic_problem_id": None},
                         problem_style="mix")  # fmt: skip
        styles.append(problem["source"])
    assert styles == ["bank", "generated", "bank"]


def test_every_classic_has_unique_leetcode_number():
    nums = [p.leetcode.number for p in bank() if p.leetcode]
    assert len(nums) == len(set(nums))
