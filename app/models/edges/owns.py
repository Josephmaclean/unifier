from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class OwnsEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.OWNS
    source: EdgeSource = EdgeSource.DECLARED
    confidence: float = 1.0
