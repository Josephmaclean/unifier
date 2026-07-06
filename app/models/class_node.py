from __future__ import annotations

from typing import List

from falkordb_orm import indexed, node, relationship

from app.models.function import FunctionNode


@node("Class")
class ClassNode:
    id: int | None = None
    name: str = indexed()
    file: str
    line_start: int
    line_end: int
    embedding: list[float] | None = None
    functions: List[FunctionNode] = relationship("HAS_FUNCTION", direction="OUTGOING")
