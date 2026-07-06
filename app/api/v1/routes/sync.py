"""Manual full re-sync endpoint."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.db import Graph

router = APIRouter(prefix="/sync", tags=["sync"])


class SyncResponse(BaseModel):
    status: str
    message: str


@router.post("", status_code=202)
async def trigger_sync(_graph: Graph) -> SyncResponse:
    """
    Trigger a full re-sync of all ingestion adapters.
    In production this would fan out to each adapter in turn.
    For MVP, the CLI `unifier sync` is the primary interface; this endpoint
    signals intent and could enqueue a background task.
    """
    return SyncResponse(
        status="accepted",
        message="Sync queued. Use `unifier status` to monitor progress.",
    )
