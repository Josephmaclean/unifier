from typing import Any
from unittest.mock import MagicMock, patch

from app.catalog.schema import CatalogSchema
from app.ingestion.database.postgres import _PersistCtx, _persist
from app.models.service import ServiceNode


def _make_catalog(owns: list[str] | None = None) -> CatalogSchema:
    data = {
        "name": "my-svc",
        "team": "eng",
        "language": "python",
        "repository": {"codebase": {"url": "https://github.com/acme/svc"}},
        "resources": [
            {
                "type": "postgres",
                "identifier": "my-db",
                "owns": owns or [],
            }
        ],
    }
    return CatalogSchema.model_validate(data)


def _make_service() -> ServiceNode:
    svc = ServiceNode(
        url="https://github.com/acme/svc", name="my-svc", language="python"
    )  # type: ignore[call-arg]
    svc.id = 1
    return svc


def _make_graph() -> MagicMock:
    g = MagicMock()
    g.query.return_value = MagicMock(result_set=[[1]])
    return g


def _make_ctx(graph: MagicMock, owns: list[str] | None = None) -> _PersistCtx:
    return _PersistCtx(
        db_identifier="my-db",
        catalog=_make_catalog(owns=owns),
        service=_make_service(),
        graph=graph,
    )


def test_persist_creates_table_nodes() -> None:
    rows = [
        {
            "table_name": "orders",
            "column_name": "id",
            "data_type": "integer",
            "nullable": False,
        },
        {
            "table_name": "orders",
            "column_name": "total",
            "data_type": "numeric",
            "nullable": True,
        },
    ]
    graph = _make_graph()
    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_name.return_value = []

    class FakeRow(dict[str, Any]):
        def __getitem__(self, k: str) -> Any:
            return super().__getitem__(k)

    fake_rows = [FakeRow(r) for r in rows]
    ctx = _make_ctx(graph)

    with patch("app.ingestion.database.postgres.Repository", return_value=mock_repo):
        result = _persist(fake_rows, [], ctx)

    assert len(result.tables) == 1
    assert len(result.columns) == 2


def test_persist_writes_has_column_edges() -> None:
    rows = [
        {
            "table_name": "users",
            "column_name": "id",
            "data_type": "integer",
            "nullable": False,
        },
    ]
    graph = _make_graph()
    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_name.return_value = []

    class FakeRow(dict[str, Any]):
        def __getitem__(self, k: str) -> Any:
            return super().__getitem__(k)

    ctx = _make_ctx(graph)

    with patch("app.ingestion.database.postgres.Repository", return_value=mock_repo):
        _persist([FakeRow(rows[0])], [], ctx)

    has_col_calls = [
        c
        for c in graph.query.call_args_list
        if isinstance(c.args[0], str) and "HAS_COLUMN" in c.args[0]
    ]
    assert len(has_col_calls) == 1


def test_persist_writes_owns_edge_for_declared_tables() -> None:
    rows = [
        {
            "table_name": "orders",
            "column_name": "id",
            "data_type": "integer",
            "nullable": False,
        },
    ]
    graph = _make_graph()
    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_name.return_value = []

    class FakeRow(dict[str, Any]):
        def __getitem__(self, k: str) -> Any:
            return super().__getitem__(k)

    ctx = _make_ctx(graph, owns=["orders"])

    with patch("app.ingestion.database.postgres.Repository", return_value=mock_repo):
        _persist([FakeRow(rows[0])], [], ctx)

    owns_calls = [
        c
        for c in graph.query.call_args_list
        if isinstance(c.args[0], str) and "OWNS" in c.args[0]
    ]
    assert any("orders" in str(c.args[1]) for c in owns_calls)
