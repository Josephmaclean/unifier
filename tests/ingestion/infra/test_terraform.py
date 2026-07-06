import json
from pathlib import Path
from unittest.mock import MagicMock, patch


from app.catalog.schema import CatalogSchema
from app.ingestion.infra.terraform import ingest_tfstate, parse_tfstate
from app.models.terraform_res import TerraformResNode

FIXTURES = Path(__file__).parent.parent.parent / "fixtures"


def _make_catalog() -> CatalogSchema:
    return CatalogSchema.model_validate(
        {
            "name": "my-svc",
            "team": "eng",
            "language": "python",
            "repository": {"codebase": {"url": "https://github.com/acme/svc"}},
            "resources": [
                {"type": "s3", "identifier": "my-uploads-bucket"},
            ],
        }
    )


def _make_graph() -> MagicMock:
    g = MagicMock()
    g.query.return_value = MagicMock(result_set=[[1]])
    return g


def test_parse_tfstate_returns_managed_resources() -> None:
    state = json.loads((FIXTURES / "tfstate.json").read_text())
    resources = parse_tfstate(state)
    types = {r.resource_type for r in resources}
    assert "aws_s3_bucket" in types
    assert "aws_sqs_queue" in types


def test_parse_tfstate_skips_data_sources() -> None:
    state = json.loads((FIXTURES / "tfstate.json").read_text())
    resources = parse_tfstate(state)
    assert all(r.resource_type != "aws_iam_policy_document" for r in resources)


def test_ingest_tfstate_creates_tf_nodes(tmp_path: Path) -> None:
    state_path = FIXTURES / "tfstate.json"
    catalog = _make_catalog()
    graph = _make_graph()

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_identifier.return_value = []

    with patch("app.ingestion.infra.terraform.Repository", return_value=mock_repo):
        created = ingest_tfstate(state_path, catalog, graph)

    assert len(created) == 2
    assert all(isinstance(n, TerraformResNode) for n in created)


def test_ingest_tfstate_writes_provisions_edges(tmp_path: Path) -> None:
    state_path = FIXTURES / "tfstate.json"
    catalog = _make_catalog()
    graph = _make_graph()

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_identifier.return_value = []

    with patch("app.ingestion.infra.terraform.Repository", return_value=mock_repo):
        ingest_tfstate(state_path, catalog, graph)

    provisions_calls = [
        c
        for c in graph.query.call_args_list
        if isinstance(c.args[0], str) and "PROVISIONS" in c.args[0]
    ]
    assert len(provisions_calls) == 2
    # Matched resource should have confidence 1.0
    matched = [
        c for c in provisions_calls if c.args[1].get("rid") == "my-uploads-bucket"
    ]
    assert len(matched) == 1
