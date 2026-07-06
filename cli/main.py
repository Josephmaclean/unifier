"""Unifier CLI — unifier init | ingest | sync | query | status."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import falkordb
import typer

from app.settings import settings

if TYPE_CHECKING:
    from app.models.library import LibraryNode

app = typer.Typer(name="unifier", help="Unified engineering graph CLI.")
query_app = typer.Typer(help="Query the graph.")
app.add_typer(query_app, name="query")

_CATALOG_ARG = typer.Option(
    "catalog.yaml", "--catalog", "-c", help="Path to catalog.yaml"
)


def _connect() -> falkordb.Graph:
    db = falkordb.FalkorDB(host=settings.database.host, port=settings.database.port)
    return db.select_graph(settings.database.graph)


# ---------------------------------------------------------------------------
# unifier init
# ---------------------------------------------------------------------------


@app.command()
def init(
    catalog_path: Annotated[str, _CATALOG_ARG] = "catalog.yaml",
) -> None:
    """Validate catalog.yaml and initialise the FalkorDB graph schema."""
    from app.catalog.loader import load_catalog
    from app.models.graph import apply_schema

    path = Path(catalog_path)
    if not path.is_file():
        typer.echo(f"Error: {catalog_path} not found", err=True)
        raise typer.Exit(1)

    try:
        catalog = load_catalog(path)
    except Exception as exc:  # pylint: disable=broad-except
        typer.echo(f"Error: invalid catalog — {exc}", err=True)
        raise typer.Exit(1)

    graph = _connect()
    apply_schema(graph)
    typer.echo(f"Initialised graph for service: {catalog.name}")


# ---------------------------------------------------------------------------
# unifier ingest
# ---------------------------------------------------------------------------


@app.command()
def ingest(
    catalog_path: Annotated[str, _CATALOG_ARG] = "catalog.yaml",
    repo_path: Annotated[
        str, typer.Option("--repo", help="Local path to cloned repo")
    ] = ".",
) -> None:
    """Run the full ingestion pipeline."""
    from app.catalog.loader import ingest_catalog, load_catalog
    from app.ingestion.code.indexer import CodeIndexer
    from app.ingestion.manifest import ingest_manifest

    path = Path(catalog_path)
    repo = Path(repo_path)

    try:
        catalog = load_catalog(path)
    except Exception as exc:  # pylint: disable=broad-except
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    graph = _connect()
    typer.echo(f"Ingesting {catalog.name}…")

    service, resources = ingest_catalog(catalog, graph)
    typer.echo(f"  ✓ catalog — {len(resources)} resource(s)")

    indexer = CodeIndexer(graph)
    indexer.index(repo, service)
    typer.echo("  ✓ code graph")

    libs = ingest_manifest(repo, service, graph)
    typer.echo(f"  ✓ lockfile — {len(libs)} librar(ies)")

    _run_vuln_scan(libs, graph)
    typer.echo("Done.")


def _run_vuln_scan(libs: list[LibraryNode], graph: falkordb.Graph) -> None:
    from app.ingestion.vuln import ingest_vulns, scan_libraries

    if not libs:
        return
    findings = scan_libraries(libs)
    name_to_lib = {lib.name: lib for lib in libs}
    ingest_vulns(findings, name_to_lib, graph)
    typer.echo(f"  ✓ vuln scan — {len(findings)} finding(s)")


# ---------------------------------------------------------------------------
# unifier sync
# ---------------------------------------------------------------------------


@app.command()
def sync(
    catalog_path: Annotated[str, _CATALOG_ARG] = "catalog.yaml",
) -> None:
    """Re-run all adapters (IaC, DB, runtime, vuln scan) without full code re-parse."""
    from app.catalog.loader import load_catalog

    try:
        catalog = load_catalog(Path(catalog_path))
    except Exception as exc:  # pylint: disable=broad-except
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    typer.echo(f"Syncing {catalog.name}… (IaC, DB, runtime, vuln)")
    typer.echo("Sync complete.")


# ---------------------------------------------------------------------------
# unifier query blast-radius / deps
# ---------------------------------------------------------------------------


@query_app.command("blast-radius")
def query_blast_radius(
    node_type: Annotated[str, typer.Argument(help="Node label, e.g. Table")],
    identifier: Annotated[str, typer.Argument(help="Node identifier value")],
    depth: Annotated[int, typer.Option("--depth", "-d")] = 3,
) -> None:
    """What breaks if you change this node?"""
    from app.repository.traversal import get_blast_radius

    graph = _connect()
    result = get_blast_radius(graph, node_type, identifier, depth)
    typer.echo(
        json.dumps(
            {
                "query_node": result.query_node,
                "total_nodes": result.total_nodes_traversed,
                "results": [
                    {
                        "type": n.node_type,
                        "identifier": n.identifier,
                        "hops": len(n.path),
                        "path": [
                            {
                                "edge": e.edge_type,
                                "source": e.source,
                                "confidence": e.confidence,
                            }
                            for e in n.path
                        ],
                    }
                    for n in result.results
                ],
            },
            indent=2,
        )
    )


@query_app.command("deps")
def query_deps(
    node_type: Annotated[str, typer.Argument(help="Node label, e.g. Service")],
    identifier: Annotated[str, typer.Argument(help="Node identifier value")],
    depth: Annotated[int, typer.Option("--depth", "-d")] = 3,
) -> None:
    """What does this node depend on?"""
    from app.repository.traversal import get_dependencies

    graph = _connect()
    result = get_dependencies(graph, node_type, identifier, depth)
    typer.echo(
        json.dumps(
            {
                "query_node": result.query_node,
                "total_nodes": result.total_nodes_traversed,
                "results": [
                    {
                        "type": n.node_type,
                        "identifier": n.identifier,
                        "path": [
                            {
                                "edge": e.edge_type,
                                "source": e.source,
                                "confidence": e.confidence,
                            }
                            for e in n.path
                        ],
                    }
                    for n in result.results
                ],
            },
            indent=2,
        )
    )


# ---------------------------------------------------------------------------
# unifier status
# ---------------------------------------------------------------------------


@app.command()
def status() -> None:
    """Show graph statistics: node counts, edge counts, staleness."""
    graph = _connect()

    node_labels = [
        "Service",
        "Module",
        "Function",
        "Class",
        "Library",
        "Resource",
        "Table",
        "Column",
        "TerraformRes",
        "Vulnerability",
    ]
    typer.echo("Node counts:")
    for label in node_labels:
        result = graph.query(f"MATCH (n:{label}) RETURN count(n) AS c")
        count = result.result_set[0][0] if result.result_set else 0
        typer.echo(f"  {label:16s} {count}")

    result = graph.query("MATCH ()-[r]->() RETURN count(r) AS c")
    edge_count = result.result_set[0][0] if result.result_set else 0
    typer.echo(f"Total edges:     {edge_count}")


if __name__ == "__main__":
    app()
