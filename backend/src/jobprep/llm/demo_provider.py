"""Offline demo provider for UI development without an API key or local model.

Enable with JOBPREP_DEMO_LLM=1. It stands in for every task with canned but plausible
output, so the whole flow (resume, persona, plan, interview) can be clicked through.
Never used unless explicitly enabled.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from pydantic import BaseModel

from jobprep.llm.sentences import SentenceSplitter
from jobprep.llm.types import (
    Capabilities,
    ChatEvent,
    ChatRequest,
    Done,
    HealthStatus,
    JsonResult,
    ModelInfo,
    Sentence,
    TextDelta,
    Usage,
)

PERSONA = """---
extends: base_interviewer
company: Demo Co
role: Software Engineer
seniority: mid
generated_by: demo
---
## About the role
A demo role for trying the app without an API key.
## What this company likely values
Ownership, clear communication, pragmatic engineering.
## Technical focus areas
APIs, data modelling, testing, reliability.
## Behavioral competencies to probe
Ownership, collaboration, handling ambiguity.
## Question themes (not a fixed script)
A project they are proud of; a production incident; a disagreement with a teammate.
## Things to avoid
Trivia questions.
## Sources
None (demo mode).
"""

LINES = [
    "Hi, I'm Sam, and I'll be your interviewer today. This will be a mix of questions about "
    "your experience and some technical discussion. To start, could you tell me a bit about "
    "yourself and what you're working on now?",
    "Thanks, that's a helpful overview. Tell me about a project you're particularly proud of. "
    "What was your part in it?",
    "Interesting. What was the hardest technical decision on that project, and what "
    "alternatives did you consider?",
    "Makes sense. If the load on that system grew ten times, what would break first?",
    "Let's switch gears. Tell me about a time you disagreed with a teammate about an approach.",
    "Thanks. We're close to time, so do you have any questions for me?",
    "Great question. Thanks so much for your time today; your written feedback will be ready "
    "shortly.",
]

_DEMO_DIMS = (
    "star_structure", "specificity_impact", "role_relevance", "communication", "self_awareness",
    "technical_depth", "tradeoffs", "concept_accuracy", "design_thinking",
    "technical_explanation", "resume_depth", "resume_consistency",
    "requirements", "estimation", "high_level_design", "data_and_apis", "scaling_reliability",
    "design_tradeoffs", "design_communication",
)  # fmt: skip

JSON: dict[str, dict[str, Any]] = {
    "GradeOut": {
        "dimensions": [
            {"id": d, "score": 2 + (i % 3), "evidence": "", "comment": "Demo score."}
            for i, d in enumerate(_DEMO_DIMS)
        ],
        "strengths": [
            {
                "title": "Clear overview",
                "quote": "(demo)",
                "why": "Demo mode: no model graded this.",
            }
        ],
        "improvements": [
            {
                "title": "Quantify impact",
                "quote": "(demo)",
                "suggestion": "Add a number to each result.",
                "better_answer": "I cut p95 latency from 800 ms to 300 ms.",
            }
        ],
        "question_notes": [{"question": "Tell me about yourself", "note": "Demo note."}],
        "next_focus": ["Specific results", "Trade-offs"],
        "summary": "This is a demo report. Connect an API key or a local model for real feedback.",
    },
    "ResumeProfile": {
        "name": "Demo Candidate",
        "headline": "Software engineer (demo profile: no model was called)",
        "seniority": "mid",
        "skills": ["Python", "TypeScript", "PostgreSQL"],
        "experience": [
            {
                "title": "Software Engineer",
                "company": "Example Corp",
                "dates": "2023 - Present",
                "highlights": ["Built internal APIs"],
                "technologies": ["Python"],
            }
        ],
        "projects": [],
        "education": [],
    },
    "InterviewPlan": {
        # A valid generated problem, so demo mode exercises in-browser verification.
        "coding_problem": {
            "title": "Busiest minute",
            "statement": "Given request timestamps in seconds (unsorted), return the start of "
            "the 60-second window `[t, t + 60)` containing the most requests, choosing the "
            "smallest `t` that is itself a timestamp. Return -1 for no requests.",
            "constraints": ["0 <= len(timestamps) <= 10^5"],
            "tags": ["sorting", "sliding window"],
            "function_name": "busiest_minute",
            "params": [{"name": "timestamps", "type": "int[]"}],
            "returns": "int",
            "compare": "exact",
            "tests": [
                {
                    "args_json": "[[0, 10, 20, 100]]",
                    "expected_json": "0",
                    "visible": True,
                    "explanation": "[0, 60) holds three requests.",
                },
                {
                    "args_json": "[[5, 70, 71, 72]]",
                    "expected_json": "70",
                    "visible": True,
                    "explanation": "",
                },
                {"args_json": "[[]]", "expected_json": "-1", "visible": False, "explanation": ""},
                {"args_json": "[[7]]", "expected_json": "7", "visible": False, "explanation": ""},
                {
                    "args_json": "[[60, 0, 59]]",
                    "expected_json": "0",
                    "visible": False,
                    "explanation": "",
                },
                {
                    "args_json": "[[0, 60, 61, 119]]",
                    "expected_json": "60",
                    "visible": False,
                    "explanation": "",
                },
            ],
            "reference_solution_python": (
                "def busiest_minute(timestamps):\n"
                "    ts = sorted(timestamps)\n"
                "    best, best_t, j = 0, -1, 0\n"
                "    for i, t in enumerate(ts):\n"
                "        while j < len(ts) and ts[j] < t + 60:\n"
                "            j += 1\n"
                "        if j - i > best:\n"
                "            best, best_t = j - i, t\n"
                "    return best_t\n"
            ),
            "hints": ["Sort first.", "Two pointers over the sorted list."],
            "expected_approach": "Sort, then sliding window: O(n log n).",
        },  # fmt: skip
        "interviewer_first_name": "Sam",
        "focus_competencies": ["ownership", "technical depth"],
        "sections": [
            {"name": "Intro", "kind": "intro", "minutes": 2, "goals": [], "question_ideas": []},
            {
                "name": "Experience",
                "kind": "resume",
                "minutes": 10,
                "goals": [],
                "question_ideas": [],
            },
            {
                "name": "Questions",
                "kind": "candidate_questions",
                "minutes": 3,
                "goals": [],
                "question_ideas": [],
            },
        ],
    },  # fmt: skip
}


class DemoProvider:
    name = "demo"
    capabilities = Capabilities(structured_output=True)

    async def stream_chat(self, req: ChatRequest) -> AsyncIterator[ChatEvent]:
        is_persona = any("base_instructions" in p.text for p in req.system)
        assistant_turns = sum(1 for m in req.messages if m.role == "assistant")
        text = PERSONA if is_persona else LINES[min(assistant_turns, len(LINES) - 1)]
        splitter = SentenceSplitter()
        for i, word in enumerate(text.split(" ")):
            chunk = word if i == 0 else " " + word
            await asyncio.sleep(0.02)
            yield TextDelta(chunk)
            for s in splitter.feed(chunk):
                yield Sentence(s)
        for s in splitter.flush():
            yield Sentence(s)
        yield Done("end_turn", "demo", Usage(), 0.0)

    async def complete_json[T: BaseModel](self, req: ChatRequest, schema: type[T]) -> JsonResult[T]:
        await asyncio.sleep(0.3)
        return JsonResult(schema.model_validate(JSON[schema.__name__]), "demo", Usage(), 0.0)

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo("demo", "Demo (no model)")]

    async def check_ready(self) -> HealthStatus:
        return HealthStatus(True, "Demo mode: no model is called.")
