from typing import List

from falkordb_orm import indexed, node, relationship

from app.models.module_node import ModuleNode


@node("Service")
class ServiceNode:
    id: int | None = None
    url: str = indexed()
    name: str = indexed()
    language: str
    team: str = ""
    tier: str = "standard"
    healthcheck: str | None = None
    files: List[ModuleNode] = relationship("HAS_FILE", direction="OUTGOING")
