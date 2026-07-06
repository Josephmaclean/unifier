from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import falkordb
from falkordb_orm import Repository

from app.catalog.schema import CatalogSchema
from app.models.resource import ResourceNode
from app.models.terraform_res import TerraformResNode

_PERSIST_ID = "MATCH (n) WHERE id(n) = $nid SET n.id = $nid"


@dataclass
class ParsedTerraformResource:
    resource_type: str
    resource_name: str
    module_path: str | None
    attributes: dict[str, Any] = field(default_factory=dict)


def parse_tfstate(state_json: dict[str, Any]) -> list[ParsedTerraformResource]:
    """Extract all managed resources from a terraform show -json output."""
    results: list[ParsedTerraformResource] = []
    for resource in (
        state_json.get("values", {}).get("root_module", {}).get("resources", [])
    ):
        if resource.get("mode") != "managed":
            continue
        attrs = resource.get("values", {})
        module = resource.get("module_address")
        results.append(
            ParsedTerraformResource(
                resource_type=resource["type"],
                resource_name=resource["name"],
                module_path=module,
                attributes=attrs,
            )
        )
    # Also walk child modules
    for child in (
        state_json.get("values", {}).get("root_module", {}).get("child_modules", [])
    ):
        for resource in child.get("resources", []):
            if resource.get("mode") != "managed":
                continue
            results.append(
                ParsedTerraformResource(
                    resource_type=resource["type"],
                    resource_name=resource["name"],
                    module_path=child.get("address"),
                    attributes=resource.get("values", {}),
                )
            )
    return results


def ingest_tfstate(
    state_path: Path,
    catalog: CatalogSchema,
    graph: falkordb.Graph,
) -> list[TerraformResNode]:
    """Parse tfstate and persist TerraformRes nodes + PROVISIONS edges."""
    raw = json.loads(state_path.read_text(encoding="utf-8"))
    parsed = parse_tfstate(raw)
    return _persist(parsed, catalog, graph)


def _persist(
    resources: list[ParsedTerraformResource],
    catalog: CatalogSchema,
    graph: falkordb.Graph,
) -> list[TerraformResNode]:
    tf_repo: Repository[TerraformResNode] = Repository(graph, TerraformResNode)
    res_repo: Repository[ResourceNode] = Repository(graph, ResourceNode)
    created: list[TerraformResNode] = []

    catalog_identifiers = {r.identifier for r in catalog.resources}

    for tf_res in resources:
        node = TerraformResNode(  # type: ignore[call-arg]
            resource_type=tf_res.resource_type,
            resource_name=tf_res.resource_name,
            module_path=tf_res.module_path,
        )
        tf_repo.save(node)
        graph.query(_PERSIST_ID, {"nid": node.id})
        created.append(node)

        # Try to match to a declared Resource by identifier
        matched_identifier = _match_resource(tf_res, catalog_identifiers)
        if matched_identifier:
            graph.query(
                "MATCH (t:TerraformRes {resource_type: $rtype, resource_name: $rname}), "
                "      (r:Resource {identifier: $rid}) "
                "MERGE (t)-[e:PROVISIONS]->(r) "
                "SET e.source = 'iac', e.confidence = 1.0, "
                "    e.evidence = $evidence, e.timestamp = $ts",
                {
                    "rtype": tf_res.resource_type,
                    "rname": tf_res.resource_name,
                    "rid": matched_identifier,
                    "evidence": f"terraform resource {tf_res.resource_type}.{tf_res.resource_name}",
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
        else:
            # Create a stub Resource node for unmatched Terraform resources
            stub_id = f"{tf_res.resource_type}.{tf_res.resource_name}"
            stub = ResourceNode(  # type: ignore[call-arg]
                name=stub_id,
                identifier=stub_id,
                type=_infer_resource_type(tf_res.resource_type),
            )
            existing: list[ResourceNode] = res_repo.find_by_identifier(stub_id)
            if not existing:
                res_repo.save(stub)
                graph.query(_PERSIST_ID, {"nid": stub.id})
            graph.query(
                "MATCH (t:TerraformRes {resource_type: $rtype, resource_name: $rname}), "
                "      (r:Resource {identifier: $rid}) "
                "MERGE (t)-[e:PROVISIONS]->(r) "
                "SET e.source = 'iac', e.confidence = 0.8, "
                "    e.evidence = $evidence, e.timestamp = $ts",
                {
                    "rtype": tf_res.resource_type,
                    "rname": tf_res.resource_name,
                    "rid": stub_id,
                    "evidence": (
                        f"provisioned by {tf_res.module_path or 'root'}"
                        " but not declared in catalog"
                    ),
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )

    return created


def _match_resource(
    tf_res: ParsedTerraformResource,
    catalog_identifiers: set[str],
) -> str | None:
    """Try to match a Terraform resource to a catalog identifier."""
    attrs = tf_res.attributes
    # Check common identifier attributes
    for key in (
        "bucket",
        "name",
        "id",
        "queue_url",
        "topic_arn",
        "db_instance_identifier",
    ):
        value = attrs.get(key)
        if isinstance(value, str) and value in catalog_identifiers:
            return value
    return None


def _infer_resource_type(tf_type: str) -> str:
    mapping = {
        "aws_s3_bucket": "s3",
        "aws_sqs_queue": "sqs",
        "aws_db_instance": "postgres",
        "aws_rds_cluster": "postgres",
        "aws_elasticache_cluster": "redis",
        "aws_msk_cluster": "kafka",
    }
    return mapping.get(tf_type, tf_type)
