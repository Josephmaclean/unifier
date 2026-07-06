from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class ForeignKeyEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.FOREIGN_KEY
    source: EdgeSource = EdgeSource.STATIC
    confidence: float = 1.0
    constraint_name: str | None = None
