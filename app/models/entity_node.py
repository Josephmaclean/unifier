from __future__ import annotations

from falkordb_orm import indexed, node


@node("Entity")
class EntityNode:
    id: int | None = None
    name: str = indexed()
    namespace: str | None = (
        None  # schema (SQL), database (Mongo), index (Elasticsearch)
    )
    resource_id: int | None = None
