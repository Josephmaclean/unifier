from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import falkordb
from falkordb_orm import Repository

from app.ingestion.manifest.detector import detect_lockfile
from app.ingestion.manifest.poetry import ParsedLibrary, parse_poetry_lock
from app.ingestion.manifest.requirements import parse_requirements_txt
from app.ingestion.manifest.uv_lock import parse_uv_lock
from app.models.library import LibraryNode
from app.models.service import ServiceNode

_PERSIST_ID = "MATCH (n) WHERE id(n) = $nid SET n.id = $nid"


def ingest_manifest(
    repo_root: Path,
    service: ServiceNode,
    graph: falkordb.Graph,
) -> list[LibraryNode]:
    """
    Detect the lockfile, parse it, and write Library nodes + DEPENDS_ON edges.

    Returns the list of LibraryNodes created/upserted.
    """
    found = detect_lockfile(repo_root)
    if found is None:
        return []

    lockfile_type, lockfile_path = found
    libraries = _parse(lockfile_type, lockfile_path)
    return _persist(libraries, service, graph)


def _parse(lockfile_type: str, path: Path) -> list[ParsedLibrary]:
    if lockfile_type == "poetry.lock":
        return parse_poetry_lock(path)
    if lockfile_type == "uv.lock":
        return parse_uv_lock(path)
    if lockfile_type == "requirements.txt":
        return parse_requirements_txt(path)
    return []


def _persist(
    libraries: list[ParsedLibrary],
    service: ServiceNode,
    graph: falkordb.Graph,
) -> list[LibraryNode]:
    lib_repo: Repository[LibraryNode] = Repository(graph, LibraryNode)
    name_to_node: dict[str, LibraryNode] = {}

    # First pass: create/upsert all Library nodes
    for lib in libraries:
        node = LibraryNode(  # type: ignore[call-arg]
            name=lib.name,
            version=lib.version,
            ecosystem=lib.ecosystem,
        )
        existing: list[LibraryNode] = lib_repo.find_by_name(lib.name)
        if existing:
            node.id = existing[0].id
        lib_repo.save(node)
        if not existing:
            graph.query(_PERSIST_ID, {"nid": node.id})
        name_to_node[lib.name] = node

    # Second pass: write edges
    ts = datetime.now(timezone.utc).isoformat()
    for lib in libraries:
        if lib.is_direct and service.name:
            graph.query(
                "MATCH (s:Service {name: $sname}), (l:Library {name: $lname}) "
                "MERGE (s)-[e:DEPENDS_ON]->(l) "
                "SET e.source = 'static', e.confidence = 1.0, "
                "    e.evidence = 'direct dependency in lockfile', "
                "    e.timestamp = $ts",
                {"sname": service.name, "lname": lib.name, "ts": ts},
            )
        for dep_name in lib.depends_on:
            if dep_name in name_to_node:
                graph.query(
                    "MATCH (a:Library {name: $aname}), (b:Library {name: $bname}) "
                    "MERGE (a)-[e:DEPENDS_ON]->(b) "
                    "SET e.source = 'static', e.confidence = 1.0, "
                    "    e.evidence = 'transitive dependency in lockfile', "
                    "    e.timestamp = $ts",
                    {"aname": lib.name, "bname": dep_name, "ts": ts},
                )

    return list(name_to_node.values())
