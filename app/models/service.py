from typing import List

from falkordb_orm import indexed, node, relationship

from app.models.file_node import FileNode


@node("Service")
class ServiceNode:
    id: int | None = None
    url: str = indexed()
    name: str = indexed()
    language: str
    healthcheck: str | None = None
    files: List[FileNode] = relationship("HAS_FILE", direction="OUTGOING")
