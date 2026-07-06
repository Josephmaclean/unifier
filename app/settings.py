from typing import Literal

from pydantic import BaseModel, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class APIConfig(BaseModel):
    name: str = "unifier"
    debug: bool = False
    host: str = "0.0.0.0"  # nosec B104
    port: int = 8000


class DatabaseConfig(BaseModel):
    host: str = "localhost"
    port: int = 6379
    graph: str = "unifier"


class LoggingConfig(BaseModel):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    format: Literal["json", "text"] = "text"


class DefaultModelConfig(BaseModel):
    """Fallback used when a purpose-specific config is absent."""

    provider: Literal["openai"] = "openai"
    model: str = "text-embedding-3-small"
    api_key: SecretStr | None = None
    url: str | None = None


class EmbeddingModelConfig(BaseModel):
    provider: Literal["openai"] = "openai"
    model: str = "text-embedding-3-small"
    api_key: SecretStr | None = None
    url: str | None = None
    dimensions: int = 1536
    batch_size: int = Field(default=512, ge=1, le=2048)


class ModelsConfig(BaseModel):
    default: DefaultModelConfig = DefaultModelConfig()
    code_embedding: EmbeddingModelConfig | None = None

    @model_validator(mode="after")
    def fill_from_default(self) -> "ModelsConfig":
        """Populate any unset purpose config from the default model."""
        if self.code_embedding is None:
            self.code_embedding = EmbeddingModelConfig(
                provider=self.default.provider,
                model=self.default.model,
                api_key=self.default.api_key,
                url=self.default.url,
            )
        return self


class AnthropicConfig(BaseModel):
    api_key: SecretStr | None = None
    model: str = "claude-sonnet-4-6"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    api: APIConfig = APIConfig()
    database: DatabaseConfig = DatabaseConfig()
    logging: LoggingConfig = LoggingConfig()
    models: ModelsConfig = ModelsConfig()
    anthropic: AnthropicConfig = AnthropicConfig()


settings = Settings()
