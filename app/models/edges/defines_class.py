from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class DefinesClassEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.DEFINES_CLASS
    source: EdgeSource = EdgeSource.TREE_SITTER
    confidence: float = 1.0
