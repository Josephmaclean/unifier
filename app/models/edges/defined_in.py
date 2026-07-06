from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class DefinedInEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.DEFINED_IN
    source: EdgeSource = EdgeSource.STATIC
    confidence: float = 1.0
