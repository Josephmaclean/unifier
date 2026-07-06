from __future__ import annotations

from pydantic import BaseModel, HttpUrl, model_validator


class HealthcheckConfig(BaseModel):
    endpoint: HttpUrl


class CodebaseRepo(BaseModel):
    url: str


class InfrastructureRepo(BaseModel):
    url: str


class RepositoryConfig(BaseModel):
    codebase: CodebaseRepo
    infrastructure: InfrastructureRepo | None = None


class KubernetesRuntime(BaseModel):
    namespace: str
    deployment: str


class RuntimeConfig(BaseModel):
    kubernetes: KubernetesRuntime | None = None


class ResourceDeclaration(BaseModel):
    type: str
    identifier: str
    owns: list[str] = []


class IdentifierTags(BaseModel):
    model_config = {"extra": "allow"}


class IdentifierConfig(BaseModel):
    tags: IdentifierTags = IdentifierTags()


class CatalogSchema(BaseModel):
    name: str
    team: str
    tier: str = "standard"
    language: str
    healthcheck: HealthcheckConfig | None = None
    repository: RepositoryConfig
    runtime: RuntimeConfig | None = None
    resources: list[ResourceDeclaration] = []
    identifiers: IdentifierConfig = IdentifierConfig()

    @model_validator(mode="after")
    def required_fields_present(self) -> "CatalogSchema":
        missing = [
            f for f in ("name", "team", "language") if not getattr(self, f, None)
        ]
        if missing:
            raise ValueError(f"catalog.yaml missing required fields: {missing}")
        return self
