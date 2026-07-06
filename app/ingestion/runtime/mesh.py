from __future__ import annotations

from datetime import datetime, timezone

import httpx

from app.ingestion.runtime.base import ServiceEdge

_METRIC = "istio_requests_total"


class IstioAdapter:
    """Scrapes Istio/Envoy metrics from Prometheus to produce INVOKES edges."""

    def __init__(self, prometheus_url: str, lookback: str = "5m") -> None:
        self._url = prometheus_url.rstrip("/")
        self._lookback = lookback

    def get_service_edges(self) -> list[ServiceEdge]:
        query = (
            f"sum by (source_workload, destination_workload, request_protocol) "
            f"(rate({_METRIC}[{self._lookback}]))"
        )
        try:
            resp = httpx.get(
                f"{self._url}/api/v1/query",
                params={"query": query},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError:
            return []

        edges: list[ServiceEdge] = []
        for item in data.get("data", {}).get("result", []):
            labels = item.get("metric", {})
            src = labels.get("source_workload", "unknown")
            dst = labels.get("destination_workload", "unknown")
            proto = labels.get("request_protocol", "http")
            rate = float(item.get("value", [0, "0"])[1]) * 60
            if src == "unknown" or dst == "unknown":
                continue
            edges.append(
                ServiceEdge(
                    source_service=src,
                    target_service=dst,
                    protocol=proto,
                    rate_per_minute=rate,
                    error_rate=0.0,
                    last_seen=datetime.now(timezone.utc),
                )
            )
        return edges
