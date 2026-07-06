from __future__ import annotations

from pathlib import Path
from typing import Optional, TypeVar

import falkordb
from falkordb_orm import Repository

from app.ingestion.code.adapters.base import ParsedFile
from app.ingestion.code.adapters.python import PythonAdapter
from app.ingestion.code.embedder import CodeEmbedder
from app.ingestion.code.walker import walk_repo
from app.models.class_node import ClassNode
from app.models.function import FunctionNode
from app.models.module_node import ModuleNode
from app.models.service import ServiceNode

_T = TypeVar("_T")

# The ORM's MERGE matches on a stored `id` property, but CREATE never writes it
# (it only returns id(n) as an internal FalkorDB id). We must persist it immediately
# after every CREATE so subsequent MERGEs can locate the correct node.
_PERSIST_ID = "MATCH (n) WHERE id(n) = $nid SET n.id = $nid"


class CodeIndexer:
    """Parse a git repository and persist its structure into FalkorDB."""

    def __init__(
        self, graph: falkordb.Graph, embedder: Optional[CodeEmbedder] = None
    ) -> None:
        self._graph = graph
        self._service_repo: Repository[ServiceNode] = Repository(graph, ServiceNode)
        self._module_repo: Repository[ModuleNode] = Repository(graph, ModuleNode)
        self._function_repo: Repository[FunctionNode] = Repository(graph, FunctionNode)
        self._class_repo: Repository[ClassNode] = Repository(graph, ClassNode)
        self._adapters = [PythonAdapter()]
        self._embedder = embedder

    def _create(self, repo: Repository[_T], entity: _T) -> _T:
        """CREATE a node and immediately persist its id as a property."""
        saved: _T = repo.save(entity)
        node_id = getattr(saved, "id", None)
        if node_id is not None:
            self._graph.query(_PERSIST_ID, {"nid": node_id})
        return saved

    def _upsert_service(self, service: ServiceNode) -> None:
        """Upsert service by URL (its natural key) and clear stale linked nodes."""
        existing: list[ServiceNode] = self._service_repo.find_by_url(service.url)
        if existing:
            service.id = existing[0].id
        self._service_repo.save(service)
        if not existing:
            self._graph.query(_PERSIST_ID, {"nid": service.id})
        # Deepest level first to respect edge constraints.
        self._graph.query(
            "MATCH (:Service {url: $url})-[:HAS_FILE]->(:Module)"
            "-[:DEFINES_CLASS]->(:Class)-[:HAS_FUNCTION]->(m:Function) DETACH DELETE m",
            {"url": service.url},
        )
        self._graph.query(
            "MATCH (:Service {url: $url})-[:HAS_FILE]->(:Module)"
            "-[:DEFINES_CLASS|DEFINES_FUNCTION]->(n) DETACH DELETE n",
            {"url": service.url},
        )
        self._graph.query(
            "MATCH (:Service {url: $url})-[:HAS_FILE]->(m:Module) DETACH DELETE m",
            {"url": service.url},
        )

    def _parse_repo(self, repo_root: Path) -> dict[str, tuple[str, ParsedFile]]:
        parsed_by_path: dict[str, tuple[str, ParsedFile]] = {}
        for adapter in self._adapters:
            ext = next(iter(adapter.extensions()))
            for abs_path in walk_repo(repo_root, adapter.extensions()):
                rel_path = str(abs_path.relative_to(repo_root))
                parsed_by_path[rel_path] = (ext, adapter.parse(abs_path, repo_root))
        return parsed_by_path

    def _create_classes(
        self, parsed_by_path: dict[str, tuple[str, ParsedFile]]
    ) -> tuple[
        dict[str, ClassNode], list[ClassNode], dict[str, list[ClassNode]], list[str]
    ]:
        class_map: dict[str, ClassNode] = {}
        all_classes: list[ClassNode] = []
        file_classes: dict[str, list[ClassNode]] = {}
        class_sources: list[str] = []
        for rel_path, (_, pf) in parsed_by_path.items():
            for pc in pf.classes:
                cn = ClassNode(
                    name=pc.name,
                    file=pc.file,
                    line_start=pc.line_start,
                    line_end=pc.line_end,
                )  # type: ignore[call-arg]
                self._create(self._class_repo, cn)
                class_map[pc.name] = cn
                all_classes.append(cn)
                file_classes.setdefault(rel_path, []).append(cn)
                class_sources.append(pc.source_code)
        return class_map, all_classes, file_classes, class_sources

    def _create_functions(
        self, parsed_by_path: dict[str, tuple[str, ParsedFile]]
    ) -> tuple[
        dict[str, FunctionNode],
        list[FunctionNode],
        dict[str, list[FunctionNode]],
        dict[str, list[FunctionNode]],
        list[str],
    ]:
        func_map: dict[str, FunctionNode] = {}
        all_functions: list[FunctionNode] = []
        class_methods: dict[str, list[FunctionNode]] = {}
        file_standalone_fns: dict[str, list[FunctionNode]] = {}
        fn_sources: list[str] = []
        for rel_path, (_, pf) in parsed_by_path.items():
            for fn_data in pf.functions:
                fn = FunctionNode(  # type: ignore[call-arg]
                    name=fn_data.name,
                    file=fn_data.file,
                    line_start=fn_data.line_start,
                    line_end=fn_data.line_end,
                    signature=fn_data.signature,
                    class_name=fn_data.class_name or None,
                )
                self._create(self._function_repo, fn)
                func_map[fn_data.qualified_name] = fn
                all_functions.append(fn)
                fn_sources.append(fn_data.source_code)
                if fn_data.class_name:
                    class_methods.setdefault(fn_data.class_name, []).append(fn)
                else:
                    file_standalone_fns.setdefault(rel_path, []).append(fn)
        return func_map, all_functions, class_methods, file_standalone_fns, fn_sources

    def _link_methods(
        self,
        class_map: dict[str, ClassNode],
        class_methods: dict[str, list[FunctionNode]],
    ) -> None:
        for class_name, methods in class_methods.items():
            parent_cn = class_map.get(class_name)
            if parent_cn is not None:
                parent_cn.functions = methods
                self._class_repo.save(parent_cn)

    def _create_modules(
        self,
        parsed_by_path: dict[str, tuple[str, ParsedFile]],
        file_classes: dict[str, list[ClassNode]],
        file_standalone_fns: dict[str, list[FunctionNode]],
    ) -> list[ModuleNode]:
        all_modules: list[ModuleNode] = []
        for rel_path in parsed_by_path:
            language = _language_from_path(rel_path)
            module_node = ModuleNode(  # type: ignore[call-arg]
                name=_module_name(rel_path),
                file_path=rel_path,
                language=language,
            )
            module_node.classes = file_classes.get(rel_path, [])
            module_node.functions = file_standalone_fns.get(rel_path, [])
            self._create(self._module_repo, module_node)
            all_modules.append(module_node)
        return all_modules

    def _create_calls(
        self,
        parsed_by_path: dict[str, tuple[str, ParsedFile]],
        func_map: dict[str, FunctionNode],
        all_functions: list[FunctionNode],
    ) -> None:
        calls_by_fn: dict[str, list[FunctionNode]] = {}
        for _, (_, pf) in parsed_by_path.items():
            for caller_qname, callee_name in pf.calls:
                caller = func_map.get(caller_qname)
                callee = func_map.get(callee_name) or _find_by_name(
                    all_functions, callee_name
                )
                if caller is not None and callee is not None and caller.id != callee.id:
                    calls_by_fn.setdefault(caller_qname, []).append(callee)
        for caller_qname, callees in calls_by_fn.items():
            caller = func_map[caller_qname]
            caller.calls = callees
            self._function_repo.save(caller)

    def index(self, repo_root: Path, service: ServiceNode) -> ServiceNode:
        """Walk *repo_root* and persist all code entities under *service*."""
        self._upsert_service(service)
        parsed_by_path = self._parse_repo(repo_root)
        class_map, all_classes, file_classes, class_sources = self._create_classes(
            parsed_by_path
        )
        func_map, all_functions, class_methods, file_standalone_fns, fn_sources = (
            self._create_functions(parsed_by_path)
        )
        self._link_methods(class_map, class_methods)
        all_modules = self._create_modules(
            parsed_by_path, file_classes, file_standalone_fns
        )
        self._create_calls(parsed_by_path, func_map, all_functions)
        if self._embedder is not None:
            _embed_functions(
                all_functions, fn_sources, self._embedder, self._function_repo
            )
            _embed_classes(all_classes, class_sources, self._embedder, self._class_repo)
        service.files = all_modules
        self._service_repo.save(service)
        return service


def _language_from_path(path: str) -> str:
    ext = Path(path).suffix
    return {".py": "python", ".ts": "typescript", ".js": "javascript"}.get(
        ext, "unknown"
    )


def _module_name(rel_path: str) -> str:
    """Convert a relative file path to a dotted module name."""
    p = Path(rel_path)
    parts = list(p.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else p.stem


def _embed_functions(
    functions: list[FunctionNode],
    sources: list[str],
    embedder: CodeEmbedder,
    repo: Repository[FunctionNode],
) -> None:
    if not functions:
        return
    texts = [
        src or f"function {fn.name} in {fn.file}: {fn.signature or ''}"
        for fn, src in zip(functions, sources)
    ]
    vectors = embedder.embed(texts)
    for fn, vec in zip(functions, vectors):
        fn.embedding = vec
        repo.save(fn)


def _embed_classes(
    classes: list[ClassNode],
    sources: list[str],
    embedder: CodeEmbedder,
    repo: Repository[ClassNode],
) -> None:
    if not classes:
        return
    texts = [
        src or f"class {cn.name} in {cn.file}" for cn, src in zip(classes, sources)
    ]
    vectors = embedder.embed(texts)
    for cn, vec in zip(classes, vectors):
        cn.embedding = vec
        repo.save(cn)


def _find_by_name(
    functions: list[FunctionNode], callee_name: str
) -> FunctionNode | None:
    simple = callee_name.split(".")[-1]
    return next((f for f in functions if f.name == simple), None)
