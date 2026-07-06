from __future__ import annotations

from pydantic import AnyUrl, BaseModel


class IndexRequest(BaseModel):
    repo_path: str
    repo_url: AnyUrl
    service_name: str
    language: str = "python"
    healthcheck: str | None = None


class IndexResponse(BaseModel):
    service_id: int
    repo_url: str
    files_indexed: int
    functions_indexed: int
    classes_indexed: int
    embeddings_generated: bool
