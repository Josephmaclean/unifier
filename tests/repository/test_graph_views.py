from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.repository.graph_views import (
    ProjectGraphResult,
    _Q_METHODS,
    _Q_STANDALONE,
    _view_query,
    get_project_graph,
)


def _make_graph(rows: list[list[object]]) -> MagicMock:
    g = MagicMock()
    result = MagicMock()
    result.result_set = rows
    g.query.return_value = result
    return g


def _make_node(db_id: int, labels: list[str], props: dict[str, object]) -> MagicMock:
    n = MagicMock()
    n.id = db_id
    n.labels = labels
    n.properties = props
    del n.relation
    del n.src_node
    return n


def _make_edge(
    db_id: int,
    relation: str,
    src: int,
    dst: int,
    props: dict[str, object] | None = None,
) -> MagicMock:
    e = MagicMock()
    e.id = db_id
    e.relation = relation
    e.src_node = src
    e.dest_node = dst
    e.properties = props or {}
    del e.labels
    return e


class TestViewQuery:
    def test_overview_query_contains_match(self) -> None:
        q = _view_query("overview")
        assert "MATCH" in q and "Service" in q

    def test_classes_query_uses_defines_class(self) -> None:
        q = _view_query("classes")
        assert "DEFINES_CLASS" in q

    def test_functions_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="functions view"):
            _view_query("functions")

    def test_functions_standalone_query_uses_defines_function(self) -> None:
        assert "DEFINES_FUNCTION" in _Q_STANDALONE

    def test_functions_methods_query_uses_has_function(self) -> None:
        assert "HAS_FUNCTION" in _Q_METHODS

    def test_dependencies_query_uses_depends_on(self) -> None:
        q = _view_query("dependencies")
        assert "DEPENDS_ON" in q

    def test_invalid_view_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="Unknown view"):
            _view_query("nonexistent")


class TestGetProjectGraph:
    def test_empty_result_returns_empty_graph(self) -> None:
        graph = _make_graph([])
        result = get_project_graph(graph, "my-svc", "overview")
        assert isinstance(result, ProjectGraphResult)
        assert result.view == "overview"
        assert result.project == "my-svc"
        assert not result.nodes
        assert not result.edges
        assert result.node_count == 0
        assert result.edge_count == 0

    def test_nodes_are_deduplicated(self) -> None:
        svc = _make_node(1, ["Service"], {"name": "my-svc"})
        lib = _make_node(2, ["Library"], {"name": "requests"})
        edge = _make_edge(
            10, "DEPENDS_ON", 1, 2, {"confidence": 1.0, "source": "lockfile"}
        )
        graph = _make_graph([[svc, edge, lib], [svc, edge, lib]])
        result = get_project_graph(graph, "my-svc", "dependencies")
        assert result.node_count == 2
        assert result.edge_count == 1

    def test_edge_links_correct_node_ids(self) -> None:
        svc = _make_node(1, ["Service"], {"name": "my-svc"})
        lib = _make_node(2, ["Library"], {"name": "requests"})
        edge = _make_edge(10, "DEPENDS_ON", 1, 2, {"confidence": 1.0})
        graph = _make_graph([[svc, edge, lib]])
        result = get_project_graph(graph, "my-svc", "dependencies")
        assert result.edge_count == 1
        e = result.edges[0]
        assert "Service" in e.source_id
        assert "Library" in e.target_id

    def test_none_elements_skipped(self) -> None:
        graph = _make_graph([[None, None, None]])
        result = get_project_graph(graph, "my-svc", "classes")
        assert result.node_count == 0
        assert result.edge_count == 0
