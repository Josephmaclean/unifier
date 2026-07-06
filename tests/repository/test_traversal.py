from typing import Any
from unittest.mock import MagicMock

from app.repository.traversal import (
    TraversalResult,
    get_blast_radius,
    get_dependencies,
)


def _make_graph(rows: list[Any]) -> MagicMock:
    g = MagicMock()
    result = MagicMock()
    result.result_set = rows
    g.query.return_value = result
    return g


def _make_row(label: str, name: str, edge_type: str = "calls") -> list[Any]:
    node = MagicMock()
    node.properties = {"name": name}
    edge_meta = [
        {
            "type": edge_type,
            "source": "static",
            "confidence": 1.0,
            "evidence": "test evidence",
            "timestamp": "2026-07-06T00:00:00",
        }
    ]
    return [node, None, [label], edge_meta]


def test_get_blast_radius_returns_traversal_result() -> None:
    graph = _make_graph([_make_row("Function", "create_order", "queries")])
    result = get_blast_radius(graph, "Table", "orders")
    assert isinstance(result, TraversalResult)
    assert result.query_node == {"type": "Table", "identifier": "orders"}
    assert len(result.results) == 1
    assert result.results[0].node_type == "Function"
    assert result.results[0].identifier == "create_order"


def test_get_dependencies_returns_traversal_result() -> None:
    graph = _make_graph([_make_row("Library", "requests", "depends_on")])
    result = get_dependencies(graph, "Service", "my-svc")
    assert isinstance(result, TraversalResult)
    assert result.results[0].node_type == "Library"


def test_empty_result_set() -> None:
    graph = _make_graph([])
    result = get_blast_radius(graph, "Table", "nonexistent")
    assert not result.results
    assert result.total_nodes_traversed == 0


def test_edge_metadata_propagated() -> None:
    graph = _make_graph([_make_row("Function", "foo", "calls")])
    result = get_blast_radius(graph, "Function", "bar")
    edge = result.results[0].path[0]
    assert edge.edge_type == "calls"
    assert edge.source == "static"
    assert edge.confidence == 1.0
    assert edge.evidence == "test evidence"


def test_traversal_uses_correct_cypher_depth() -> None:
    graph = _make_graph([])
    get_blast_radius(graph, "Table", "orders", depth=5)
    cypher = graph.query.call_args.args[0]
    assert "1..5" in cypher


def test_blast_radius_uses_incoming_pattern() -> None:
    graph = _make_graph([])
    get_blast_radius(graph, "Table", "orders")
    cypher = graph.query.call_args.args[0]
    assert "relationships(path)" in cypher and "->(n:Table" in cypher


def test_dependencies_uses_outgoing_pattern() -> None:
    graph = _make_graph([])
    get_dependencies(graph, "Service", "my-svc")
    cypher = graph.query.call_args.args[0]
    assert (
        "(n:Service" in cypher
        and "relationships(path)" in cypher
        and "->(dependency)" in cypher
    )
