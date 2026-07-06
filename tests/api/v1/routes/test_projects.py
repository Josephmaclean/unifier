from __future__ import annotations

from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.db import get_graph
from app.main import app
from app.repository.graph_views import GraphEdge, GraphNode, ProjectGraphResult
from app.repository.projects import (
    ProjectDetail,
    ProjectStats,
    ProjectSummary,
    RepoInfo,
)


def _mock_graph() -> MagicMock:
    return MagicMock()


def _client(graph: MagicMock) -> TestClient:
    app.dependency_overrides[get_graph] = lambda: graph
    return TestClient(app)


def _summary(name: str = "unifier") -> ProjectSummary:
    return ProjectSummary(
        name=name,
        team="platform-eng",
        tier="critical",
        health="unknown",
        healthcheck_url="http://localhost:8000/api/v1/system/health",
        repo_count=1,
        library_count=112,
        vuln_count=1,
    )


def _detail(name: str = "unifier") -> ProjectDetail:
    return ProjectDetail(
        name=name,
        team="platform-eng",
        tier="critical",
        language="python",
        healthcheck_url="http://localhost:8000/api/v1/system/health",
        repositories=[
            RepoInfo(type="backend", url="https://github.com/org/unifier", state=None)
        ],
        resources=[],
        stats=ProjectStats(library_count=112, vuln_count=1),
    )


@pytest.fixture(autouse=True)
def _cleanup() -> Generator[None, None, None]:
    yield
    app.dependency_overrides.clear()


class TestListProjects:
    def test_returns_list(self) -> None:
        graph = _mock_graph()
        with patch(
            "app.api.v1.routes.projects.list_projects", return_value=[_summary()]
        ):
            resp = _client(graph).get("/api/v1/projects")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert data[0]["name"] == "unifier"
        assert data[0]["library_count"] == 112

    def test_empty_when_no_projects(self) -> None:
        graph = _mock_graph()
        with patch("app.api.v1.routes.projects.list_projects", return_value=[]):
            resp = _client(graph).get("/api/v1/projects")
        assert resp.status_code == 200
        assert resp.json() == []


class TestGetProject:
    def test_returns_detail(self) -> None:
        graph = _mock_graph()
        with patch("app.api.v1.routes.projects.get_project", return_value=_detail()):
            resp = _client(graph).get("/api/v1/projects/unifier")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "unifier"
        assert data["stats"]["library_count"] == 112
        assert data["repositories"][0]["type"] == "backend"

    def test_404_when_not_found(self) -> None:
        graph = _mock_graph()
        with patch("app.api.v1.routes.projects.get_project", return_value=None):
            resp = _client(graph).get("/api/v1/projects/missing")
        assert resp.status_code == 404


class TestProjectHealth:
    def test_unknown_when_no_healthcheck(self) -> None:
        graph = _mock_graph()
        detail = _detail()
        detail.healthcheck_url = None
        with patch("app.api.v1.routes.projects.get_project", return_value=detail):
            resp = _client(graph).get("/api/v1/projects/unifier/health")
        assert resp.status_code == 200
        assert resp.json()[0]["status"] == "unknown"

    def test_healthy_on_200(self) -> None:
        graph = _mock_graph()
        mock_resp = MagicMock()
        mock_resp.status_code = 200

        async def _mock_get(*_a: object, **_kw: object) -> MagicMock:
            return mock_resp

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = _mock_get

        with (
            patch("app.api.v1.routes.projects.get_project", return_value=_detail()),
            patch(
                "app.api.v1.routes.projects.httpx.AsyncClient", return_value=mock_client
            ),
        ):
            resp = _client(graph).get("/api/v1/projects/unifier/health")
        assert resp.status_code == 200
        assert resp.json()[0]["status"] == "healthy"

    def test_404_when_project_missing(self) -> None:
        graph = _mock_graph()
        with patch("app.api.v1.routes.projects.get_project", return_value=None):
            resp = _client(graph).get("/api/v1/projects/missing/health")
        assert resp.status_code == 404


def _pg(view: str = "classes") -> ProjectGraphResult:
    return ProjectGraphResult(
        view=view,
        project="unifier",
        nodes=[
            GraphNode(
                id="Service:unifier:1", node_type="Service", identifier="unifier"
            ),
            GraphNode(id="Class:Loader:2", node_type="Class", identifier="Loader"),
        ],
        edges=[
            GraphEdge(
                id="10",
                source_id="Service:unifier:1",
                target_id="Class:Loader:2",
                edge_type="DEFINES_CLASS",
            )
        ],
        node_count=2,
        edge_count=1,
    )


class TestProjectGraphView:
    def test_returns_graph_result(self) -> None:
        graph = _mock_graph()
        with (
            patch("app.api.v1.routes.projects.get_project", return_value=_detail()),
            patch("app.api.v1.routes.projects._get_project_graph", return_value=_pg()),
        ):
            resp = _client(graph).get("/api/v1/projects/unifier/graph/classes")
        assert resp.status_code == 200
        data = resp.json()
        assert data["view"] == "classes"
        assert data["node_count"] == 2
        assert data["edge_count"] == 1

    def test_invalid_view_returns_400(self) -> None:
        graph = _mock_graph()
        with patch("app.api.v1.routes.projects.get_project", return_value=_detail()):
            resp = _client(graph).get("/api/v1/projects/unifier/graph/unknown")
        assert resp.status_code == 400

    def test_404_when_project_missing(self) -> None:
        graph = _mock_graph()
        with patch("app.api.v1.routes.projects.get_project", return_value=None):
            resp = _client(graph).get("/api/v1/projects/missing/graph/classes")
        assert resp.status_code == 404
