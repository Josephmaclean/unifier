from __future__ import annotations

from falkordb_orm import indexed, node


@node("Library")
class LibraryNode:
    id: int | None = None
    name: str = indexed()
    version: str
    ecosystem: str
