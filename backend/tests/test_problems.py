"""The curated bank must be correct: every reference solution passes every test."""

import pytest

from jobprep.coding.problems import (
    GeneratedProblem,
    bank,
    choose_problem,
    from_generated,
    pick_from_bank,
)
from jobprep.coding.spec import (
    LANGUAGES,
    Signature,
    outputs_equal,
    public_view,
    starter_code,
    validate_problem,
    value_matches,
)
from tests.fixtures import PROBLEM


def run_reference(problem):
    namespace: dict = {}
    exec(problem.reference_solution_python, namespace)  # our own bank code
    return namespace[problem.signature.name]


@pytest.mark.parametrize("problem", bank(), ids=lambda p: p.id)
def test_bank_problem_is_valid_and_reference_passes(problem):
    assert validate_problem(problem) == []
    fn = run_reference(problem)
    import copy

    for i, t in enumerate(problem.tests):
        got = fn(*copy.deepcopy(t.args))
        assert outputs_equal(problem.compare, t.expected, got), f"{problem.id} test {i}: {got!r}"


def test_bank_shape():
    problems = bank()
    assert len(problems) == 36
    assert {p.difficulty for p in problems} == {"easy", "medium", "hard"}
    assert len({p.id for p in problems}) == 36
    assert sum(1 for p in problems if p.leetcode) == 34
    assert len({p.leetcode.number for p in problems if p.leetcode}) == 34
    for p in problems:
        view = public_view(p)
        assert set(view["starters"]) == set(LANGUAGES)


def test_value_matching_and_compare():
    assert value_matches("int", 3) and not value_matches("int", True)
    assert value_matches("float", 2) and not value_matches("float", float("nan"))
    assert value_matches("int[][]", [[1], []]) and not value_matches("int[][]", [1])
    assert value_matches("string[]", []) and not value_matches("string[]", [1])
    assert outputs_equal("unordered", ["a", "b"], ["b", "a"])
    assert not outputs_equal("unordered", ["a", "a"], ["a", "b"])
    assert outputs_equal("float", 2.5, 2.5000000001)
    assert not outputs_equal("exact", [1, 2], [2, 1])


def test_starters_every_language():
    sig = Signature.model_validate({"name": "rate_limit", "params": [
        {"name": "timestamps", "type": "int[]"}, {"name": "window_size", "type": "int"}],
        "returns": "bool[]"})  # fmt: skip
    assert starter_code(sig, "python") == (
        "def rate_limit(timestamps: list[int], window_size: int) -> list[bool]:\n    pass\n"
    )
    assert "function rateLimit(timestamps: number[], windowSize: number): boolean[]" in (
        starter_code(sig, "typescript")
    )
    assert "@param {number[]} timestamps" in starter_code(sig, "javascript")
    assert "public boolean[] rateLimit(int[] timestamps, int windowSize)" in starter_code(
        sig, "java"
    )
    assert "vector<bool> rateLimit(vector<int> timestamps, int windowSize)" in starter_code(
        sig, "cpp"
    )
    assert "func rateLimit(timestamps []int, windowSize int) []bool" in starter_code(sig, "go")


def test_generated_problem_validation_and_fallback():
    good = GeneratedProblem.model_validate(PROBLEM)
    p, reason = choose_problem(good, difficulty="medium", interview_id="abc12345", used_ids=set())
    assert p.source == "generated" and reason is None

    bad = GeneratedProblem.model_validate({**PROBLEM, "tests": PROBLEM["tests"][:2]})
    p, reason = choose_problem(bad, difficulty="hard", interview_id="abc12345", used_ids=set())
    assert p.source == "bank" and p.difficulty == "hard" and "at least 5 tests" in reason

    wrong_type = {**PROBLEM, "tests": [{**t, "expected_json": '"oops"'} for t in PROBLEM["tests"]]}
    with pytest.raises(ValueError, match="expected value is not int"):
        from_generated(GeneratedProblem.model_validate(wrong_type), "easy", "x")
    bad_json = {**PROBLEM, "tests": [{**PROBLEM["tests"][0], "args_json": "[oops"}] * 5}
    with pytest.raises(ValueError, match="unparseable"):
        from_generated(GeneratedProblem.model_validate(bad_json), "easy", "x")
    bad_type = {**PROBLEM, "returns": "dict"}
    with pytest.raises(ValueError):
        from_generated(GeneratedProblem.model_validate(bad_type), "easy", "x")

    p, reason = choose_problem(None, difficulty="easy", interview_id="z", used_ids=set())
    assert p.source == "bank" and reason == "no problem generated"


def test_bank_avoids_repeats():
    easy_ids = {p.id for p in bank() if p.difficulty == "easy"}
    keep = "two-sum"
    for seed in range(20):
        assert pick_from_bank("easy", easy_ids - {keep}, str(seed)).id == keep
    # Everything used: still returns something.
    assert pick_from_bank("easy", easy_ids, "s").difficulty == "easy"
