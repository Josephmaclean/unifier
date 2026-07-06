from typing import Any

import pytest
from pydantic import ValidationError

from app.catalog.schema import CatalogSchema


def _minimal_legacy() -> dict[str, Any]:
    return {
        "name": "my-svc",
        "team": "platform",
        "language": "python",
        "repository": {"codebase": {"url": "https://github.com/acme/svc"}},
    }


def _minimal_new() -> dict[str, Any]:
    return {
        "name": "my-svc",
        "team": "platform",
        "language": "python",
        "repositories": [{"type": "backend", "url": "https://github.com/acme/svc"}],
    }


# ---------------------------------------------------------------------------
# Legacy format (backward compat)
# ---------------------------------------------------------------------------


def test_legacy_catalog_parses() -> None:
    catalog = CatalogSchema.model_validate(_minimal_legacy())
    assert catalog.name == "my-svc"
    assert catalog.codebase_url == "https://github.com/acme/svc"
    assert len(catalog.all_repos) == 1
    assert catalog.all_repos[0].type == "backend"


def test_legacy_with_infra_normalises() -> None:
    data = _minimal_legacy()
    data["repository"]["infrastructure"] = {"url": "https://github.com/acme/infra"}
    catalog = CatalogSchema.model_validate(data)
    types = [r.type for r in catalog.all_repos]
    assert "backend" in types
    assert "infrastructure" in types
    assert catalog.infra_url is not None
    assert "infra" in catalog.infra_url


# ---------------------------------------------------------------------------
# New format
# ---------------------------------------------------------------------------


def test_new_format_parses() -> None:
    catalog = CatalogSchema.model_validate(_minimal_new())
    assert catalog.name == "my-svc"
    assert catalog.all_repos[0].type == "backend"
    assert catalog.codebase_url == "https://github.com/acme/svc"


def test_new_format_multi_repo() -> None:
    data = _minimal_new()
    data["repositories"] = [
        {"type": "backend", "url": "https://github.com/acme/svc"},
        {"type": "frontend", "url": "https://github.com/acme/svc-ui"},
        {
            "type": "infrastructure",
            "url": "https://github.com/acme/svc-tf",
            "state": "s3://my-bucket/svc.tfstate",
        },
    ]
    catalog = CatalogSchema.model_validate(data)
    assert len(catalog.all_repos) == 3
    infra = next(r for r in catalog.all_repos if r.type == "infrastructure")
    assert infra.state == "s3://my-bucket/svc.tfstate"


def test_new_format_wins_over_legacy() -> None:
    data = _minimal_legacy()
    data["repositories"] = [{"type": "frontend", "url": "https://github.com/acme/ui"}]
    catalog = CatalogSchema.model_validate(data)
    assert catalog.all_repos[0].type == "frontend"


# ---------------------------------------------------------------------------
# Validation errors
# ---------------------------------------------------------------------------


def test_missing_name_raises() -> None:
    data = _minimal_new()
    del data["name"]
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_missing_team_raises() -> None:
    data = _minimal_new()
    del data["team"]
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_missing_language_raises() -> None:
    data = _minimal_new()
    del data["language"]
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_no_repos_raises() -> None:
    data: dict[str, Any] = {"name": "x", "team": "y", "language": "python"}
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_resources_parsed() -> None:
    data = _minimal_new()
    data["resources"] = [
        {"type": "postgres", "identifier": "my-db", "owns": ["orders"]},
        {"type": "s3", "identifier": "my-bucket"},
    ]
    catalog = CatalogSchema.model_validate(data)
    assert len(catalog.resources) == 2
    assert catalog.resources[0].owns == ["orders"]
    assert catalog.resources[1].owns == []


def test_identifiers_tags_parsed() -> None:
    data = _minimal_new()
    data["identifiers"] = {"tags": {"k8s-label": "app=svc", "aws-tag": "Service=svc"}}
    catalog = CatalogSchema.model_validate(data)
    extra = catalog.identifiers.tags.model_extra or {}
    assert extra["k8s-label"] == "app=svc"


def test_healthcheck_endpoint_required_when_present() -> None:
    data = _minimal_new()
    data["healthcheck"] = {"endpoint": "not-a-url"}
    with pytest.raises(ValidationError):
        CatalogSchema.model_validate(data)


def test_tier_defaults_to_standard() -> None:
    catalog = CatalogSchema.model_validate(_minimal_new())
    assert catalog.tier == "standard"
