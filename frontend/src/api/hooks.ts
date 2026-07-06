import { useQuery } from "@tanstack/react-query";
import type { HealthStatus, TraversalResult } from "./types";

async function fetchJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

export function useBlastRadius(
  nodeType: string,
  identifier: string,
  depth: number,
) {
  return useQuery<TraversalResult>({
    queryKey: ["blast-radius", nodeType, identifier, depth],
    queryFn: () =>
      fetchJson<TraversalResult>(
        `/api/v1/graph/blast-radius?node_type=${encodeURIComponent(nodeType)}&identifier=${encodeURIComponent(identifier)}&depth=${depth}`,
      ),
    enabled: Boolean(nodeType && identifier),
  });
}

export function useDependencies(
  nodeType: string,
  identifier: string,
  depth: number,
) {
  return useQuery<TraversalResult>({
    queryKey: ["dependencies", nodeType, identifier, depth],
    queryFn: () =>
      fetchJson<TraversalResult>(
        `/api/v1/graph/dependencies?node_type=${encodeURIComponent(nodeType)}&identifier=${encodeURIComponent(identifier)}&depth=${depth}`,
      ),
    enabled: Boolean(nodeType && identifier),
  });
}

export function useStatus() {
  return useQuery<HealthStatus>({
    queryKey: ["status"],
    queryFn: () => fetchJson<HealthStatus>("/api/v1/system/health"),
    refetchInterval: 30_000,
  });
}
