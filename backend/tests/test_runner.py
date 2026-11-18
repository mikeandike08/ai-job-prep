"""PR 3: runtime serving, tests endpoint, verification of generated problems, run results."""

import httpx
import pytest

from jobprep.db.models import Interview
from tests.fixtures import CODING_PLAN, PLAN, grade_reply
from tests.test_coding import create
from tests.test_m1_flow import drain_turn


def test_pyodide_served_and_cached(app, client, settings):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, content=b"\x00asm-fake")

    app.state.runtime_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    r = client.get("/api/runtime/pyodide/pyodide.asm.wasm")
    assert r.status_code == 200 and r.content == b"\x00asm-fake"
    assert r.headers["content-type"] == "application/wasm"
    assert client.get("/api/runtime/pyodide/pyodide.asm.wasm").status_code == 200
    assert len(calls) == 1  # cached on disk after the first download
    assert calls[0].endswith("/v314.0.7/full/pyodide.asm.wasm")
    assert client.get("/api/runtime/pyodide/evil.js").status_code == 404
    assert client.get("/api/runtime/pyodide/..%2Fsecrets.json").status_code == 404


def test_pyodide_download_failure(app, client):
    app.state.runtime_http = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(500))
    )
    assert client.get("/api/runtime/pyodide/pyodide.mjs").status_code == 503


def start_coding(client, fake, plan, can_verify, verify_reply=None):
    iv = create(client, fake, type="coding").json()
    fake.json_replies = [plan]
    fake.replies = ["Let's code.", "Next."]
    ws_ctx = client.websocket_connect(f"/api/interviews/{iv['id']}/ws")
    ws = ws_ctx.__enter__()
    ws.receive_json()
    ws.send_json({"type": "start", "can_verify": can_verify})
    verify = None
    if verify_reply is not None:
        while (m := ws.receive_json())["type"] != "verify":
            pass
        verify = m
        ws.send_json({"type": "verify_result", **verify_reply})
    msgs = drain_turn(ws)
    return iv, ws_ctx, ws, verify, msgs


def problem_from(msgs):
    return next(m for m in msgs if m["type"] == "problem")["problem"]


def test_tests_endpoint(client, fake):
    iv = create(client, fake, type="coding").json()
    assert client.get(f"/api/interviews/{iv['id']}/tests").status_code == 404  # not started
    iv, ctx, ws, _, _ = start_coding(client, fake, CODING_PLAN, can_verify=False)
    ctx.__exit__(None, None, None)
    t = client.get(f"/api/interviews/{iv['id']}/tests").json()
    assert t["function"] == "merge" and t["params"] == ["intervals"] and t["compare"] == "exact"
    assert len(t["tests"]) == 5 and sum(x["visible"] for x in t["tests"]) == 2


def test_verification_pass_marks_verified(app, client, fake):
    iv, ctx, ws, verify, msgs = start_coding(
        client, fake, CODING_PLAN, can_verify=True, verify_reply={"passed": 5, "total": 5}
    )
    ctx.__exit__(None, None, None)
    assert verify["language"] == "python" and verify["function"] == "merge"
    assert "def merge" in verify["code"] and len(verify["tests"]) == 5
    p = problem_from(msgs)
    assert p["source"] == "generated" and p["verified"] is True
    with app.state.db.session_factory() as db:
        assert db.get(Interview, iv["id"]).plan["problem_private"]["verified"] is True


def test_verification_failure_falls_back_to_bank(app, client, fake):
    reply = {"passed": 3, "total": 5, "error": "test 4: expected [[1,5]] got [[1,4],[4,5]]"}
    iv, ctx, ws, verify, msgs = start_coding(
        client, fake, CODING_PLAN, can_verify=True, verify_reply=reply
    )
    ctx.__exit__(None, None, None)
    p = problem_from(msgs)
    assert p["source"] == "bank"
    with app.state.db.session_factory() as db:
        reason = db.get(Interview, iv["id"]).plan["coding_problem_fallback"]
    assert reason.startswith("reference solution failed verification (3/5)")


def test_no_verification_for_bank_or_old_clients(client, fake):
    _, ctx, _, _, msgs = start_coding(client, fake, {**PLAN, "coding_problem": None}, True)
    ctx.__exit__(None, None, None)
    assert problem_from(msgs)["source"] == "bank"  # no verify round-trip needed
    _, ctx, _, _, msgs = start_coding(client, fake, CODING_PLAN, can_verify=False)
    ctx.__exit__(None, None, None)
    assert "verified" not in problem_from(msgs)


@pytest.mark.parametrize("bad", [
    {"passed": 9, "total": 5, "language": "python"},
    {"passed": 1, "total": 5, "language": "java"},
    "not a dict",
])  # fmt: skip
def test_bad_run_results_ignored(client, fake, bad):
    iv, ctx, ws, _, _ = start_coding(client, fake, CODING_PLAN, can_verify=False)
    ws.send_json({"type": "answer", "text": "done", "run": bad})
    drain_turn(ws)
    ctx.__exit__(None, None, None)
    assert "[Test run" not in fake.requests[-1].messages[-1].content


def test_run_results_reach_interviewer_and_grader(client, fake):
    iv, ctx, ws, _, _ = start_coding(client, fake, CODING_PLAN, can_verify=False)
    run = {"language": "python", "passed": 4, "total": 5, "failures": [
        {"input": "intervals = [[1, 4], [4, 5]]", "expected": "[[1, 5]]",
         "got": "[[1, 4], [4, 5]]", "error": ""}]}  # fmt: skip
    code = {"language": "python", "content": "def merge(intervals):\n    return intervals"}
    ws.send_json({"type": "answer", "text": "Ran it.", "code": code, "run": run})
    drain_turn(ws)
    fake.replies = ["Ok."]
    ws.send_json({"type": "answer", "text": "", "run": {**run, "passed": 5, "failures": []}})
    drain_turn(ws)
    ws.send_json({"type": "end"})
    ws.receive_json()
    ctx.__exit__(None, None, None)
    msgs = fake.requests[-1].messages
    assert msgs[2].content.endswith(
        "[Test run (python): 4/5 tests passed. Failing input intervals = [[1, 4], [4, 5]]: "
        "expected [[1, 5]], got [[1, 4], [4, 5]].]"
    )
    assert (
        msgs[4].content
        == msgs[4].content.split("\n")[0] + "\n[Test run (python): 5/5 tests passed.]"
    )
    fake.json_replies = [grade_reply()]
    client.post(f"/api/interviews/{iv['id']}/report")
    assert "[Test run (python): 5/5 tests passed.]" in fake.requests[-1].messages[0].content
