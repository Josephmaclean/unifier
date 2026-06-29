from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeType


class DependsOnEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.DEPENDS_ON
    version_constraint: str | None = None
