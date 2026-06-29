from __future__ import annotations

from falkordb_orm import indexed, node


@node("Class")
class ClassNode:
    id: int | None = None
    name: str = indexed()
    file: str
    line_start: int
