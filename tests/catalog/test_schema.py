from typing import Any

import pytest
from pydantic import ValidationError

from app.catalog.schema import CatalogSchema


def _minimal() -> dict[str, Any]:
    return {
        "name": "my-svc",
        "team": "platform",
        "language": "python",
        "repository": {"codebase": {"url": "https://github.com/acme/svc"}},
    }


def test_minimal_catalog_parses() -> None:
    catalog = CatalogSchema.model_validate(_minimal())
    assert catalog.name == "my-svc"
    assert catalog.team == "platform"
    assert catalog.language == "python"
    assert catalog.resources == []
    assert catalog.tier == "standard"


def test_missing_name_raises() -> None:
    data = _minimal()
    del data["name"]
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_missing_team_raises() -> None:
    data = _minimal()
    del data["team"]
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_missing_language_raises() -> None:
    data = _minimal()
    del data["language"]
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_missing_repository_codebase_raises() -> None:
    data = _minimal()
    del data["repository"]
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_resources_parsed() -> None:
    data = _minimal()
    data["resources"] = [
        {"type": "postgres", "identifier": "my-db", "owns": ["orders"]},
        {"type": "s3", "identifier": "my-bucket"},
    ]
    catalog = CatalogSchema.model_validate(data)
    assert len(catalog.resources) == 2
    assert catalog.resources[0].owns == ["orders"]
    assert catalog.resources[1].owns == []


def test_optional_infrastructure_repo() -> None:
    data = _minimal()
    data["repository"]["infrastructure"] = {"url": "https://github.com/acme/infra"}
    catalog = CatalogSchema.model_validate(data)
    assert catalog.repository.infrastructure is not None
    assert "infra" in catalog.repository.infrastructure.url


def test_identifiers_tags_parsed() -> None:
    data = _minimal()
    data["identifiers"] = {"tags": {"k8s-label": "app=svc", "aws-tag": "Service=svc"}}
    catalog = CatalogSchema.model_validate(data)
    extra = catalog.identifiers.tags.model_extra or {}
    assert extra["k8s-label"] == "app=svc"


def test_healthcheck_endpoint_required_when_present() -> None:
    data = _minimal()
    data["healthcheck"] = {"endpoint": "not-a-url"}
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)
