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
        "coding_problem": {
            "title": "Merge booking intervals",
            "statement": "Given a list of bookings as [start, end) pairs, return the minimal "
            "list of non-overlapping intervals that covers the same times, sorted by start.",
            "examples": [
                {
                    "input": "[[1,3],[2,6],[8,10]]",
                    "output": "[[1,6],[8,10]]",
                    "explanation": "[1,3] and [2,6] overlap.",
                },
                {
                    "input": "[[1,4],[4,5]]",
                    "output": "[[1,4],[4,5]]",
                    "explanation": "Touching half-open intervals don't overlap.",
                },
            ],
            "constraints": ["0 <= n <= 10^5", "start < end"],
            "hints": ["Sort by start first.", "Track the current merged interval."],
            "expected_approach": "Sort, then sweep: O(n log n) time, O(n) space.",
        },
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
