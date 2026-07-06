from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class EdgeType(StrEnum):
    CALLS = "calls"
    USES = "uses"
    QUERIES = "queries"
    PROVISIONS = "provisions"
    DEPENDS_ON = "depends_on"
    HAS_FILE = "has_file"
    HAS_FUNCTION = "has_function"
    DEFINES_CLASS = "defines_class"
    DEFINES_FUNCTION = "defines_function"


class EdgeSource(StrEnum):
    CATALOG = "catalog"
    TREE_SITTER = "tree-sitter"
    LOCKFILE = "lockfile"
    TERRAFORM = "terraform"
    PULUMI = "pulumi"
    OTEL = "otel"
    LLM = "llm"


class BaseEdge(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    from_id: int
    to_id: int
    edge_type: EdgeType
    source: EdgeSource
    confidence: float = Field(ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
