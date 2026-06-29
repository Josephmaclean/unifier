from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeType


class ProvisionsEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.PROVISIONS
