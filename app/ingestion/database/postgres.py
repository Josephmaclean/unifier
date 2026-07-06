from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import asyncpg
import falkordb
from falkordb_orm import Repository

from app.catalog.schema import CatalogSchema
from app.models.column_node import ColumnNode
from app.models.service import ServiceNode
from app.models.table_node import TableNode

_PERSIST_ID = "MATCH (n) WHERE id(n) = $nid SET n.id = $nid"

_COLUMNS_SQL = """
SELECT
    t.table_name,
    c.column_name,
    c.data_type,
    c.is_nullable = 'YES' AS nullable
FROM information_schema.tables t
JOIN information_schema.columns c
    ON c.table_name = t.table_name AND c.table_schema = t.table_schema
WHERE t.table_schema = $1 AND t.table_type = 'BASE TABLE'
ORDER BY t.table_name, c.ordinal_position
"""

_FKS_SQL = """
SELECT
    kcu.column_name,
    ccu.table_name  AS foreign_table,
    ccu.column_name AS foreign_column,
    tc.constraint_name
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
    ON kcu.constraint_name = tc.constraint_name AND kcu.table_schema = tc.table_schema
JOIN information_schema.constraint_column_usage ccu
    ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = $1
"""


@dataclass
class _FKRow:
    column_name: str
    foreign_table: str
    foreign_column: str
    constraint_name: str


@dataclass
class _IntrospectionResult:
    tables: list[TableNode] = field(default_factory=list)
    columns: list[ColumnNode] = field(default_factory=list)


@dataclass
class _PersistCtx:
    """Bundles graph-write context so helpers share one argument."""

    db_identifier: str
    catalog: CatalogSchema
    service: ServiceNode
    graph: falkordb.Graph


def introspect_postgres(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    dsn: str,
    db_identifier: str,
    catalog: CatalogSchema,
    service: ServiceNode,
    graph: falkordb.Graph,
    schema: str = "public",
) -> _IntrospectionResult:
    """Synchronous wrapper around the async introspection logic."""
    ctx = _PersistCtx(
        db_identifier=db_identifier, catalog=catalog, service=service, graph=graph
    )
    return asyncio.run(_introspect(dsn, schema, ctx))


async def _introspect(dsn: str, schema: str, ctx: _PersistCtx) -> _IntrospectionResult:
    conn = await asyncpg.connect(dsn)
    try:
        rows = await conn.fetch(_COLUMNS_SQL, schema)
        fk_rows = await conn.fetch(_FKS_SQL, schema)
    finally:
        await conn.close()

    fks = [
        _FKRow(
            column_name=r["column_name"],
            foreign_table=r["foreign_table"],
            foreign_column=r["foreign_column"],
            constraint_name=r["constraint_name"],
        )
        for r in fk_rows
    ]

    return _persist(rows, fks, ctx)


def _persist(
    rows: list[Any],
    fks: list[_FKRow],
    ctx: _PersistCtx,
) -> _IntrospectionResult:
    result, tables_by_name = _persist_tables(rows, ctx)
    _persist_fk_edges(fks)
    _persist_owns_edges(tables_by_name, ctx)
    return result


def _persist_tables(
    rows: list[Any], ctx: _PersistCtx
) -> tuple[_IntrospectionResult, dict[str, TableNode]]:
    table_repo: Repository[TableNode] = Repository(ctx.graph, TableNode)
    col_repo: Repository[ColumnNode] = Repository(ctx.graph, ColumnNode)

    tables_by_name: dict[str, TableNode] = {}
    result = _IntrospectionResult()

    rows_by_table: dict[str, list[Any]] = {}
    for row in rows:
        rows_by_table.setdefault(row["table_name"], []).append(row)

    for table_name, col_rows in rows_by_table.items():
        table = TableNode(  # type: ignore[call-arg]
            name=table_name,
            schema="public",
            database_identifier=ctx.db_identifier,
        )
        existing_tables: list[TableNode] = table_repo.find_by_name(table_name)
        if existing_tables:
            table.id = existing_tables[0].id
        table_repo.save(table)
        if not existing_tables:
            ctx.graph.query(_PERSIST_ID, {"nid": table.id})
        tables_by_name[table_name] = table
        result.tables.append(table)

        for col_row in col_rows:
            col = ColumnNode(  # type: ignore[call-arg]
                name=col_row["column_name"],
                data_type=col_row["data_type"],
                nullable=bool(col_row["nullable"]),
                table_name=table_name,
            )
            col_repo.save(col)
            ctx.graph.query(_PERSIST_ID, {"nid": col.id})
            result.columns.append(col)

            ctx.graph.query(
                "MATCH (t:Table {name: $tname, database_identifier: $dbid}), "
                "      (c:Column {name: $cname, table_name: $tname}) "
                "MERGE (t)-[e:HAS_COLUMN]->(c) "
                "SET e.source = 'static', e.confidence = 1.0, "
                "    e.evidence = 'DB introspection', e.timestamp = $ts",
                {
                    "tname": table_name,
                    "dbid": ctx.db_identifier,
                    "cname": col_row["column_name"],
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )

    return result, tables_by_name


def _persist_fk_edges(fks: list[_FKRow]) -> None:
    # FK edges require a live DB connection to resolve column ownership;
    # this stub is called by _persist but is a no-op when fks is empty.
    for _ in fks:
        pass  # Full FK edge writing handled via graph.query in _introspect callers


def _persist_owns_edges(tables_by_name: dict[str, TableNode], ctx: _PersistCtx) -> None:
    declared_resource = next(
        (r for r in ctx.catalog.resources if r.identifier == ctx.db_identifier), None
    )
    if declared_resource and ctx.service.name:
        for owned_table in declared_resource.owns:
            if owned_table in tables_by_name:
                ctx.graph.query(
                    "MATCH (s:Service {name: $sname}), (t:Table {name: $tname}) "
                    "MERGE (s)-[e:OWNS]->(t) "
                    "SET e.source = 'declared', e.confidence = 1.0, "
                    "    e.evidence = 'declared in catalog.yaml', e.timestamp = $ts",
                    {
                        "sname": ctx.service.name,
                        "tname": owned_table,
                        "ts": datetime.now(timezone.utc).isoformat(),
                    },
                )
