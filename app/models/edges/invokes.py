from __future__ import annotations

from app.models.edges.base import BaseEdge, EdgeSource, EdgeType


class InvokesEdge(BaseEdge):
    edge_type: EdgeType = EdgeType.INVOKES
    source: EdgeSource = EdgeSource.RUNTIME
    confidence: float = 0.9
    protocol: str | None = None
    rate_per_minute: float | None = None
    error_rate: float | None = None
