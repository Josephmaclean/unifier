from datetime import datetime, timezone
from unittest.mock import MagicMock

import respx
import httpx
import pytest

from app.catalog.schema import CatalogSchema
from app.ingestion.runtime.base import ServiceEdge, RuntimeAdapter, ingest_runtime
from app.ingestion.runtime.otel import OTelAdapter
from app.ingestion.runtime.mesh import IstioAdapter


def _make_catalog() -> CatalogSchema:
    return CatalogSchema.model_validate(
        {
            "name": "my-svc",
            "team": "eng",
            "language": "python",
            "repository": {"codebase": {"url": "https://github.com/acme/svc"}},
        }
    )


def _make_graph() -> MagicMock:
    g = MagicMock()
    g.query.return_value = MagicMock(result_set=[[]])
    return g


# ---------------------------------------------------------------------------
# RuntimeAdapter protocol check
# ---------------------------------------------------------------------------


def test_runtime_adapter_protocol() -> None:
    class FakeAdapter:
        def get_service_edges(self) -> list[ServiceEdge]:
            return []

    assert isinstance(FakeAdapter(), RuntimeAdapter)


# ---------------------------------------------------------------------------
# ingest_runtime
# ---------------------------------------------------------------------------


def test_ingest_runtime_writes_invokes_edges() -> None:
    edge = ServiceEdge(
        source_service="svc-a",
        target_service="svc-b",
        protocol="http",
        rate_per_minute=120.0,
        error_rate=0.01,
        last_seen=datetime(2026, 7, 6, tzinfo=timezone.utc),
    )

    class FakeAdapter:
        def get_service_edges(self) -> list[ServiceEdge]:
            return [edge]

    graph = _make_graph()
    count = ingest_runtime(FakeAdapter(), _make_catalog(), graph)
    assert count == 1

    invokes_calls = [
        c
        for c in graph.query.call_args_list
        if isinstance(c.args[0], str) and "INVOKES" in c.args[0]
    ]
    assert len(invokes_calls) == 1
    params = invokes_calls[0].args[1]
    assert params["src"] == "svc-a"
    assert params["tgt"] == "svc-b"
    assert params["proto"] == "http"


def test_ingest_runtime_no_edges() -> None:
    class EmptyAdapter:
        def get_service_edges(self) -> list[ServiceEdge]:
            return []

    graph = _make_graph()
    count = ingest_runtime(EmptyAdapter(), _make_catalog(), graph)
    assert count == 0


# ---------------------------------------------------------------------------
# OTel adapter
# ---------------------------------------------------------------------------


@respx.mock
def test_otel_adapter_returns_edges() -> None:
    respx.get("http://tempo:16686/api/services").mock(
        return_value=httpx.Response(200, json={"data": ["svc-a", "svc-b"]})
    )
    respx.get("http://tempo:16686/api/dependencies").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"parent": "svc-a", "child": "svc-b", "callCount": 600}]},
        )
    )

    adapter = OTelAdapter("http://tempo:16686")
    edges = adapter.get_service_edges()
    assert len(edges) == 1
    assert edges[0].source_service == "svc-a"
    assert edges[0].target_service == "svc-b"


@respx.mock
def test_otel_adapter_http_error_returns_empty() -> None:
    respx.get("http://tempo:16686/api/services").mock(return_value=httpx.Response(500))
    adapter = OTelAdapter("http://tempo:16686")
    assert not adapter.get_service_edges()


# ---------------------------------------------------------------------------
# Istio/mesh adapter
# ---------------------------------------------------------------------------


@respx.mock
def test_istio_adapter_returns_edges() -> None:
    respx.get("http://prometheus:9090/api/v1/query").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "result": [
                        {
                            "metric": {
                                "source_workload": "svc-a",
                                "destination_workload": "svc-b",
                                "request_protocol": "http",
                            },
                            "value": [1234567890, "2.5"],
                        }
                    ]
                }
            },
        )
    )
    adapter = IstioAdapter("http://prometheus:9090")
    edges = adapter.get_service_edges()
    assert len(edges) == 1
    assert edges[0].source_service == "svc-a"
    assert edges[0].rate_per_minute == pytest.approx(2.5 * 60)


@respx.mock
def test_istio_adapter_filters_unknown_workloads() -> None:
    respx.get("http://prometheus:9090/api/v1/query").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "result": [
                        {
                            "metric": {
                                "source_workload": "unknown",
                                "destination_workload": "svc-b",
                                "request_protocol": "http",
                            },
                            "value": [0, "1.0"],
                        }
                    ]
                }
            },
        )
    )
    adapter = IstioAdapter("http://prometheus:9090")
    assert not adapter.get_service_edges()
