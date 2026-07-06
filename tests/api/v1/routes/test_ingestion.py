from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.db import get_graph
from app.main import app
from app.models.service import ServiceNode

_REPO_URL = "https://github.com/org/unifier"


def _base_payload(tmp_path: Path, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "repo_path": str(tmp_path),
        "repo_url": _REPO_URL,
        "service_name": "unifier",
        "language": "python",
    }
    payload.update(overrides)
    return payload


def _mock_file(functions_count: int = 1, classes_count: int = 1) -> MagicMock:
    f = MagicMock()
    f.functions = [MagicMock() for _ in range(functions_count)]
    f.classes = [MagicMock() for _ in range(classes_count)]
    return f


def _saved_service(files_count: int = 2) -> MagicMock:
    svc = MagicMock(spec=ServiceNode)
    svc.id = 42
    svc.url = _REPO_URL
    svc.files = [_mock_file() for _ in range(files_count)]
    return svc


def _client() -> TestClient:
    mock_graph = MagicMock()
    app.dependency_overrides[get_graph] = lambda: mock_graph
    return TestClient(app)


def test_index_repo_success(tmp_path: Path) -> None:
    client = _client()
    mock_indexer = MagicMock()
    mock_indexer.index.return_value = _saved_service(files_count=2)

    with (
        patch("app.api.v1.routes.ingestion.CodeIndexer", return_value=mock_indexer),
        patch("app.api.v1.routes.ingestion.CodeEmbedder"),
    ):
        response = client.post("/api/v1/ingestion/index", json=_base_payload(tmp_path))

    app.dependency_overrides.clear()
    assert response.status_code == 201
    body = response.json()
    assert body["service_id"] == 42
    assert body["repo_url"] == _REPO_URL
    assert body["files_indexed"] == 2
    assert body["embeddings_generated"] is True


def test_index_repo_invalid_path(tmp_path: Path) -> None:
    client = _client()
    response = client.post(
        "/api/v1/ingestion/index",
        json=_base_payload(tmp_path, repo_path="/nonexistent/path/that/does/not/exist"),
    )
    app.dependency_overrides.clear()
    assert response.status_code == 422


def test_index_repo_without_embedder(tmp_path: Path) -> None:
    client = _client()
    mock_indexer = MagicMock()
    mock_indexer.index.return_value = _saved_service(files_count=1)

    with (
        patch("app.api.v1.routes.ingestion.CodeIndexer", return_value=mock_indexer),
        patch("app.api.v1.routes.ingestion.settings") as mock_settings,
    ):
        mock_settings.models.code_embedding = None
        response = client.post("/api/v1/ingestion/index", json=_base_payload(tmp_path))

    app.dependency_overrides.clear()
    assert response.status_code == 201
    assert response.json()["embeddings_generated"] is False
