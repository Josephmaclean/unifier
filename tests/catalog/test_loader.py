from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from app.catalog.loader import ingest_catalog, load_catalog
from app.catalog.schema import CatalogSchema
from app.models.resource import ResourceNode
from app.models.service import ServiceNode


# ---------------------------------------------------------------------------
# load_catalog
# ---------------------------------------------------------------------------


def test_load_catalog_parses_yaml(tmp_path: Path) -> None:
    yaml_text = """
name: svc
team: eng
language: python
repository:
  codebase:
    url: https://github.com/acme/svc
"""
    (tmp_path / "catalog.yaml").write_text(yaml_text, encoding="utf-8")
    catalog = load_catalog(tmp_path / "catalog.yaml")
    assert catalog.name == "svc"
    assert catalog.language == "python"


def test_load_catalog_invalid_yaml_raises(tmp_path: Path) -> None:
    (tmp_path / "catalog.yaml").write_text("name: svc\n", encoding="utf-8")
    with pytest.raises(Exception):
        load_catalog(tmp_path / "catalog.yaml")


# ---------------------------------------------------------------------------
# ingest_catalog
# ---------------------------------------------------------------------------


def _make_catalog(resources: list[dict[str, Any]] | None = None) -> CatalogSchema:
    data: dict[str, Any] = {
        "name": "my-svc",
        "team": "platform",
        "language": "python",
        "repository": {"codebase": {"url": "https://github.com/acme/svc"}},
    }
    if resources:
        data["resources"] = resources
    return CatalogSchema.model_validate(data)


def _make_graph() -> MagicMock:
    g = MagicMock()
    g.query.return_value = MagicMock(result_set=[[1]])
    return g


def _auto_save_repo() -> MagicMock:
    counter = {"n": 0}

    def _save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    repo = MagicMock()
    repo.save.side_effect = _save
    repo.find_by_name.return_value = []
    repo.find_by_identifier.return_value = []
    return repo


def test_ingest_catalog_creates_service() -> None:
    catalog = _make_catalog()
    graph = _make_graph()

    saved_service: list[ServiceNode] = []

    def fake_repo_cls(_g: object, model_cls: object) -> MagicMock:
        repo = _auto_save_repo()
        if model_cls is ServiceNode:
            original_save = repo.save.side_effect

            def capture(entity: object) -> object:
                result = original_save(entity)
                if isinstance(entity, ServiceNode):
                    saved_service.append(entity)
                return result

            repo.save.side_effect = capture
        return repo

    with patch("app.catalog.loader.Repository", side_effect=fake_repo_cls):
        service, resources = ingest_catalog(catalog, graph)

    assert service.name == "my-svc"
    assert service.language == "python"
    assert not resources


def test_ingest_catalog_creates_resources() -> None:
    catalog = _make_catalog(
        resources=[
            {"type": "postgres", "identifier": "my-db"},
            {"type": "s3", "identifier": "my-bucket"},
        ]
    )
    graph = _make_graph()

    saved_resources: list[ResourceNode] = []

    def fake_repo_cls(_g: object, model_cls: object) -> MagicMock:
        repo = _auto_save_repo()
        if model_cls is ResourceNode:
            original_save = repo.save.side_effect

            def capture(entity: object) -> object:
                result = original_save(entity)
                if isinstance(entity, ResourceNode):
                    saved_resources.append(entity)
                return result

            repo.save.side_effect = capture
        return repo

    with patch("app.catalog.loader.Repository", side_effect=fake_repo_cls):
        _, resources = ingest_catalog(catalog, graph)

    assert len(resources) == 2
    identifiers = {r.identifier for r in resources}
    assert identifiers == {"my-db", "my-bucket"}


def test_ingest_catalog_writes_owns_edges() -> None:
    catalog = _make_catalog(
        resources=[{"type": "postgres", "identifier": "my-db", "owns": ["orders"]}]
    )
    graph = _make_graph()

    def fake_repo_cls(_g: object, _model_cls: object) -> MagicMock:
        return _auto_save_repo()

    with patch("app.catalog.loader.Repository", side_effect=fake_repo_cls):
        ingest_catalog(catalog, graph)

    # graph.query is called for: _PERSIST_ID (service), _PERSIST_ID (resource), OWNS edge
    owns_calls = [
        c
        for c in graph.query.call_args_list
        if isinstance(c.args[0], str) and "MERGE (s)-[e:OWNS]->(r)" in c.args[0]
    ]
    assert len(owns_calls) == 1
    params = owns_calls[0].args[1]
    assert params["sname"] == "my-svc"
    assert params["rid"] == "my-db"
