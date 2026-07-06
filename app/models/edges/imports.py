from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class ImportsEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.IMPORTS
    source: EdgeSource = EdgeSource.STATIC
    confidence: float = 1.0
