"""System design prompts: a curated bank of classics, or one tailored by the planner.

The candidate sees only the title and the prompt. Scale numbers, the requirements to draw
out, the deep dives and the common pitfalls stay in the interviewer's private plan.
"""

from __future__ import annotations

import random
from typing import Any, Literal

from pydantic import BaseModel, Field


class DesignProblem(BaseModel):
    title: str = Field(description="Short name, e.g. 'Design a ride-hailing dispatch service'")
    prompt: str = Field(
        description="Shown to the candidate: 1-3 sentences, deliberately open-ended. "
        "No numbers or requirements: they should ask."
    )
    requirements: list[str] = Field(
        description="PRIVATE: functional and non-functional requirements a strong candidate "
        "should pin down, in priority order"
    )
    scale: list[str] = Field(
        description="PRIVATE: numbers to give when asked (users, QPS, data size, latency)"
    )
    core_components: list[str] = Field(
        description="PRIVATE: what a solid high-level design contains"
    )
    deep_dives: list[str] = Field(
        description="PRIVATE: 3-5 follow-ups to push on (bottlenecks, failure, consistency)"
    )
    pitfalls: list[str] = Field(description="PRIVATE: common mistakes to probe")
    tags: list[str] = []


class StoredDesign(DesignProblem):
    id: str
    source: Literal["bank", "generated"]
    difficulty: Literal["easy", "medium", "hard"] | None = None


def public_view(p: StoredDesign) -> dict[str, Any]:
    return {"kind": "design", "id": p.id, "title": p.title, "prompt": p.prompt,
            "source": p.source, "tags": p.tags}  # fmt: skip


def interviewer_view(p: StoredDesign) -> dict[str, Any]:
    return p.model_dump(exclude={"difficulty"})


# ---- choosing --------------------------------------------------------------------------


def bank() -> tuple[StoredDesign, ...]:
    from jobprep.design.bank import PROMPTS

    return PROMPTS


def catalog(difficulty: str, avoid: set[str]) -> list[StoredDesign]:
    """Bank prompts fitting this difficulty (unrated ones fit all), unused first."""
    fits = [p for p in bank() if p.difficulty in (None, difficulty)]
    return [p for p in fits if p.id not in avoid] or fits


def catalog_text(prompts: list[StoredDesign]) -> str:
    return "\n".join(f"- {p.id}: {p.title} [{', '.join(p.tags)}]" for p in prompts)


def pick_classic(
    chosen_id: str | None, difficulty: str, avoid: set[str], seed: str
) -> StoredDesign:
    options = catalog(difficulty, avoid)
    by_id = {p.id: p for p in options}
    if chosen_id in by_id:
        return by_id[chosen_id]
    return random.Random(seed).choice(options)


def from_generated(g: DesignProblem | None, problem_id: str) -> StoredDesign | None:
    """The planner's tailored prompt, if it's usable."""
    if g is None or not g.title.strip() or len(g.prompt.strip()) < 20:
        return None
    if not (g.requirements and g.core_components and g.deep_dives):
        return None
    return StoredDesign(**g.model_dump(), id=problem_id, source="generated")


def design_note(style: str, difficulty: str, avoid: set[str], company: str | None) -> str:
    """Planner instructions for picking or writing the design prompt."""
    if style == "classic":
        who = company or "companies hiring for this role"
        return (
            "Design prompt style: CLASSIC. Set `design_problem` to null and set "
            "`classic_design_id` to the id from this catalog that best fits what "
            f"{who} is known to ask:\n" + catalog_text(catalog(difficulty, avoid))
        )
    return (
        "Design prompt style: TAILORED. Write an original `design_problem` that resembles a "
        "system this company actually builds or runs (use the job notes), sized for the "
        "difficulty. Set `classic_design_id` to null."
    )
