from fastapi import APIRouter, Query

from app.db import Graph
from app.repository.traversal import TraversalResult, get_blast_radius, get_dependencies

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("/blast-radius")
async def blast_radius(
    graph: Graph,
    node_type: str = Query(..., description="Node label, e.g. Table"),
    identifier: str = Query(..., description="Node identifier value"),
    depth: int = Query(default=3, ge=1, le=6),
    confidence_threshold: float = Query(default=0.5, ge=0.0, le=1.0),
) -> TraversalResult:
    return get_blast_radius(graph, node_type, identifier, depth, confidence_threshold)


@router.get("/dependencies")
async def dependencies(
    graph: Graph,
    node_type: str = Query(..., description="Node label, e.g. Service"),
    identifier: str = Query(..., description="Node identifier value"),
    depth: int = Query(default=3, ge=1, le=6),
    confidence_threshold: float = Query(default=0.5, ge=0.0, le=1.0),
) -> TraversalResult:
    return get_dependencies(graph, node_type, identifier, depth, confidence_threshold)
