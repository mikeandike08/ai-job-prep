"""Rubric v1 (vault: Systems/Scoring and Reports.md).

Fixed and versioned so scores stay comparable over time. Difficulty changes the questions,
not the bar: a 4 means the same thing at every difficulty.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

RUBRIC_VERSION = "v1"
# v2 = v1 plus the coding group; used only for interviews that included coding, so v1 scores
# stay comparable with each other.
RUBRIC_VERSION_CODING = "v2"
# v3 = the design group, for system design interviews (vault: Systems/System Design.md).
RUBRIC_VERSION_DESIGN = "v3"

Group = Literal["behavioral", "technical", "resume", "coding", "design"]


@dataclass(frozen=True)
class Dimension:
    id: str
    group: Group
    name: str
    description: str
    weight: float = 1.0


DIMENSIONS: tuple[Dimension, ...] = (
    Dimension("star_structure", "behavioral", "Structure",
              "Answers follow situation, task, action, result; easy to follow."),
    Dimension("specificity_impact", "behavioral", "Specificity & impact",
              "Concrete details, numbers and outcomes; clear personal ownership ('I' vs 'we')."),
    Dimension("role_relevance", "behavioral", "Relevance to the role",
              "Examples fit what this role and company care about."),
    Dimension("communication", "behavioral", "Communication",
              "Clear, concise, well-paced; answers the question asked."),
    Dimension("self_awareness", "behavioral", "Self-awareness",
              "Honest about mistakes and trade-offs; shows what they learned."),
    Dimension("technical_depth", "technical", "Technical depth",
              "Understands the why behind their choices, not just the what.", 1.5),
    Dimension("tradeoffs", "technical", "Trade-off reasoning",
              "Weighs alternatives, costs, scaling and failure modes.", 1.5),
    Dimension("concept_accuracy", "technical", "Technical accuracy",
              "Concepts and claims about the role's stack are correct."),
    Dimension("design_thinking", "technical", "Design thinking",
              "Breaks problems down; reasonable architecture for the scale."),
    Dimension("technical_explanation", "technical", "Technical explanation",
              "Explains clearly at the listener's level."),
    Dimension("resume_depth", "resume", "Depth on own projects",
              "Can go well beyond what the resume says about their own work."),
    Dimension("resume_consistency", "resume", "Consistency with resume",
              "What they say matches the level and claims on their resume."),
    Dimension("problem_understanding", "coding", "Problem understanding",
              "Restates the problem, asks clarifying questions, pins down inputs and edge cases."),
    Dimension("approach", "coding", "Approach & data structures",
              "Finds a sound approach, compares options, picks fitting data structures.", 1.5),
    Dimension("correctness", "coding", "Correctness",
              "The final code solves the problem, including edge cases.", 1.5),
    Dimension("complexity", "coding", "Complexity analysis",
              "States and justifies time and space complexity correctly."),
    Dimension("code_quality", "coding", "Code quality",
              "Readable, well-structured code with clear names; idiomatic for the language."),
    Dimension("testing", "coding", "Testing & edge cases",
              "Traces examples, proposes tests, catches their own bugs."),
    Dimension("coding_communication", "coding", "Communicating while coding",
              "Thinks aloud, explains decisions, responds well to hints."),
    Dimension("requirements", "design", "Requirements & scope",
              "Asks about users, features and scale; agrees on functional and non-functional "
              "requirements before designing."),
    Dimension("estimation", "design", "Estimation",
              "Rough numbers for traffic, storage and bandwidth that actually shape the design."),
    Dimension("high_level_design", "design", "High-level design",
              "A coherent end-to-end architecture whose parts and data flow meet the "
              "requirements.", 1.5),
    Dimension("data_and_apis", "design", "Data model & APIs",
              "Sensible API, schema and storage choices for the access patterns."),
    Dimension("scaling_reliability", "design", "Scaling & reliability",
              "Finds bottlenecks and single points of failure; uses partitioning, replication, "
              "caching and queues appropriately.", 1.5),
    Dimension("design_tradeoffs", "design", "Trade-offs",
              "Names alternatives and justifies choices (consistency vs availability, cost, "
              "complexity).", 1.5),
    Dimension("design_communication", "design", "Driving the discussion",
              "Leads with structure, uses the whiteboard well, checks in and adapts to "
              "feedback."),
)  # fmt: skip

GROUPS_BY_TYPE: dict[str, tuple[Group, ...]] = {
    "behavioral": ("behavioral", "resume"),
    "technical": ("technical", "resume"),
    "both": ("behavioral", "technical", "resume"),
    "coding": ("coding",),
    "system_design": ("design",),
}


def dimensions_for(interview_type: str, coding: bool = False) -> list[Dimension]:
    groups = GROUPS_BY_TYPE[interview_type]
    if coding and "coding" not in groups:
        groups = (*groups, "coding")
    return [d for d in DIMENSIONS if d.group in groups]


def rubric_version(interview_type: str, coding: bool = False) -> str:
    if interview_type == "system_design":
        return RUBRIC_VERSION_DESIGN
    return RUBRIC_VERSION_CODING if coding or interview_type == "coding" else RUBRIC_VERSION


def overall_score(
    scores: dict[str, int | None], interview_type: str, coding: bool = False
) -> float | None:
    """Weighted mean of assessed dimensions, mapped from 1-5 onto 0-100."""
    dims = {d.id: d for d in dimensions_for(interview_type, coding)}
    pairs = [(dims[k].weight, v) for k, v in scores.items() if k in dims and v is not None]
    if not pairs:
        return None
    total_w = sum(w for w, _ in pairs)
    mean = sum(w * v for w, v in pairs) / total_w
    return round((mean - 1) / 4 * 100, 1)


def rubric_text(interview_type: str, coding: bool = False) -> str:
    lines = []
    for d in dimensions_for(interview_type, coding):
        lines.append(f"- `{d.id}` ({d.group}) {d.name}: {d.description}")
    return "\n".join(lines)


SCALE = """1 = clearly below the bar for the role (major gaps)
2 = below the bar (noticeable gaps)
3 = meets the bar (solid, typical hire signal)
4 = above the bar (strong, specific, insightful)
5 = exceptional (would stand out in a real loop)"""
