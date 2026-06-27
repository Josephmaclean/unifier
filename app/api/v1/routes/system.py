from fastapi import APIRouter

from app.repository.connection import DB

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health")
async def health(db: DB) -> dict[str, str]:
    db.connection.ping()
    return {"status": "ok"}
