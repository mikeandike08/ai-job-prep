from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import text

from jobprep import __version__
from jobprep.deps import DbSession

router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: str
    version: str
    database: str
    demo_llm: bool = False


@router.get("/api/health")
def health(request: Request, db: DbSession) -> Health:
    db.execute(text("SELECT 1"))
    demo = request.app.state.settings.demo_llm
    return Health(status="ok", version=__version__, database="ok", demo_llm=demo)
