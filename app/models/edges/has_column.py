from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class HasColumnEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.HAS_COLUMN
    source: EdgeSource = EdgeSource.STATIC
    confidence: float = 1.0
