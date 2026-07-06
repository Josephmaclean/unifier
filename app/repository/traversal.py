from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import falkordb

# Map node types to the property used as the public identifier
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


@dataclass
class EdgeInfo:
    edge_type: str
    source: str
    confidence: float
    evidence: str
    timestamp: str


@dataclass
class TraversalNode:
    node_type: str
    identifier: str
    properties: dict[str, Any]
    path: list[EdgeInfo] = field(default_factory=list)


@dataclass
class TraversalResult:
    query_node: dict[str, str]
    results: list[TraversalNode]
    total_nodes_traversed: int
    edges_below_threshold: int


def get_blast_radius(
    graph: falkordb.Graph,
    node_type: str,
    identifier: str,
    depth: int = 3,
    confidence_threshold: float = 0.5,
) -> TraversalResult:
    """Traverse incoming edges up to *depth* hops — what depends on this node?"""
    id_prop = _IDENTIFIER_PROPS.get(node_type, "name")
    cypher = f"""
MATCH path = (dependent)-[*1..{depth}]->(n:{node_type} {{{id_prop}: $identifier}})
WHERE ALL(rel IN relationships(path) WHERE rel.confidence >= $threshold)
RETURN dependent, relationships(path) AS rels, labels(dependent) AS dep_labels,
       [rel IN relationships(path) | {{
           type: type(rel),
           source: rel.source,
           confidence: rel.confidence,
           evidence: coalesce(rel.evidence, ''),
           timestamp: coalesce(toString(rel.timestamp), '')
       }}] AS edge_meta
LIMIT 200
"""
    return _run_traversal(graph, cypher, node_type, identifier, confidence_threshold)


def get_dependencies(
    graph: falkordb.Graph,
    node_type: str,
    identifier: str,
    depth: int = 3,
    confidence_threshold: float = 0.5,
) -> TraversalResult:
    """Traverse outgoing edges up to *depth* hops — what does this node depend on?"""
    id_prop = _IDENTIFIER_PROPS.get(node_type, "name")
    cypher = f"""
MATCH path = (n:{node_type} {{{id_prop}: $identifier}})-[*1..{depth}]->(dependency)
WHERE ALL(rel IN relationships(path) WHERE rel.confidence >= $threshold)
RETURN dependency, relationships(path) AS rels, labels(dependency) AS dep_labels,
       [rel IN relationships(path) | {{
           type: type(rel),
           source: rel.source,
           confidence: rel.confidence,
           evidence: coalesce(rel.evidence, ''),
           timestamp: coalesce(toString(rel.timestamp), '')
       }}] AS edge_meta
LIMIT 200
"""
    return _run_traversal(graph, cypher, node_type, identifier, confidence_threshold)


def _run_traversal(
    graph: falkordb.Graph,
    cypher: str,
    node_type: str,
    identifier: str,
    confidence_threshold: float,
) -> TraversalResult:
    result = graph.query(
        cypher, {"identifier": identifier, "threshold": confidence_threshold}
    )
    nodes: list[TraversalNode] = []
    below_threshold = 0

    for row in result.result_set:
        node, below = _parse_row(row, confidence_threshold)
        nodes.append(node)
        below_threshold += below

    return TraversalResult(
        query_node={"type": node_type, "identifier": identifier},
        results=nodes,
        total_nodes_traversed=len(nodes),
        edges_below_threshold=below_threshold,
    )


def _parse_row(
    row: list[Any], confidence_threshold: float
) -> tuple[TraversalNode, int]:
    node_obj, _, dep_labels, edge_meta_list = row
    props: dict[str, Any] = {}
    if hasattr(node_obj, "properties"):
        props = dict(node_obj.properties)
    elif isinstance(node_obj, dict):
        props = node_obj

    label = dep_labels[0] if dep_labels else "Unknown"
    dep_id_prop = _IDENTIFIER_PROPS.get(label, "name")
    dep_identifier = str(props.get(dep_id_prop, ""))

    below = 0
    path: list[EdgeInfo] = []
    for meta in edge_meta_list or []:
        conf = float(meta.get("confidence", 0))
        if conf < confidence_threshold:
            below += 1
        path.append(
            EdgeInfo(
                edge_type=meta.get("type", ""),
                source=meta.get("source", ""),
                confidence=conf,
                evidence=meta.get("evidence", ""),
                timestamp=meta.get("timestamp", ""),
            )
        )
    return (
        TraversalNode(
            node_type=label,
            identifier=dep_identifier,
            properties=props,
            path=path,
        ),
        below,
    )
