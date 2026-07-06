from __future__ import annotations

from falkordb_orm import indexed, node


@node("Table")
class TableNode:
    id: int | None = None
    name: str = indexed()
    schema: str = "public"
    database_identifier: str = indexed()
