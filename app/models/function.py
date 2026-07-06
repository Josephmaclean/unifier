from typing import List

from falkordb_orm import indexed, node, relationship


@node("Function")
class FunctionNode:
    id: int | None = None
    name: str = indexed()
    file: str
    line_start: int
    line_end: int
    signature: str | None = None
    class_name: str | None = None
    embedding: list[float] | None = None
    calls: List["FunctionNode"] = relationship("CALLS", direction="OUTGOING")
