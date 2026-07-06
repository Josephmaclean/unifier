from __future__ import annotations

from typing import List

from falkordb_orm import indexed, node, relationship

from app.models.class_node import ClassNode
from app.models.function import FunctionNode


@node("File")
class FileNode:
    id: int | None = None
    path: str = indexed()
    language: str
    classes: List[ClassNode] = relationship("DEFINES_CLASS", direction="OUTGOING")
    functions: List[FunctionNode] = relationship(
        "DEFINES_FUNCTION", direction="OUTGOING"
    )
