from __future__ import annotations

from datetime import datetime, timezone

import httpx

from app.ingestion.runtime.base import ServiceEdge


class OTelAdapter:
    """Queries the Jaeger/Tempo services API for service-to-service spans."""

    def __init__(self, endpoint: str, lookback_minutes: int = 60) -> None:
        self._endpoint = endpoint.rstrip("/")
        self._lookback_minutes = lookback_minutes

    def get_service_edges(self) -> list[ServiceEdge]:
        try:
            resp = httpx.get(
                f"{self._endpoint}/api/services",
                timeout=10,
            )
            resp.raise_for_status()
            services = resp.json().get("data", [])
        except httpx.HTTPError:
            return []

        edges: list[ServiceEdge] = []
        for _ in services:
            try:
                dep_resp = httpx.get(
                    f"{self._endpoint}/api/dependencies",
                    params={
                        "endTs": _now_ms(),
                        "lookback": self._lookback_minutes * 60 * 1000,
                    },
                    timeout=10,
                )
                dep_resp.raise_for_status()
                for dep in dep_resp.json().get("data", []):
                    edges.append(
                        ServiceEdge(
                            source_service=dep["parent"],
                            target_service=dep["child"],
                            protocol="http",
                            rate_per_minute=float(dep.get("callCount", 0))
                            / self._lookback_minutes,
                            error_rate=0.0,
                            last_seen=datetime.now(timezone.utc),
                        )
                    )
                break
            except httpx.HTTPError:
                continue
        return edges


def _now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)
