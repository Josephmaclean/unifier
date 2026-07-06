from __future__ import annotations

from typing import List

from falkordb_orm import indexed, node, relationship

from app.models.class_node import ClassNode
from app.models.function import FunctionNode


@node("Module")
class ModuleNode:
    id: int | None = None
    name: str = indexed()
    file_path: str = indexed()
    language: str
    classes: List[ClassNode] = relationship("DEFINES_CLASS", direction="OUTGOING")
    functions: List[FunctionNode] = relationship(
        "DEFINES_FUNCTION", direction="OUTGOING"
    )
