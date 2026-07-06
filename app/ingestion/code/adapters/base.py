from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable


@dataclass
class ParsedFunction:  # pylint: disable=too-many-instance-attributes
    name: str
    qualified_name: str
    file: str
    line_start: int
    line_end: int
    signature: str
    source_code: str = ""
    class_name: str | None = None


@dataclass
class ParsedClass:
    name: str
    file: str
    line_start: int
    line_end: int
    source_code: str = ""


SDKCallType = Literal["boto3", "sqlalchemy", "psycopg", "http"]


@dataclass
class SDKCall:
    caller_qname: str
    call_type: SDKCallType
    identifier: str
    file: str
    line: int
    confidence: float = 1.0


@dataclass
class ParsedFile:
    functions: list[ParsedFunction] = field(default_factory=list)
    classes: list[ParsedClass] = field(default_factory=list)
    calls: list[tuple[str, str]] = field(default_factory=list)
    imports: list[tuple[str, str]] = field(default_factory=list)
    sdk_calls: list[SDKCall] = field(default_factory=list)


@runtime_checkable
class LanguageAdapter(Protocol):
    def extensions(self) -> frozenset[str]: ...
    def parse(self, path: Path, repo_root: Path) -> ParsedFile: ...
