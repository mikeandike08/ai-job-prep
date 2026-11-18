from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from jobprep import __version__
from jobprep.deps import DbSession

router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: str
    version: str
    database: str


@router.get("/api/health")
def health(db: DbSession) -> Health:
    db.execute(text("SELECT 1"))
    return Health(status="ok", version=__version__, database="ok")
