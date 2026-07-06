from fastapi import APIRouter

from app.api.v1.routes import (
    catalog,
    graph,
    ingestion,
    projects,
    sync,
    system,
    webhooks,
)

router = APIRouter()
router.include_router(system.router)
router.include_router(ingestion.router)
router.include_router(catalog.router)
router.include_router(graph.router)
router.include_router(projects.router)
router.include_router(webhooks.router)
router.include_router(sync.router)
