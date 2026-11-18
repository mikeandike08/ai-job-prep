"""Spend: per month, per task, per interview, and an optional monthly budget. Issue #29."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from jobprep.db.models import Interview, Job, LLMUsage, UserSettings
from jobprep.deps import CurrentUser, DbSession

router = APIRouter(tags=["usage"])

# Show the budget warning from this share of the monthly budget.
WARN_AT = 0.8


class MonthSpend(BaseModel):
    month: str  # YYYY-MM
    cost_usd: float
    calls: int


class TaskSpend(BaseModel):
    task: str
    cost_usd: float
    calls: int


class InterviewSpend(BaseModel):
    interview_id: str
    label: str
    date: datetime
    cost_usd: float


class UsageSummary(BaseModel):
    this_month_usd: float
    all_time_usd: float
    budget_usd: float | None
    budget_state: str  # none | ok | near | over
    months: list[MonthSpend]
    tasks: list[TaskSpend]
    interviews: list[InterviewSpend]
    avg_per_interview_usd: float | None
    local_calls: int  # calls on free local models


class BudgetIn(BaseModel):
    monthly_budget_usd: float | None = Field(default=None, ge=0, le=10_000)


def _month(dt: datetime) -> str:
    return dt.strftime("%Y-%m")


@router.get("/api/usage/summary")
def summary(db: DbSession, user: CurrentUser) -> UsageSummary:
    rows = list(
        db.scalars(
            select(LLMUsage).where(LLMUsage.user_id == user.id).order_by(LLMUsage.created_at)
        )
    )
    months: dict[str, list[float]] = defaultdict(lambda: [0.0, 0])
    tasks: dict[str, list[float]] = defaultdict(lambda: [0.0, 0])
    for r in rows:
        m = months[_month(r.created_at)]
        m[0] += r.cost_usd
        m[1] += 1
        t = tasks[r.task]
        t[0] += r.cost_usd
        t[1] += 1
    now_month = _month(datetime.now(UTC))
    this_month = months[now_month][0] if now_month in months else 0.0

    interviews: list[InterviewSpend] = []
    for iv in db.scalars(
        select(Interview).where(Interview.user_id == user.id).order_by(Interview.created_at.desc())
    ):
        job = db.get(Job, iv.job_id) if iv.job_id else None
        label = " at ".join(x for x in (job.role_title, job.company) if x) if job else ""
        interviews.append(
            InterviewSpend(
                interview_id=iv.id,
                label=label or "Mock interview",
                date=iv.created_at,
                cost_usd=round(iv.cost_usd or 0.0, 4),
            )
        )
    graded = [i.cost_usd for i in interviews if i.cost_usd > 0]

    row = db.get(UserSettings, user.id)
    budget = row.monthly_budget_usd if row else None
    if not budget:
        state = "none"
    elif this_month > budget:
        state = "over"
    elif this_month >= budget * WARN_AT:
        state = "near"
    else:
        state = "ok"

    return UsageSummary(
        this_month_usd=round(this_month, 4),
        all_time_usd=round(sum(r.cost_usd for r in rows), 4),
        budget_usd=budget,
        budget_state=state,
        months=[MonthSpend(month=k, cost_usd=round(v[0], 4), calls=int(v[1]))
                for k, v in sorted(months.items())],
        tasks=sorted((TaskSpend(task=k, cost_usd=round(v[0], 4), calls=int(v[1]))
                      for k, v in tasks.items()), key=lambda t: -t.cost_usd),
        interviews=interviews,
        avg_per_interview_usd=round(sum(graded) / len(graded), 4) if graded else None,
        local_calls=sum(1 for r in rows if r.provider == "ollama"),
    )  # fmt: skip


@router.put("/api/usage/budget")
def set_budget(body: BudgetIn, db: DbSession, user: CurrentUser) -> BudgetIn:
    row = db.get(UserSettings, user.id)
    assert row is not None
    row.monthly_budget_usd = body.monthly_budget_usd or None
    db.commit()
    return BudgetIn(monthly_budget_usd=row.monthly_budget_usd)
