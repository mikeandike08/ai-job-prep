"""Canned LLM outputs for tests."""

PROFILE = {
    "name": "Ada Lovelace",
    "headline": "Backend engineer focused on data pipelines",
    "seniority": "mid",
    "skills": ["Python", "PostgreSQL", "Kafka"],
    "experience": [
        {
            "title": "Software Engineer",
            "company": "Analytical Engines Ltd",
            "dates": "2022 - Present",
            "highlights": ["Cut pipeline latency 40%"],
            "technologies": ["Python", "Kafka"],
        }
    ],
    "projects": [{"name": "Notes", "description": "Bernoulli numbers", "technologies": []}],
    "education": [{"institution": "Home", "degree": "Mathematics", "dates": ""}],
}

PERSONA_MD = """Sure! Here are the notes.
---
extends: base_interviewer
company: Acme
role: Backend Engineer
seniority: mid
---
## About the role
Build payment APIs.
## Sources
- https://acme.example/engineering
- https://acme.example/values.
"""

PLAN = {
    "interviewer_first_name": "Sam",
    "focus_competencies": ["ownership", "system design"],
    "sections": [
        {"name": "Intro", "kind": "intro", "minutes": 2, "goals": ["rapport"],
         "question_ideas": ["Tell me about yourself"]},
        {"name": "Pipelines", "kind": "technical", "minutes": 10, "goals": ["depth"],
         "question_ideas": ["Kafka trade-offs"]},
        {"name": "Questions", "kind": "candidate_questions", "minutes": 3, "goals": [],
         "question_ideas": []},
    ],
}  # fmt: skip


def grade_reply(score=4, extra_dims=()):
    dims = [
        "star_structure",
        "specificity_impact",
        "role_relevance",
        "communication",
        "self_awareness",
        "technical_depth",
        "tradeoffs",
        "concept_accuracy",
        "design_thinking",
        "technical_explanation",
        "resume_depth",
        "resume_consistency",
    ]
    return {
        "dimensions": [
            {"id": d, "score": score, "evidence": "I cut latency 40%", "comment": "Good."}
            for d in [*dims, *extra_dims]
        ],
        "strengths": [{"title": "Specific", "quote": "I cut latency 40%", "why": "Numbers."}],
        "improvements": [{"title": "Ownership", "quote": "we did it", "suggestion": "Say I.",
                          "better_answer": "I designed the consumer."}],
        "question_notes": [{"question": "Why Kafka?", "note": "Solid."}],
        "next_focus": ["Trade-offs"],
        "summary": "Solid interview.",
    }  # fmt: skip


PROBLEM = {
    "title": "Merge intervals",
    "statement": "Merge overlapping intervals.",
    "examples": [{"input": "[[1,3],[2,4]]", "output": "[[1,4]]", "explanation": ""}],
    "constraints": ["n <= 10^5"],
    "hints": ["Sort first"],
    "expected_approach": "Sort and sweep, O(n log n).",
}
CODING_PLAN = {**PLAN, "coding_problem": PROBLEM}
