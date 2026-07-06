from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class AffectsEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.AFFECTS
    source: EdgeSource = EdgeSource.SCANNER
    confidence: float = 1.0
