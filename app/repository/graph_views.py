from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import falkordb

_IDENTIFIER_PROPS: dict[str, str] = {
    "Service": "name",
    "Function": "name",
    "Class": "name",
    "Module": "name",
    "Library": "name",
    "Resource": "identifier",
    "Table": "name",
    "Column": "name",
    "TerraformRes": "resource_name",
    "Vulnerability": "cve_id",
}

_VALID_VIEWS = {"overview", "dependencies", "classes", "functions", "infra"}


@dataclass
class GraphNode:
    id: str
    node_type: str
    identifier: str
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass
class GraphEdge:
    id: str
    source_id: str
    target_id: str
    edge_type: str
    confidence: float = 1.0
    source: str = ""


@dataclass
class ProjectGraphResult:
    view: str
    project: str
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)
    node_count: int = 0
    edge_count: int = 0


def _view_query(view: str) -> str:
    if view == "overview":
        return "MATCH (s:Service {name: $name})-[e]->(n) RETURN s, e, n LIMIT 300"
    if view == "dependencies":
        return (
            "MATCH (s:Service {name: $name})-[sd:DEPENDS_ON]->(l:Library) "
            "RETURN s, sd, l"
        )
    if view == "classes":
        return (
            "MATCH (s:Service {name: $name})-[sf:HAS_FILE]->(m:Module)"
            "-[mc:DEFINES_CLASS]->(c:Class) "
            "OPTIONAL MATCH (c)-[hf:HAS_FUNCTION]->(f:Function) "
            "RETURN s, sf, m, mc, c, hf, f LIMIT 500"
        )
    if view == "functions":
        raise ValueError(
            "functions view uses _get_functions_graph(), not _view_query()"
        )
    if view == "infra":
        return (
            "MATCH (s:Service {name: $name})-[e:OWNS]->(r:Resource) "
            "OPTIONAL MATCH (tf:TerraformRes)-[p:PROVISIONS]->(r) "
            "RETURN s, e, r, tf, p"
        )
    raise ValueError(f"Unknown view: {view!r}. Valid: {sorted(_VALID_VIEWS)}")


def _is_node(obj: Any) -> bool:
    return obj is not None and hasattr(obj, "labels") and hasattr(obj, "properties")


def _is_edge(obj: Any) -> bool:
    return obj is not None and hasattr(obj, "relation") and hasattr(obj, "src_node")


def _collect_nodes(
    rows: list[Any],
) -> tuple[dict[str, GraphNode], dict[int, str]]:
    nodes_seen: dict[str, GraphNode] = {}
    db_id_to_node_id: dict[int, str] = {}
    for row in rows:
        for element in row:
            if not _is_node(element):
                continue
            labels = list(element.labels or [])
            node_type = labels[0] if labels else "Unknown"
            props = dict(element.properties or {})
            id_prop = _IDENTIFIER_PROPS.get(node_type, "name")
            identifier = str(props.get(id_prop, ""))
            node_id = f"{node_type}:{identifier}:{element.id}"
            db_id_to_node_id[element.id] = node_id
            if node_id not in nodes_seen:
                nodes_seen[node_id] = GraphNode(
                    id=node_id,
                    node_type=node_type,
                    identifier=identifier,
                    properties=props,
                )
    return nodes_seen, db_id_to_node_id


def _collect_edges(
    rows: list[Any], db_id_to_node_id: dict[int, str]
) -> dict[str, GraphEdge]:
    edges_seen: dict[str, GraphEdge] = {}
    for row in rows:
        for element in row:
            if not _is_edge(element):
                continue
            src_nid = db_id_to_node_id.get(element.src_node)
            dst_nid = db_id_to_node_id.get(element.dest_node)
            if not src_nid or not dst_nid:
                continue
            edge_id = str(element.id)
            if edge_id not in edges_seen:
                props = dict(element.properties or {})
                edges_seen[edge_id] = GraphEdge(
                    id=edge_id,
                    source_id=src_nid,
                    target_id=dst_nid,
                    edge_type=str(element.relation or ""),
                    confidence=float(props.get("confidence", 1.0)),
                    source=str(props.get("source", "")),
                )
    return edges_seen


_Q_STANDALONE = (
    "MATCH (s:Service {name: $name})-[sf:HAS_FILE]->(m:Module)"
    "-[mf:DEFINES_FUNCTION]->(f:Function) "
    "OPTIONAL MATCH (f)-[fc:CALLS]->(g:Function) "
    "RETURN s, sf, m, mf, f, fc, g LIMIT 200"
)
_Q_METHODS = (
    "MATCH (s:Service {name: $name})-[sf:HAS_FILE]->(m:Module)"
    "-[mc:DEFINES_CLASS]->(c:Class)-[hf:HAS_FUNCTION]->(f:Function) "
    "OPTIONAL MATCH (f)-[fc:CALLS]->(g:Function) "
    "RETURN s, sf, m, mc, c, hf, f, fc, g LIMIT 200"
)


def _get_functions_graph(graph: falkordb.Graph, name: str) -> ProjectGraphResult:
    r1 = graph.query(_Q_STANDALONE, {"name": name})
    r2 = graph.query(_Q_METHODS, {"name": name})
    rows = r1.result_set + r2.result_set
    nodes_seen, db_id_to_node_id = _collect_nodes(rows)
    edges_seen = _collect_edges(rows, db_id_to_node_id)
    nodes = list(nodes_seen.values())
    edges = list(edges_seen.values())
    return ProjectGraphResult(
        view="functions",
        project=name,
        nodes=nodes,
        edges=edges,
        node_count=len(nodes),
        edge_count=len(edges),
    )


def get_project_graph(
    graph: falkordb.Graph, name: str, view: str
) -> ProjectGraphResult:
    if view == "functions":
        return _get_functions_graph(graph, name)
    cypher = _view_query(view)
    result = graph.query(cypher, {"name": name})
    rows = result.result_set

    nodes_seen, db_id_to_node_id = _collect_nodes(rows)
    edges_seen = _collect_edges(rows, db_id_to_node_id)

    nodes = list(nodes_seen.values())
    edges = list(edges_seen.values())
    return ProjectGraphResult(
        view=view,
        project=name,
        nodes=nodes,
        edges=edges,
        node_count=len(nodes),
        edge_count=len(edges),
    )
