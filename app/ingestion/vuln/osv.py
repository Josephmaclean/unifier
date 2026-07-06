from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import falkordb
import httpx
from falkordb_orm import Repository

from app.models.library import LibraryNode
from app.models.vulnerability import VulnerabilityNode

_OSV_BATCH_URL = "https://api.osv.dev/v1/querybatch"
_PERSIST_ID = "MATCH (n) WHERE id(n) = $nid SET n.id = $nid"


@dataclass
class Finding:
    cve_id: str
    severity: str
    fixed_version: str | None
    published_date: str | None
    library_name: str
    library_version: str


def scan_libraries(libraries: list[LibraryNode]) -> list[Finding]:
    """Query the OSV batch API for vulnerabilities affecting these libraries."""
    if not libraries:
        return []

    queries = [
        {
            "package": {"name": lib.name, "ecosystem": _ecosystem(lib.ecosystem)},
            "version": lib.version,
        }
        for lib in libraries
    ]
    try:
        response = httpx.post(_OSV_BATCH_URL, json={"queries": queries}, timeout=30)
        response.raise_for_status()
    except httpx.HTTPError:
        return []

    results = response.json().get("results", [])
    findings: list[Finding] = []
    for lib, result in zip(libraries, results):
        for vuln in result.get("vulns", []):
            cve_id = _extract_cve_id(vuln)
            severity = _extract_severity(vuln)
            fixed_version = _extract_fixed_version(vuln, lib.name)
            findings.append(
                Finding(
                    cve_id=cve_id,
                    severity=severity,
                    fixed_version=fixed_version,
                    published_date=vuln.get("published"),
                    library_name=lib.name,
                    library_version=lib.version,
                )
            )
    return findings


def ingest_vulns(
    findings: list[Finding],
    name_to_library: dict[str, LibraryNode],
    graph: falkordb.Graph,
) -> list[VulnerabilityNode]:
    """Persist Vulnerability nodes and AFFECTS edges; annotate Library nodes."""
    vuln_repo: Repository[VulnerabilityNode] = Repository(graph, VulnerabilityNode)
    created: list[VulnerabilityNode] = []

    # Group findings by cve_id to avoid duplicate nodes
    seen_cves: dict[str, VulnerabilityNode] = {}

    for finding in findings:
        if finding.cve_id not in seen_cves:
            vuln = VulnerabilityNode(  # type: ignore[call-arg]
                cve_id=finding.cve_id,
                severity=finding.severity,
                fixed_version=finding.fixed_version,
                published_date=finding.published_date,
            )
            existing_vulns: list[VulnerabilityNode] = vuln_repo.find_by_cve_id(
                finding.cve_id
            )
            if existing_vulns:
                vuln.id = existing_vulns[0].id
            vuln_repo.save(vuln)
            if not existing_vulns:
                graph.query(_PERSIST_ID, {"nid": vuln.id})
            seen_cves[finding.cve_id] = vuln
            created.append(vuln)

        lib_node = name_to_library.get(finding.library_name)
        if lib_node is None:
            continue

        # AFFECTS edge: Vulnerability → Library
        graph.query(
            "MATCH (v:Vulnerability {cve_id: $cve_id}), (l:Library {name: $lname}) "
            "MERGE (v)-[e:AFFECTS]->(l) "
            "SET e.source = 'scanner', e.confidence = 1.0, "
            "    e.evidence = $evidence, e.timestamp = $ts",
            {
                "cve_id": finding.cve_id,
                "lname": finding.library_name,
                "evidence": f"OSV advisory for {finding.library_name}=={finding.library_version}",
                "ts": datetime.now(timezone.utc).isoformat(),
            },
        )

        # Annotate Library node
        graph.query(
            "MATCH (l:Library {name: $lname}) "
            "SET l.has_known_vulns = true, l.max_severity = "
            "CASE WHEN l.max_severity IS NULL THEN $sev "
            "     WHEN $sev = 'CRITICAL' THEN 'CRITICAL' "
            "     WHEN $sev = 'HIGH' AND l.max_severity <> 'CRITICAL' THEN 'HIGH' "
            "     WHEN $sev = 'MEDIUM' AND l.max_severity <> 'CRITICAL'"
            "          AND l.max_severity <> 'HIGH' THEN 'MEDIUM' "
            "     ELSE l.max_severity END",
            {"lname": finding.library_name, "sev": finding.severity},
        )

    return created


# ---------------------------------------------------------------------------
# OSV response helpers
# ---------------------------------------------------------------------------


def _extract_cve_id(vuln: dict[str, Any]) -> str:
    for alias in vuln.get("aliases", []):
        if str(alias).startswith("CVE-"):
            return str(alias)
    return str(vuln.get("id", "UNKNOWN"))


def _extract_severity(vuln: dict[str, Any]) -> str:
    for sev in vuln.get("severity", []):
        score = str(sev.get("score", ""))
        if "CRITICAL" in score:
            return "CRITICAL"
        if "HIGH" in score:
            return "HIGH"
        if "MEDIUM" in score:
            return "MEDIUM"
        if "LOW" in score:
            return "LOW"
    return "UNKNOWN"


def _extract_fixed_version(vuln: dict[str, Any], pkg_name: str) -> str | None:
    for affected in vuln.get("affected", []):
        if affected.get("package", {}).get("name", "").lower() != pkg_name.lower():
            continue
        for rng in affected.get("ranges", []):
            for event in rng.get("events", []):
                if "fixed" in event:
                    return str(event["fixed"])
    return None


def _ecosystem(ecosystem: str) -> str:
    return {"pip": "PyPI", "npm": "npm", "cargo": "crates.io", "go": "Go"}.get(
        ecosystem, ecosystem
    )
