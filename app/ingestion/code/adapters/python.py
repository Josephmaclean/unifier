from __future__ import annotations

import re
from pathlib import Path

import tree_sitter_python as tspython
from tree_sitter import Language, Node, Parser

from app.ingestion.code.adapters.base import (
    ParsedClass,
    ParsedFile,
    ParsedFunction,
    SDKCall,
)

_EXTENSIONS: frozenset[str] = frozenset({".py"})

# Raw SQL pattern to extract table names from string literals
_SQL_TABLE_RE = re.compile(
    r"\b(?:FROM|JOIN|INTO|UPDATE)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
    re.IGNORECASE,
)


class PythonAdapter:
    def __init__(self) -> None:
        self._parser = Parser(Language(tspython.language()))

    def extensions(self) -> frozenset[str]:
        return _EXTENSIONS

    def parse(self, path: Path, repo_root: Path) -> ParsedFile:
        source = path.read_bytes()
        tree = self._parser.parse(source)
        rel = str(path.relative_to(repo_root))
        result = ParsedFile()
        _walk_module(tree.root_node, source, rel, result)
        return result


def _walk_module(node: Node, src: bytes, file: str, out: ParsedFile) -> None:
    for child in node.children:
        if child.type == "function_definition":
            _process_function(child, src, file, out, class_context=None)
        elif child.type == "class_definition":
            _process_class(child, src, file, out)
        elif child.type in ("decorated_definition", "if_statement", "with_statement"):
            _walk_module(child, src, file, out)
        elif child.type == "import_statement":
            _process_import(child, src, file, out)
        elif child.type == "import_from_statement":
            _process_import_from(child, src, file, out)


def _process_class(node: Node, src: bytes, file: str, out: ParsedFile) -> None:
    name_node = node.child_by_field_name("name")
    if name_node is None:
        return
    class_name = _text(name_node, src)
    out.classes.append(
        ParsedClass(
            name=class_name,
            file=file,
            line_start=node.start_point[0] + 1,
            line_end=node.end_point[0] + 1,
            source_code=_text(node, src),
        )
    )
    body = node.child_by_field_name("body")
    if body is None:
        return
    for child in body.children:
        if child.type == "function_definition":
            _process_function(child, src, file, out, class_context=class_name)
        elif child.type == "decorated_definition":
            for inner in child.children:
                if inner.type == "function_definition":
                    _process_function(inner, src, file, out, class_context=class_name)


def _process_function(
    node: Node,
    src: bytes,
    file: str,
    out: ParsedFile,
    class_context: str | None,
) -> None:
    name_node = node.child_by_field_name("name")
    if name_node is None:
        return
    func_name = _text(name_node, src)
    params_node = node.child_by_field_name("parameters")
    ret_node = node.child_by_field_name("return_type")
    sig = _text(params_node, src) if params_node else "()"
    if ret_node:
        sig += f" -> {_text(ret_node, src)}"

    qualified = f"{class_context}.{func_name}" if class_context else func_name
    out.functions.append(
        ParsedFunction(
            name=func_name,
            qualified_name=qualified,
            file=file,
            line_start=node.start_point[0] + 1,
            line_end=node.end_point[0] + 1,
            signature=sig,
            source_code=_text(node, src),
            class_name=class_context,
        )
    )
    body = node.child_by_field_name("body")
    if body is not None:
        _collect_calls(body, src, qualified, out.calls)
        _collect_sdk_calls(body, src, _SDKContext(file, qualified, out))


def _process_import(node: Node, src: bytes, file: str, out: ParsedFile) -> None:
    for child in node.children:
        if child.type == "dotted_name":
            out.imports.append((file, _text(child, src)))


def _process_import_from(node: Node, src: bytes, file: str, out: ParsedFile) -> None:
    module_node = node.child_by_field_name("module_name")
    if module_node is not None:
        out.imports.append((file, _text(module_node, src)))


def _collect_calls(
    node: Node, src: bytes, caller: str, calls: list[tuple[str, str]]
) -> None:
    if node.type == "call":
        func = node.child_by_field_name("function")
        if func is not None:
            calls.append((caller, _text(func, src)))
    for child in node.children:
        _collect_calls(child, src, caller, calls)


class _SDKContext:
    __slots__ = ("file", "caller_qname", "out")

    def __init__(self, file: str, caller_qname: str, out: ParsedFile) -> None:
        self.file = file
        self.caller_qname = caller_qname
        self.out = out


def _collect_sdk_calls(node: Node, src: bytes, ctx: _SDKContext) -> None:
    """Walk the function body AST and emit SDKCall records for known patterns."""
    if node.type == "call":
        call_text = _text(node, src)
        line = node.start_point[0] + 1
        _try_boto3(call_text, ctx.file, ctx.caller_qname, line, ctx.out)
        _try_sqlalchemy(call_text, ctx.file, ctx.caller_qname, line, ctx.out)
        _try_psycopg(call_text, ctx.file, ctx.caller_qname, line, ctx.out)
        _try_http(call_text, ctx.file, ctx.caller_qname, line, ctx.out)
    elif node.type == "string":
        raw = _text(node, src)
        line = node.start_point[0] + 1
        _try_raw_sql(raw, ctx.file, ctx.caller_qname, line, ctx.out)
    for child in node.children:
        _collect_sdk_calls(child, src, ctx)


# ---------------------------------------------------------------------------
# SDK pattern matchers
# ---------------------------------------------------------------------------

_BOTO3_BUCKET_RE = re.compile(r"""Bucket\s*=\s*['"]([^'"]+)['"]""")
_BOTO3_QUEUE_RE = re.compile(r"""QueueUrl\s*=\s*['"]([^'"]+)['"]""")
_BOTO3_CLIENT_RE = re.compile(r"""boto3\.client\(\s*['"]([^'"]+)['"]""")
_BOTO3_RESOURCE_RE = re.compile(r"""boto3\.resource\(\s*['"]([^'"]+)['"]""")

_SQLALCHEMY_TABLE_RE = re.compile(
    r"""(?:session|db)\.(?:query|execute)\s*\(\s*(?:text\s*\(\s*)?['"]"""
    r""".*?(?:FROM|INTO|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)""",
    re.IGNORECASE | re.DOTALL,
)
_ORM_MODEL_RE = re.compile(r"""session\.(?:query|get)\s*\(\s*([A-Z][A-Za-z0-9_]*)""")

_PSYCOPG_RE = re.compile(
    r"(?:cursor|conn|connection)\.execute\s*\(\s*['\"]"
    r"([^'\"]*(?:FROM|INTO|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)[^'\"]*)['\"]",
    re.IGNORECASE,
)

_HTTP_URL_RE = re.compile(
    r"(?:requests|httpx|aiohttp\.ClientSession)"
    r"""\s*\.\s*(?:get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]"""
)


def _try_boto3(text: str, file: str, caller: str, line: int, out: ParsedFile) -> None:
    client_m = _BOTO3_CLIENT_RE.search(text) or _BOTO3_RESOURCE_RE.search(text)
    service_type = client_m.group(1) if client_m else None
    bucket_m = _BOTO3_BUCKET_RE.search(text)
    queue_m = _BOTO3_QUEUE_RE.search(text)
    identifier = (
        bucket_m.group(1) if bucket_m else (queue_m.group(1) if queue_m else None)
    )
    if service_type and identifier:
        out.sdk_calls.append(
            SDKCall(
                caller_qname=caller,
                call_type="boto3",
                identifier=identifier,
                file=file,
                line=line,
                confidence=1.0,
            )
        )


def _try_sqlalchemy(
    text: str, file: str, caller: str, line: int, out: ParsedFile
) -> None:
    for m in _SQLALCHEMY_TABLE_RE.finditer(text):
        out.sdk_calls.append(
            SDKCall(
                caller_qname=caller,
                call_type="sqlalchemy",
                identifier=m.group(1).lower(),
                file=file,
                line=line,
                confidence=1.0,
            )
        )
    for m in _ORM_MODEL_RE.finditer(text):
        out.sdk_calls.append(
            SDKCall(
                caller_qname=caller,
                call_type="sqlalchemy",
                identifier=m.group(1),
                file=file,
                line=line,
                confidence=0.8,
            )
        )


def _try_psycopg(text: str, file: str, caller: str, line: int, out: ParsedFile) -> None:
    for m in _PSYCOPG_RE.finditer(text):
        out.sdk_calls.append(
            SDKCall(
                caller_qname=caller,
                call_type="psycopg",
                identifier=m.group(2).lower(),
                file=file,
                line=line,
                confidence=0.7,
            )
        )


def _try_http(text: str, file: str, caller: str, line: int, out: ParsedFile) -> None:
    for m in _HTTP_URL_RE.finditer(text):
        out.sdk_calls.append(
            SDKCall(
                caller_qname=caller,
                call_type="http",
                identifier=m.group(1),
                file=file,
                line=line,
                confidence=0.6,
            )
        )


def _try_raw_sql(text: str, file: str, caller: str, line: int, out: ParsedFile) -> None:
    for m in _SQL_TABLE_RE.finditer(text):
        out.sdk_calls.append(
            SDKCall(
                caller_qname=caller,
                call_type="sqlalchemy",
                identifier=m.group(1).lower(),
                file=file,
                line=line,
                confidence=0.7,
            )
        )


def _text(node: Node, src: bytes) -> str:
    return src[node.start_byte : node.end_byte].decode("utf-8", errors="replace")
