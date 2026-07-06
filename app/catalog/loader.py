from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import falkordb
import yaml
from falkordb_orm import Repository

from app.catalog.schema import CatalogSchema
from app.models.resource import ResourceNode, ResourceType
from app.models.service import ServiceNode

_PERSIST_ID = "MATCH (n) WHERE id(n) = $nid SET n.id = $nid"


def load_catalog(path: Path) -> CatalogSchema:
    """Parse and validate a catalog.yaml file. Raises ValueError on invalid input."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return CatalogSchema.model_validate(raw)


def ingest_catalog(
    catalog: CatalogSchema,
    graph: falkordb.Graph,
) -> tuple[ServiceNode, list[ResourceNode]]:
    """
    Persist a catalog into the graph.

    Creates:
      - One Service node
      - One Resource node per entry in catalog.resources
      - OWNS edges from Service to each owned Table/Resource (written as raw Cypher
        because the ORM relationship decorator only binds at class-definition time)

    All edges are tagged source=declared, confidence=1.0.
    """
    service_repo: Repository[ServiceNode] = Repository(graph, ServiceNode)
    resource_repo: Repository[ResourceNode] = Repository(graph, ResourceNode)

    # Upsert service
    service = ServiceNode(  # type: ignore[call-arg]
        url=catalog.codebase_url,
        name=catalog.name,
        language=catalog.language,
        team=catalog.team,
        tier=catalog.tier,
        healthcheck=str(catalog.healthcheck.endpoint) if catalog.healthcheck else None,
    )
    existing_services: list[ServiceNode] = service_repo.find_by_name(catalog.name)
    if existing_services:
        service.id = existing_services[0].id
    service_repo.save(service)
    if not existing_services:
        graph.query(_PERSIST_ID, {"nid": service.id})

    # Create Resource nodes
    resource_nodes: list[ResourceNode] = []
    for decl in catalog.resources:
        resource = ResourceNode(  # type: ignore[call-arg]
            name=decl.identifier,
            identifier=decl.identifier,
            type=_normalise_resource_type(decl.type),
        )
        existing_resources: list[ResourceNode] = resource_repo.find_by_identifier(
            decl.identifier
        )
        if existing_resources:
            resource.id = existing_resources[0].id
        resource_repo.save(resource)
        if not existing_resources:
            graph.query(_PERSIST_ID, {"nid": resource.id})
        resource_nodes.append(resource)

        # OWNS edge: Service → Resource
        graph.query(
            "MATCH (s:Service {name: $sname}), (r:Resource {identifier: $rid}) "
            "MERGE (s)-[e:OWNS]->(r) "
            "SET e.source = 'declared', e.confidence = 1.0, "
            "    e.evidence = 'declared in catalog.yaml', "
            "    e.timestamp = $ts",
            {
                "sname": catalog.name,
                "rid": decl.identifier,
                "ts": datetime.now(timezone.utc).isoformat(),
            },
        )

    return service, resource_nodes


def _normalise_resource_type(raw: str) -> str:
    """Map catalog type strings to ResourceType enum values where possible."""
    mapping = {t.value: t.value for t in ResourceType}
    return mapping.get(raw.lower(), raw.lower())
