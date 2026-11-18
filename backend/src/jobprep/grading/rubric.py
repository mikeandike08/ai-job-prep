"""Rubric v1 (vault: Systems/Scoring and Reports.md).

Fixed and versioned so scores stay comparable over time. Difficulty changes the questions,
not the bar: a 4 means the same thing at every difficulty.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

RUBRIC_VERSION = "v1"

Group = Literal["behavioral", "technical", "resume"]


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
)  # fmt: skip

GROUPS_BY_TYPE: dict[str, tuple[Group, ...]] = {
    "behavioral": ("behavioral", "resume"),
    "technical": ("technical", "resume"),
    "both": ("behavioral", "technical", "resume"),
}


def dimensions_for(interview_type: str) -> list[Dimension]:
    groups = GROUPS_BY_TYPE[interview_type]
    return [d for d in DIMENSIONS if d.group in groups]


def overall_score(scores: dict[str, int | None], interview_type: str) -> float | None:
    """Weighted mean of assessed dimensions, mapped from 1-5 onto 0-100."""
    dims = {d.id: d for d in dimensions_for(interview_type)}
    pairs = [(dims[k].weight, v) for k, v in scores.items() if k in dims and v is not None]
    if not pairs:
        return None
    total_w = sum(w for w, _ in pairs)
    mean = sum(w * v for w, v in pairs) / total_w
    return round((mean - 1) / 4 * 100, 1)


def rubric_text(interview_type: str) -> str:
    lines = []
    for d in dimensions_for(interview_type):
        lines.append(f"- `{d.id}` ({d.group}) {d.name}: {d.description}")
    return "\n".join(lines)


SCALE = """1 = clearly below the bar for the role (major gaps)
2 = below the bar (noticeable gaps)
3 = meets the bar (solid, typical hire signal)
4 = above the bar (strong, specific, insightful)
5 = exceptional (would stand out in a real loop)"""
