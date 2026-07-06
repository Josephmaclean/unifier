from __future__ import annotations

from pathlib import Path

import tree_sitter_python as tspython
from tree_sitter import Language, Node, Parser

from app.ingestion.code.adapters.base import ParsedClass, ParsedFile, ParsedFunction

_EXTENSIONS: frozenset[str] = frozenset({".py"})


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


def _collect_calls(
    node: Node, src: bytes, caller: str, calls: list[tuple[str, str]]
) -> None:
    if node.type == "call":
        func = node.child_by_field_name("function")
        if func is not None:
            calls.append((caller, _text(func, src)))
    for child in node.children:
        _collect_calls(child, src, caller, calls)


def _text(node: Node, src: bytes) -> str:
    return src[node.start_byte : node.end_byte].decode("utf-8", errors="replace")
