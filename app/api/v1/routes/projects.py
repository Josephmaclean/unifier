from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import Graph
from app.repository.graph_views import ProjectGraphResult
from app.repository.graph_views import get_project_graph as _get_project_graph
from app.repository.projects import (
    ProjectDetail,
    ProjectSummary,
    get_project,
    list_projects,
)

router = APIRouter(prefix="/projects", tags=["projects"])


class HealthStatus(BaseModel):
    url: str
    status: str  # "healthy" | "degraded" | "unknown"
    status_code: int | None = None


@router.get("", response_model=list[ProjectSummary])
async def get_projects(graph: Graph) -> list[ProjectSummary]:
    return list_projects(graph)


@router.get("/{name}", response_model=ProjectDetail)
async def get_project_detail(name: str, graph: Graph) -> ProjectDetail:
    project = get_project(graph, name)
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project '{name}' not found")
    return project


_VALID_VIEWS = {"overview", "dependencies", "classes", "functions", "infra"}


@router.get("/{name}/graph/{view}", response_model=ProjectGraphResult)
async def get_project_graph_view(
    name: str, view: str, graph: Graph
) -> ProjectGraphResult:
    if view not in _VALID_VIEWS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown view '{view}'. Valid: {sorted(_VALID_VIEWS)}",
        )
    project = get_project(graph, name)
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project '{name}' not found")
    return _get_project_graph(graph, name, view)


@router.get("/{name}/health", response_model=list[HealthStatus])
async def get_project_health(name: str, graph: Graph) -> list[HealthStatus]:
    project = get_project(graph, name)
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project '{name}' not found")

    if not project.healthcheck_url:
        return [HealthStatus(url="", status="unknown")]

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(project.healthcheck_url)
        status = "healthy" if resp.status_code < 400 else "degraded"
        return [
            HealthStatus(
                url=project.healthcheck_url, status=status, status_code=resp.status_code
            )
        ]
    except httpx.RequestError:
        return [HealthStatus(url=project.healthcheck_url, status="degraded")]
