from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

import falkordb

from app.catalog.schema import CatalogSchema


@dataclass
class ServiceEdge:
    source_service: str
    target_service: str
    protocol: str
    rate_per_minute: float
    error_rate: float
    last_seen: datetime


@runtime_checkable
class RuntimeAdapter(Protocol):
    def get_service_edges(self) -> list[ServiceEdge]: ...


def ingest_runtime(
    adapter: RuntimeAdapter,
    catalog: CatalogSchema,
    graph: falkordb.Graph,
) -> int:
    """
    Fetch observed service-to-service edges from the adapter and write INVOKES edges.

    Returns the number of edges written.
    """
    edges = adapter.get_service_edges()
    # Build a lookup of all known service names from catalog identifiers
    catalog_names = {catalog.name}
    tag_values: set[str] = set()
    model_extra = catalog.identifiers.tags.model_extra or {}
    for v in model_extra.values():
        tag_values.update(str(v).split("=")[-1:])

    count = 0
    for edge in edges:
        src = _resolve_service(
            edge.source_service, catalog_names | tag_values, catalog.name
        )
        tgt = _resolve_service(
            edge.target_service, catalog_names | tag_values, catalog.name
        )
        graph.query(
            "MERGE (a:Service {name: $src}) "
            "MERGE (b:Service {name: $tgt}) "
            "MERGE (a)-[e:INVOKES]->(b) "
            "SET e.source = 'runtime', e.confidence = 0.9, "
            "    e.protocol = $proto, e.rate_per_minute = $rate, "
            "    e.error_rate = $err, e.timestamp = datetime($ts), "
            "    e.evidence = $evidence",
            {
                "src": src,
                "tgt": tgt,
                "proto": edge.protocol,
                "rate": edge.rate_per_minute,
                "err": edge.error_rate,
                "ts": edge.last_seen.isoformat(),
                "evidence": (
                    f"observed {edge.protocol} traffic"
                    f" at {edge.rate_per_minute:.1f} req/min"
                ),
            },
        )
        count += 1
    return count


def _resolve_service(name: str, known: set[str], _fallback: str) -> str:
    """Return the best-known service name for a raw workload label."""
    if name in known:
        return name
    # Simple heuristic: strip k8s namespace prefix (e.g. "namespace/service" → "service")
    short = name.split("/")[-1]
    return short if short in known else short
