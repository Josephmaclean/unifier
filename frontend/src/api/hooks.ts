import { useQuery } from "@tanstack/react-query";
import type {
  CallerInfo,
  HealthStatus,
  ProjectDetail,
  ProjectGraphResult,
  ProjectGraphView,
  ProjectHealthStatus,
  ProjectSummary,
  TraversalResult,
} from "./types";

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

export function useProjects() {
  return useQuery<ProjectSummary[]>({
    queryKey: ["projects"],
    queryFn: () => fetchJson<ProjectSummary[]>("/api/v1/projects"),
    refetchInterval: 30_000,
  });
}

export function useProject(name: string) {
  return useQuery<ProjectDetail>({
    queryKey: ["project", name],
    queryFn: () => fetchJson<ProjectDetail>(`/api/v1/projects/${encodeURIComponent(name)}`),
    enabled: Boolean(name),
  });
}

export function useCallers(identifier: string, file: string) {
  return useQuery<CallerInfo[]>({
    queryKey: ["callers", identifier, file],
    queryFn: () =>
      fetchJson<CallerInfo[]>(
        `/api/v1/graph/callers?identifier=${encodeURIComponent(identifier)}&file=${encodeURIComponent(file)}`,
      ),
    enabled: Boolean(identifier && file),
    staleTime: 60_000,
  });
}

export function useProjectGraph(name: string, view: ProjectGraphView | null) {
  return useQuery<ProjectGraphResult>({
    queryKey: ["project-graph", name, view],
    queryFn: () =>
      fetchJson<ProjectGraphResult>(
        `/api/v1/projects/${encodeURIComponent(name)}/graph/${view}`,
      ),
    enabled: Boolean(name && view),
    staleTime: 60_000,
  });
}

export function useProjectHealth(name: string) {
  return useQuery<ProjectHealthStatus[]>({
    queryKey: ["project-health", name],
    queryFn: () =>
      fetchJson<ProjectHealthStatus[]>(
        `/api/v1/projects/${encodeURIComponent(name)}/health`,
      ),
    enabled: Boolean(name),
    refetchInterval: 30_000,
  });
}
