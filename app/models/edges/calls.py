from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeType


class CallsEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.CALLS
    file: str | None = None
    line: int | None = None
