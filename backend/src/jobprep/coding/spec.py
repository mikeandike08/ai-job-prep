"""Language-neutral coding problems (vault: Systems/Code Editor.md, PR 2).

A problem is a function signature over a small set of types plus JSON test cases. From the
signature we render starter code for every editor language, so the model never has to write
six signatures (and can't get them inconsistent). Tests are `args` (a JSON list, one value per
parameter) and `expected` (a JSON value), compared exactly, as unordered lists, or as floats.
"""

from __future__ import annotations

import json
import math
from typing import Any, Literal

from pydantic import BaseModel, Field

ValueType = Literal[
    "int", "float", "bool", "string",
    "int[]", "float[]", "bool[]", "string[]",
    "int[][]", "string[][]",
]  # fmt: skip
VALUE_TYPES: tuple[str, ...] = ValueType.__args__  # type: ignore[attr-defined]
Compare = Literal["exact", "unordered", "float"]
Language = Literal["python", "javascript", "typescript", "java", "cpp", "go"]
LANGUAGES: tuple[str, ...] = Language.__args__  # type: ignore[attr-defined]

MIN_TESTS = 5
MIN_VISIBLE = 2
FLOAT_TOL = 1e-6


class Param(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-zA-Z0-9_]{0,30}$")
    type: ValueType


class Signature(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-zA-Z0-9_]{0,40}$", description="camelCase or snake_case")
    params: list[Param]
    returns: ValueType


class TestCase(BaseModel):
    args: list[Any]
    expected: Any
    visible: bool = False  # shown as an example
    explanation: str = ""


class LeetCodeRef(BaseModel):
    """The well-known LeetCode problem this one corresponds to. Statements are written in our
    own words (LeetCode's text is copyrighted); `variant` means the I/O differs slightly."""

    number: int
    slug: str
    variant: bool = False

    @property
    def url(self) -> str:
        return f"https://leetcode.com/problems/{self.slug}/"


class Problem(BaseModel):
    """Full problem, private parts included. Lives in the interview's plan."""

    id: str
    title: str
    statement: str
    constraints: list[str]
    difficulty: Literal["easy", "medium", "hard"]
    tags: list[str] = []
    signature: Signature
    compare: Compare = "exact"
    tests: list[TestCase]
    reference_solution_python: str
    hints: list[str] = []
    expected_approach: str = ""
    source: Literal["generated", "bank"] = "generated"
    leetcode: LeetCodeRef | None = None


# ---- type checking ----------------------------------------------------------------


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _scalar_ok(t: str, v: Any) -> bool:
    if t == "int":
        return _is_int(v)
    if t == "float":
        return (_is_int(v) or isinstance(v, float)) and math.isfinite(v)
    if t == "bool":
        return isinstance(v, bool)
    if t == "string":
        return isinstance(v, str)
    raise ValueError(t)


def value_matches(t: str, v: Any) -> bool:
    if t.endswith("[][]"):
        inner = t[:-4]
        return isinstance(v, list) and all(
            isinstance(row, list) and all(_scalar_ok(inner, x) for x in row) for row in v
        )
    if t.endswith("[]"):
        return isinstance(v, list) and all(_scalar_ok(t[:-2], x) for x in v)
    return _scalar_ok(t, v)


def outputs_equal(compare: str, expected: Any, actual: Any) -> bool:
    if compare == "float":
        if isinstance(expected, list) and isinstance(actual, list):
            return len(expected) == len(actual) and all(
                outputs_equal("float", e, a) for e, a in zip(expected, actual, strict=True)
            )
        try:
            return math.isclose(
                float(expected), float(actual), rel_tol=FLOAT_TOL, abs_tol=FLOAT_TOL
            )
        except (TypeError, ValueError):
            return False
    if compare == "unordered":
        if not (isinstance(expected, list) and isinstance(actual, list)):
            return False
        key = lambda x: json.dumps(x, sort_keys=True)  # noqa: E731
        return sorted(expected, key=key) == sorted(actual, key=key)
    return expected == actual


def validate_problem(p: Problem) -> list[str]:
    """Structural checks; returns a list of problems (empty = valid)."""
    errors: list[str] = []
    names = [x.name for x in p.signature.params]
    if len(set(names)) != len(names):
        errors.append("duplicate parameter names")
    if len(p.tests) < MIN_TESTS:
        errors.append(f"needs at least {MIN_TESTS} tests")
    if sum(t.visible for t in p.tests) < MIN_VISIBLE:
        errors.append(f"needs at least {MIN_VISIBLE} visible examples")
    for i, t in enumerate(p.tests):
        if len(t.args) != len(p.signature.params):
            errors.append(f"test {i}: expected {len(names)} args, got {len(t.args)}")
            continue
        for param, value in zip(p.signature.params, t.args, strict=True):
            if not value_matches(param.type, value):
                errors.append(f"test {i}: {param.name} is not {param.type}")
        if not value_matches(p.signature.returns, t.expected):
            errors.append(f"test {i}: expected value is not {p.signature.returns}")
    if p.compare == "unordered" and not p.signature.returns.endswith("[]"):
        errors.append("unordered comparison needs a list return type")
    if "def " + p.signature.name not in p.reference_solution_python:
        errors.append("reference solution doesn't define the function")
    return errors


# ---- starter code ------------------------------------------------------------------

_TYPES: dict[str, dict[str, str]] = {
    "python": {"int": "int", "float": "float", "bool": "bool", "string": "str"},
    "typescript": {"int": "number", "float": "number", "bool": "boolean", "string": "string"},
    "java": {"int": "int", "float": "double", "bool": "boolean", "string": "String"},
    "cpp": {"int": "int", "float": "double", "bool": "bool", "string": "string"},
    "go": {"int": "int", "float": "float64", "bool": "bool", "string": "string"},
}


def type_in(lang: str, t: str) -> str:
    depth = t.count("[]")
    base = _TYPES["typescript" if lang == "javascript" else lang][t.replace("[]", "")]
    if lang == "python":
        for _ in range(depth):
            base = f"list[{base}]"
        return base
    if lang in ("typescript", "javascript", "java"):
        return base + "[]" * depth
    if lang == "cpp":
        for _ in range(depth):
            base = f"vector<{base}>"
        return base
    if lang == "go":
        return "[]" * depth + base
    raise ValueError(lang)


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)


def starter_code(sig: Signature, lang: str) -> str:
    """A signature-only stub in the given language."""
    if lang == "python":
        params = ", ".join(f"{p.name}: {type_in('python', p.type)}" for p in sig.params)
        return f"def {sig.name}({params}) -> {type_in('python', sig.returns)}:\n    pass\n"
    fn = _camel(sig.name)
    names = [_camel(p.name) for p in sig.params]
    if lang == "javascript":
        doc = "\n".join(
            f" * @param {{{type_in('javascript', p.type)}}} {n}"
            for p, n in zip(sig.params, names, strict=True)
        )
        ret = type_in("javascript", sig.returns)
        return (
            f"/**\n{doc}\n * @returns {{{ret}}}\n */\nfunction {fn}({', '.join(names)}) {{\n\n}}\n"
        )
    if lang == "typescript":
        params = ", ".join(
            f"{n}: {type_in('typescript', p.type)}" for p, n in zip(sig.params, names, strict=True)
        )
        return f"function {fn}({params}): {type_in('typescript', sig.returns)} {{\n\n}}\n"
    if lang == "java":
        params = ", ".join(
            f"{type_in('java', p.type)} {n}" for p, n in zip(sig.params, names, strict=True)
        )
        return (
            f"class Solution {{\n    public {type_in('java', sig.returns)} {fn}({params}) {{\n\n"
            "    }\n}\n"
        )
    if lang == "cpp":
        params = ", ".join(
            f"{type_in('cpp', p.type)} {n}" for p, n in zip(sig.params, names, strict=True)
        )
        return (
            "#include <string>\n#include <vector>\nusing namespace std;\n\n"
            f"class Solution {{\npublic:\n    {type_in('cpp', sig.returns)} {fn}({params}) {{\n\n"
            "    }\n};\n"
        )
    if lang == "go":
        params = ", ".join(
            f"{n} {type_in('go', p.type)}" for p, n in zip(sig.params, names, strict=True)
        )
        return f"func {fn}({params}) {type_in('go', sig.returns)} {{\n\n}}\n"
    raise ValueError(lang)


# ---- what the candidate sees --------------------------------------------------------


def _fmt(v: Any) -> str:
    return json.dumps(v, separators=(", ", ": "))


def public_view(p: Problem) -> dict[str, Any]:
    """Statement, visible examples, signature and starters. No hidden tests or solution."""
    examples = []
    for t in p.tests:
        if not t.visible:
            continue
        args = ", ".join(
            f"{param.name} = {_fmt(v)}" for param, v in zip(p.signature.params, t.args, strict=True)
        )
        examples.append({"input": args, "output": _fmt(t.expected), "explanation": t.explanation})
    return {
        "id": p.id,
        "title": p.title,
        "statement": p.statement,
        "examples": examples,
        "constraints": p.constraints,
        "signature": p.signature.model_dump(),
        "starters": {lang: starter_code(p.signature, lang) for lang in LANGUAGES},
        "source": p.source,
        "test_count": len(p.tests),
        "leetcode": ({**p.leetcode.model_dump(), "url": p.leetcode.url} if p.leetcode else None),
    }


def interviewer_view(p: Problem) -> dict[str, Any]:
    """What goes into the interviewer's private plan: everything except the raw test list."""
    return {
        **public_view(p),
        "hints": p.hints,
        "expected_approach": p.expected_approach,
        "reference_solution_python": p.reference_solution_python,
    }
