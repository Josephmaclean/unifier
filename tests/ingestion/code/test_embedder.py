from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr

from app.ingestion.code.embedder import CodeEmbedder
from app.settings import EmbeddingModelConfig


def _make_config(**kwargs: object) -> EmbeddingModelConfig:
    kwargs.setdefault("api_key", SecretStr("sk-test"))
    return EmbeddingModelConfig(**kwargs)  # type: ignore[arg-type]


def _mock_response(texts: list[str]) -> MagicMock:
    response = MagicMock()
    response.data = [
        MagicMock(index=i, embedding=[float(i)] * 4) for i in range(len(texts))
    ]
    return response


@pytest.fixture()
def mock_openai() -> Generator[MagicMock, None, None]:
    with patch("app.ingestion.code.embedder.OpenAI") as cls:
        instance = MagicMock()
        cls.return_value = instance
        yield instance


def test_embed_returns_one_vector_per_input(mock_openai: MagicMock) -> None:
    mock_openai.embeddings.create.return_value = _mock_response(["a", "b", "c"])
    embedder = CodeEmbedder(_make_config())
    result = embedder.embed(["a", "b", "c"])
    assert len(result) == 3
    assert all(isinstance(v, list) for v in result)


def test_embed_empty_input_returns_empty(mock_openai: MagicMock) -> None:
    embedder = CodeEmbedder(_make_config())
    result = embedder.embed([])
    assert not result
    mock_openai.embeddings.create.assert_not_called()


def test_embed_passes_dimensions_for_v3_model(mock_openai: MagicMock) -> None:
    mock_openai.embeddings.create.return_value = _mock_response(["x"])
    embedder = CodeEmbedder(
        _make_config(model="text-embedding-3-small", dimensions=512)
    )
    embedder.embed(["x"])
    call_kwargs = mock_openai.embeddings.create.call_args.kwargs
    assert call_kwargs["dimensions"] == 512


def test_embed_omits_dimensions_for_ada_model(mock_openai: MagicMock) -> None:
    mock_openai.embeddings.create.return_value = _mock_response(["x"])
    embedder = CodeEmbedder(_make_config(model="text-embedding-ada-002"))
    embedder.embed(["x"])
    call_kwargs = mock_openai.embeddings.create.call_args.kwargs
    assert "dimensions" not in call_kwargs


def test_embed_batches_by_batch_size(mock_openai: MagicMock) -> None:
    texts = [str(i) for i in range(5)]
    mock_openai.embeddings.create.side_effect = [
        _mock_response(texts[:3]),
        _mock_response(texts[3:]),
    ]
    embedder = CodeEmbedder(_make_config(batch_size=3))
    result = embedder.embed(texts)
    assert mock_openai.embeddings.create.call_count == 2
    assert len(result) == 5


def test_embed_passes_api_key_to_client() -> None:
    with patch("app.ingestion.code.embedder.OpenAI") as cls:
        cls.return_value = MagicMock()
        CodeEmbedder(_make_config(api_key=SecretStr("sk-abc")))
        cls.assert_called_once_with(api_key="sk-abc", base_url=None)


def test_embed_passes_base_url_to_client() -> None:
    with patch("app.ingestion.code.embedder.OpenAI") as cls:
        cls.return_value = MagicMock()
        CodeEmbedder(_make_config(url="https://proxy.example.com/v1"))
        call_kwargs = cls.call_args.kwargs
        assert call_kwargs["base_url"] == "https://proxy.example.com/v1"


def test_embed_results_ordered_by_index(mock_openai: MagicMock) -> None:
    # Return items out of order to verify sorting
    response = MagicMock()
    response.data = [
        MagicMock(index=2, embedding=[2.0]),
        MagicMock(index=0, embedding=[0.0]),
        MagicMock(index=1, embedding=[1.0]),
    ]
    mock_openai.embeddings.create.return_value = response
    embedder = CodeEmbedder(_make_config())
    result = embedder.embed(["a", "b", "c"])
    assert result == [[0.0], [1.0], [2.0]]
