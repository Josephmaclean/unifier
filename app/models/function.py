from __future__ import annotations

from falkordb_orm import indexed, node


@node("Function")
class FunctionNode:
    id: int | None = None
    name: str = indexed()
    file: str
    line_start: int
    line_end: int
    signature: str | None = None
