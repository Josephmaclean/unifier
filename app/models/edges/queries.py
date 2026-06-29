from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeType


class QueriesEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.QUERIES
    query_type: str | None = None
