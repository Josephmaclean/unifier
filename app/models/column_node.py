from __future__ import annotations

from falkordb_orm import indexed, node


@node("Column")
class ColumnNode:
    id: int | None = None
    name: str = indexed()
    data_type: str
    nullable: bool = True
    table_name: str
