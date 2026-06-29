from __future__ import annotations

from falkordb_orm import indexed, node


@node("Service")
class ServiceNode:
    id: int | None = None
    name: str = indexed()
    team: str
    tier: int
    language: str
    healthcheck: str | None = None
