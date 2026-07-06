from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class HasFileEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.HAS_FILE
    source: EdgeSource = EdgeSource.TREE_SITTER
    confidence: float = 1.0
