from dataclasses import dataclass

from fastapi import APIRouter, Query

from app.db import Graph
from app.repository.traversal import TraversalResult, get_blast_radius, get_dependencies

router = APIRouter(prefix="/graph", tags=["graph"])


@dataclass
class CallerInfo:
    name: str
    file: str
    line_start: int
    class_name: str | None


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


@router.get("/callers", response_model=list[CallerInfo])
async def get_callers(
    graph: Graph,
    identifier: str = Query(..., description="Function name"),
    file: str = Query(..., description="Relative file path"),
    limit: int = Query(default=10, ge=1, le=50),
) -> list[CallerInfo]:
    result = graph.query(
        "MATCH (caller:Function)-[:CALLS]->(f:Function {name: $name, file: $file}) "
        "RETURN caller.name, caller.file, caller.line_start, caller.class_name "
        "LIMIT $limit",
        {"name": identifier, "file": file, "limit": limit},
    )
    return [
        CallerInfo(
            name=str(row[0] or ""),
            file=str(row[1] or ""),
            line_start=int(row[2] or 0),
            class_name=str(row[3]) if row[3] is not None else None,
        )
        for row in result.result_set
    ]
