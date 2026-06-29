from __future__ import annotations

from falkordb_orm import indexed, node


@node("Table")
class TableNode:
    id: int | None = None
    name: str = indexed()
    schema_name: str = "public"
    resource_id: int | None = None
