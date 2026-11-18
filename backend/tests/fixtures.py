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
