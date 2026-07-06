from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, HttpUrl, model_validator


class HealthcheckConfig(BaseModel):
    endpoint: HttpUrl


RepoType = Literal[
    "backend", "frontend", "infrastructure", "data-pipeline", "mobile", "library"
]


class RepoEntry(BaseModel):
    type: RepoType
    url: str
    state: str | None = None  # tfstate path or s3:// URI — infrastructure repos only


# Legacy single-repo forms (kept for backward compat)
class CodebaseRepo(BaseModel):
    url: str


class InfrastructureRepo(BaseModel):
    url: str


class RepositoryConfig(BaseModel):
    # New form
    repositories: list[RepoEntry] | None = None
    # Legacy form
    codebase: CodebaseRepo | None = None
    infrastructure: InfrastructureRepo | None = None

    @model_validator(mode="after")
    def normalise(self) -> "RepositoryConfig":
        """Convert legacy codebase/infrastructure keys to the repositories list."""
        if self.repositories is not None:
            return self
        repos: list[RepoEntry] = []
        if self.codebase:
            repos.append(RepoEntry(type="backend", url=self.codebase.url))
        if self.infrastructure:
            repos.append(RepoEntry(type="infrastructure", url=self.infrastructure.url))
        if not repos:
            raise ValueError("catalog.yaml must define at least one repository")
        self.repositories = repos
        return self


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
    repository: RepositoryConfig | None = None  # legacy top-level key
    repositories: list[RepoEntry] | None = None  # new top-level key
    runtime: RuntimeConfig | None = None
    resources: list[ResourceDeclaration] = []
    identifiers: IdentifierConfig = IdentifierConfig()

    @model_validator(mode="after")
    def resolve_repos(self) -> "CatalogSchema":
        missing = [
            f for f in ("name", "team", "language") if not getattr(self, f, None)
        ]
        if missing:
            raise ValueError(f"catalog.yaml missing required fields: {missing}")

        # Normalise: top-level repositories wins; else delegate to repository block
        if self.repositories is not None:
            return self
        if self.repository is not None:
            self.repositories = self.repository.repositories
            return self
        raise ValueError("catalog.yaml must define 'repositories' or 'repository'")

    @property
    def all_repos(self) -> list[RepoEntry]:
        return self.repositories or []

    @property
    def codebase_url(self) -> str:
        """First backend repo URL — used by legacy ingesters."""
        for r in self.all_repos:
            if r.type == "backend":
                return r.url
        return self.all_repos[0].url if self.all_repos else ""

    @property
    def infra_url(self) -> str | None:
        """First infrastructure repo URL — used by terraform ingester."""
        for r in self.all_repos:
            if r.type == "infrastructure":
                return r.url
        return None
