from __future__ import annotations

from openai import OpenAI

from app.settings import EmbeddingModelConfig

# Models that support the `dimensions` parameter for output truncation.
_DIMENSIONS_SUPPORTED_PREFIX = "text-embedding-3"


class CodeEmbedder:
    """Calls the configured embedding model to produce code vectors."""

    def __init__(self, config: EmbeddingModelConfig) -> None:
        self._config = config
        self._client = OpenAI(
            api_key=config.api_key.get_secret_value() if config.api_key else None,
            base_url=config.url,
        )
        self._supports_dimensions = config.model.startswith(
            _DIMENSIONS_SUPPORTED_PREFIX
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed *texts* in batches; returns one vector per input, in order."""
        if not texts:
            return []

        results: list[list[float]] = []
        for i in range(0, len(texts), self._config.batch_size):
            batch = texts[i : i + self._config.batch_size]
            if self._supports_dimensions:
                response = self._client.embeddings.create(
                    input=batch,
                    model=self._config.model,
                    dimensions=self._config.dimensions,
                )
            else:
                response = self._client.embeddings.create(
                    input=batch,
                    model=self._config.model,
                )
            # OpenAI returns items sorted by index, but we sort explicitly to be safe.
            ordered = sorted(response.data, key=lambda e: e.index)
            results.extend(item.embedding for item in ordered)

        return results
