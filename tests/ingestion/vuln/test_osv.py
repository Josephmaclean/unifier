from typing import Any
from unittest.mock import MagicMock, patch

import httpx
import respx

from app.ingestion.vuln.osv import (
    Finding,
    _extract_cve_id,
    _extract_fixed_version,
    _extract_severity,
    ingest_vulns,
    scan_libraries,
)
from app.models.library import LibraryNode
from app.models.vulnerability import VulnerabilityNode


def _make_lib(name: str = "requests", version: str = "2.28.0") -> LibraryNode:
    lib = LibraryNode(name=name, version=version, ecosystem="pip")  # type: ignore[call-arg]
    lib.id = 1
    return lib


def _osv_response(vulns_per_lib: list[list[dict[str, Any]]]) -> dict[str, Any]:
    return {"results": [{"vulns": v} for v in vulns_per_lib]}


# ---------------------------------------------------------------------------
# scan_libraries
# ---------------------------------------------------------------------------


@respx.mock
def test_scan_libraries_returns_findings() -> None:
    lib = _make_lib("requests", "2.28.0")
    vuln_payload = {
        "id": "GHSA-xxx",
        "aliases": ["CVE-2023-1234"],
        "published": "2023-01-01T00:00:00Z",
        "severity": [{"type": "CVSS_V3", "score": "HIGH"}],
        "affected": [
            {
                "package": {"name": "requests", "ecosystem": "PyPI"},
                "ranges": [{"type": "ECOSYSTEM", "events": [{"fixed": "2.29.0"}]}],
            }
        ],
    }
    respx.post("https://api.osv.dev/v1/querybatch").mock(
        return_value=httpx.Response(200, json={"results": [{"vulns": [vuln_payload]}]})
    )

    findings = scan_libraries([lib])
    assert len(findings) == 1
    assert findings[0].cve_id == "CVE-2023-1234"
    assert findings[0].severity == "HIGH"
    assert findings[0].fixed_version == "2.29.0"
    assert findings[0].library_name == "requests"


@respx.mock
def test_scan_libraries_empty_returns_empty() -> None:
    findings = scan_libraries([])
    assert not findings


@respx.mock
def test_scan_libraries_http_error_returns_empty() -> None:
    respx.post("https://api.osv.dev/v1/querybatch").mock(
        return_value=httpx.Response(500)
    )
    lib = _make_lib()
    findings = scan_libraries([lib])
    assert not findings


# ---------------------------------------------------------------------------
# ingest_vulns
# ---------------------------------------------------------------------------


def _make_graph() -> MagicMock:
    g = MagicMock()
    g.query.return_value = MagicMock(result_set=[[1]])
    return g


def test_ingest_vulns_creates_vulnerability_nodes() -> None:
    finding = Finding(
        cve_id="CVE-2023-1234",
        severity="HIGH",
        fixed_version="2.29.0",
        published_date="2023-01-01",
        library_name="requests",
        library_version="2.28.0",
    )
    lib = _make_lib()
    graph = _make_graph()

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_cve_id.return_value = []

    with patch("app.ingestion.vuln.osv.Repository", return_value=mock_repo):
        result = ingest_vulns([finding], {"requests": lib}, graph)

    assert len(result) == 1
    assert isinstance(result[0], VulnerabilityNode)


def test_ingest_vulns_deduplicates_cve() -> None:
    findings = [
        Finding("CVE-X", "HIGH", None, None, "requests", "2.28.0"),
        Finding("CVE-X", "HIGH", None, None, "requests", "2.28.0"),
    ]
    lib = _make_lib()
    graph = _make_graph()

    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo = MagicMock()
    mock_repo.save.side_effect = auto_save
    mock_repo.find_by_cve_id.return_value = []

    with patch("app.ingestion.vuln.osv.Repository", return_value=mock_repo):
        result = ingest_vulns(findings, {"requests": lib}, graph)

    assert len(result) == 1


def test_ingest_vulns_skips_unknown_library() -> None:
    finding = Finding("CVE-Y", "LOW", None, None, "unknown-lib", "1.0.0")
    graph = _make_graph()
    mock_repo = MagicMock()
    mock_repo.find_by_cve_id.return_value = []
    counter = {"n": 0}

    def auto_save(entity: object) -> object:
        counter["n"] += 1
        entity.id = counter["n"]  # type: ignore[attr-defined]
        return entity

    mock_repo.save.side_effect = auto_save

    with patch("app.ingestion.vuln.osv.Repository", return_value=mock_repo):
        result = ingest_vulns([finding], {}, graph)

    assert len(result) == 1  # VulnerabilityNode still created


# ---------------------------------------------------------------------------
# OSV helper functions
# ---------------------------------------------------------------------------


def test_extract_cve_id_prefers_cve_alias() -> None:
    vuln = {"id": "GHSA-xxxx", "aliases": ["GHSA-yyyy", "CVE-2023-9999"]}
    assert _extract_cve_id(vuln) == "CVE-2023-9999"


def test_extract_cve_id_falls_back_to_id() -> None:
    vuln = {"id": "GHSA-xxxx", "aliases": []}
    assert _extract_cve_id(vuln) == "GHSA-xxxx"


def test_extract_severity_critical() -> None:
    vuln = {"severity": [{"type": "CVSS_V3", "score": "CRITICAL/high"}]}
    assert _extract_severity(vuln) == "CRITICAL"


def test_extract_severity_unknown() -> None:
    vuln: dict[str, Any] = {"severity": []}
    assert _extract_severity(vuln) == "UNKNOWN"


def test_extract_fixed_version_found() -> None:
    vuln = {
        "affected": [
            {
                "package": {"name": "requests"},
                "ranges": [{"events": [{"fixed": "2.29.0"}]}],
            }
        ]
    }
    assert _extract_fixed_version(vuln, "requests") == "2.29.0"


def test_extract_fixed_version_not_found() -> None:
    vuln = {
        "affected": [
            {
                "package": {"name": "other-lib"},
                "ranges": [{"events": [{"fixed": "1.0.0"}]}],
            }
        ]
    }
    assert _extract_fixed_version(vuln, "requests") is None
