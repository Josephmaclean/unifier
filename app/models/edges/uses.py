from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeType


class UsesEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.USES
    call_site: str | None = None
