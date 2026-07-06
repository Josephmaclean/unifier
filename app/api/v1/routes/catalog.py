from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

from app.catalog.loader import ingest_catalog, load_catalog
from app.db import Graph

router = APIRouter(prefix="/catalog", tags=["catalog"])


class IngestCatalogRequest(BaseModel):
    catalog_path: str


class IngestCatalogResponse(BaseModel):
    service_name: str
    resources_created: int


@router.post("/ingest", status_code=201)
async def ingest_catalog_endpoint(
    request: IngestCatalogRequest,
    graph: Graph,
) -> IngestCatalogResponse:
    path = Path(request.catalog_path)
    if not path.is_file():
        raise HTTPException(
            status_code=422, detail="catalog_path does not exist or is not a file"
        )
    try:
        catalog = load_catalog(path)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    service, resources = ingest_catalog(catalog, graph)
    return IngestCatalogResponse(
        service_name=service.name,
        resources_created=len(resources),
    )
