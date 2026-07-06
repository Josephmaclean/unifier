from __future__ import annotations

from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.db import get_graph
from app.main import app


def _mock_graph() -> MagicMock:
    return MagicMock()


def _client(graph: MagicMock) -> TestClient:
    app.dependency_overrides[get_graph] = lambda: graph
    return TestClient(app)


@pytest.fixture(autouse=True)
def _cleanup() -> Generator[None, None, None]:
    yield
    app.dependency_overrides.clear()


def _make_query_result(rows: list[list[object]]) -> MagicMock:
    r = MagicMock()
    r.result_set = rows
    return r


class TestGetCallers:
    def test_returns_callers(self) -> None:
        graph = _mock_graph()
        graph.query.return_value = _make_query_result(
            [["process_request", "app/routes.py", 42, "Handler"]]
        )
        resp = _client(graph).get(
            "/api/v1/graph/callers?identifier=do_work&file=app/worker.py"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["name"] == "process_request"
        assert data[0]["file"] == "app/routes.py"
        assert data[0]["line_start"] == 42
        assert data[0]["class_name"] == "Handler"

    def test_returns_empty_list_when_no_callers(self) -> None:
        graph = _mock_graph()
        graph.query.return_value = _make_query_result([])
        resp = _client(graph).get(
            "/api/v1/graph/callers?identifier=leaf_fn&file=app/utils.py"
        )
        assert resp.status_code == 200
        assert resp.json() == []

    def test_class_name_is_none_for_standalone_caller(self) -> None:
        graph = _mock_graph()
        graph.query.return_value = _make_query_result(
            [["standalone", "app/tasks.py", 10, None]]
        )
        resp = _client(graph).get(
            "/api/v1/graph/callers?identifier=helper&file=app/helpers.py"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data[0]["class_name"] is None

    def test_missing_identifier_returns_422(self) -> None:
        graph = _mock_graph()
        resp = _client(graph).get("/api/v1/graph/callers?file=app/utils.py")
        assert resp.status_code == 422

    def test_missing_file_returns_422(self) -> None:
        graph = _mock_graph()
        resp = _client(graph).get("/api/v1/graph/callers?identifier=do_work")
        assert resp.status_code == 422

    def test_query_includes_both_name_and_file(self) -> None:
        graph = _mock_graph()
        graph.query.return_value = _make_query_result([])
        _client(graph).get("/api/v1/graph/callers?identifier=my_fn&file=app/module.py")
        call_args = graph.query.call_args
        cypher = call_args[0][0]
        params = call_args[0][1]
        assert "name" in params and params["name"] == "my_fn"
        assert "file" in params and params["file"] == "app/module.py"
        assert ":CALLS" in cypher
