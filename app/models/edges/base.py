from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class EdgeType(StrEnum):
    # Spec-canonical edge types
    CALLS = "calls"
    IMPORTS = "imports"
    CONTAINS = "contains"
    DEFINED_IN = "defined_in"
    DEPENDS_ON = "depends_on"
    QUERIES = "queries"
    USES = "uses"
    PROVISIONS = "provisions"
    OWNS = "owns"
    HAS_COLUMN = "has_column"
    FOREIGN_KEY = "foreign_key"
    INVOKES = "invokes"
    AFFECTS = "affects"
    # Internal structural edges (ORM-managed, not exposed via MCP)
    HAS_FILE = "has_file"
    HAS_FUNCTION = "has_function"
    DEFINES_CLASS = "defines_class"
    DEFINES_FUNCTION = "defines_function"


class EdgeSource(StrEnum):
    # Spec-canonical source values
    DECLARED = "declared"
    IAC = "iac"
    STATIC = "static"
    RUNTIME = "runtime"
    SCANNER = "scanner"
    LLM = "llm"
    # Legacy aliases kept for backward compat
    CATALOG = "catalog"
    TREE_SITTER = "tree-sitter"
    LOCKFILE = "lockfile"
    TERRAFORM = "terraform"
    OTEL = "otel"


class BaseEdge(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    from_id: int
    to_id: int
    edge_type: EdgeType
    source: EdgeSource
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
