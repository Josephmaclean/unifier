from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass
class NodePair:
    node_a_id: int
    node_a_label: str
    node_a_props: dict[str, Any]
    node_b_id: int
    node_b_label: str
    node_b_props: dict[str, Any]


@dataclass
class MergeOp:
    keep_id: int
    merge_id: int
    confidence: float
    evidence: str


def resolve_deterministic(
    pairs: list[NodePair],
    catalog_tags: dict[str, str],
    naming_patterns: list[str] | None = None,
) -> tuple[list[MergeOp], list[NodePair]]:
    """
    Pass 1: deterministic resolution.

    Returns (merge_ops, unresolved_pairs).
    """
    merge_ops: list[MergeOp] = []
    unresolved: list[NodePair] = []

    for pair in pairs:
        result = _try_exact_tag_match(pair, catalog_tags)
        if result:
            merge_ops.append(result)
            continue

        result = _try_naming_convention(pair, naming_patterns or _DEFAULT_PATTERNS)
        if result:
            merge_ops.append(result)
            continue

        result = _try_shared_identifier(pair)
        if result:
            merge_ops.append(result)
            continue

        unresolved.append(pair)

    return merge_ops, unresolved


def _try_exact_tag_match(pair: NodePair, tags: dict[str, str]) -> MergeOp | None:
    name_a = pair.node_a_props.get("name", "")
    name_b = pair.node_b_props.get("name", "")
    for tag_value in tags.values():
        workload = tag_value.split("=")[-1]
        if (name_a == workload and name_b) or (name_b == workload and name_a):
            keep, merge = (
                (pair.node_a_id, pair.node_b_id)
                if name_a == workload
                else (pair.node_b_id, pair.node_a_id)
            )
            return MergeOp(
                keep_id=keep,
                merge_id=merge,
                confidence=1.0,
                evidence=f"exact tag match: {tag_value}",
            )
    return None


def _try_naming_convention(pair: NodePair, patterns: list[str]) -> MergeOp | None:
    name_a = pair.node_a_props.get("name", "").lower()
    name_b = pair.node_b_props.get("name", "").lower()
    if not name_a or not name_b:
        return None
    # Apply all patterns to strip common suffixes/prefixes, then compare
    norm_a = _normalise(name_a, patterns)
    norm_b = _normalise(name_b, patterns)
    if norm_a == norm_b and norm_a and norm_a != name_a and norm_b != name_b:
        return MergeOp(
            keep_id=pair.node_a_id,
            merge_id=pair.node_b_id,
            confidence=0.9,
            evidence=f"naming convention match: both normalise to '{norm_a}'",
        )
    return None


def _normalise(name: str, patterns: list[str]) -> str:
    for pattern in patterns:
        name = re.sub(pattern, "", name)
    return name


def _try_shared_identifier(pair: NodePair) -> MergeOp | None:
    id_fields = ("identifier", "arn", "resource_id", "cve_id")
    for field in id_fields:
        val_a = pair.node_a_props.get(field)
        val_b = pair.node_b_props.get(field)
        if val_a and val_b and val_a == val_b:
            return MergeOp(
                keep_id=pair.node_a_id,
                merge_id=pair.node_b_id,
                confidence=1.0,
                evidence=f"shared {field}: {val_a}",
            )
    return None


_DEFAULT_PATTERNS = [
    r"-service$",
    r"-svc$",
    r"-api$",
    r"-worker$",
    r"^svc-",
]
