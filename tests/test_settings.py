import pytest
from pydantic import SecretStr, ValidationError

from app.settings import (
    DefaultModelConfig,
    EmbeddingModelConfig,
    ModelsConfig,
    Settings,
)


def test_default_code_embedding_model() -> None:
    cfg = EmbeddingModelConfig()
    assert cfg.provider == "openai"
    assert cfg.model == "text-embedding-3-small"
    assert cfg.dimensions == 1536
    assert cfg.batch_size == 512
    assert cfg.api_key is None
    assert cfg.url is None


def test_embedding_batch_size_bounds() -> None:
    with pytest.raises(ValidationError):
        EmbeddingModelConfig(batch_size=0)

    with pytest.raises(ValidationError):
        EmbeddingModelConfig(batch_size=2049)


def test_models_config_uses_default_when_purpose_not_set() -> None:
    cfg = ModelsConfig(default=DefaultModelConfig(model="text-embedding-3-large"))
    assert cfg.code_embedding is not None
    assert cfg.code_embedding.model == "text-embedding-3-large"
    assert cfg.code_embedding.provider == "openai"


def test_models_config_purpose_overrides_default() -> None:
    cfg = ModelsConfig(
        default=DefaultModelConfig(model="text-embedding-3-large"),
        code_embedding=EmbeddingModelConfig(model="text-embedding-ada-002"),
    )
    assert cfg.code_embedding is not None
    assert cfg.code_embedding.model == "text-embedding-ada-002"


def test_models_config_defaults_to_small_embedding() -> None:
    cfg = ModelsConfig()
    assert isinstance(cfg.code_embedding, EmbeddingModelConfig)
    assert cfg.code_embedding.model == "text-embedding-3-small"


def test_settings_env_override_purpose(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELS__CODE_EMBEDDING__MODEL", "text-embedding-3-large")
    monkeypatch.setenv("MODELS__CODE_EMBEDDING__DIMENSIONS", "3072")

    s = Settings()
    assert s.models.code_embedding is not None
    assert s.models.code_embedding.model == "text-embedding-3-large"
    assert s.models.code_embedding.dimensions == 3072


def test_settings_env_override_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELS__DEFAULT__MODEL", "text-embedding-3-large")

    s = Settings()
    # code_embedding not set → falls back to default
    assert s.models.code_embedding is not None
    assert s.models.code_embedding.model == "text-embedding-3-large"


def test_api_key_cascades_from_default() -> None:
    cfg = ModelsConfig(default=DefaultModelConfig(api_key=SecretStr("sk-test")))
    assert cfg.code_embedding is not None
    assert cfg.code_embedding.api_key is not None
    assert cfg.code_embedding.api_key.get_secret_value() == "sk-test"


def test_api_key_purpose_overrides_default() -> None:
    cfg = ModelsConfig(
        default=DefaultModelConfig(api_key=SecretStr("sk-default")),
        code_embedding=EmbeddingModelConfig(api_key=SecretStr("sk-code")),
    )
    assert cfg.code_embedding is not None
    assert cfg.code_embedding.api_key is not None
    assert cfg.code_embedding.api_key.get_secret_value() == "sk-code"


def test_url_cascades_from_default() -> None:
    cfg = ModelsConfig(default=DefaultModelConfig(url="https://my-proxy.internal/v1"))
    assert cfg.code_embedding is not None
    assert cfg.code_embedding.url == "https://my-proxy.internal/v1"


def test_api_key_not_exposed_in_repr() -> None:
    cfg = EmbeddingModelConfig(api_key=SecretStr("sk-secret"))
    assert "sk-secret" not in repr(cfg)
    assert "sk-secret" not in str(cfg)
