"""Record LLM usage and cost per call (vault: Systems/Data Model.md, llm_usage)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from jobprep.db.models import Interview, LLMUsage
from jobprep.llm.types import Usage


def record_usage(
    db: Session,
    *,
    user_id: str,
    task: str,
    provider: str,
    model: str,
    usage: Usage,
    cost_usd: float,
    interview_id: str | None = None,
) -> None:
    db.add(
        LLMUsage(
            user_id=user_id,
            interview_id=interview_id,
            task=task,
            provider=provider,
            model=model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=usage.cache_read_tokens,
            cache_write_tokens=usage.cache_write_tokens,
            web_searches=usage.web_searches,
            cost_usd=cost_usd,
        )
    )
    if interview_id:
        iv = db.get(Interview, interview_id)
        if iv is not None:
            iv.cost_usd = round((iv.cost_usd or 0.0) + cost_usd, 6)
