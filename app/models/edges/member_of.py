from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class MemberOfEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.MEMBER_OF
    source: EdgeSource = EdgeSource.TREE_SITTER
    confidence: float = 1.0
