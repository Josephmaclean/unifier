from fastapi import APIRouter

from app.api.v1.routes import ingestion, system

router = APIRouter()
router.include_router(system.router)
router.include_router(ingestion.router)
