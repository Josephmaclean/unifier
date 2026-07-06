export type QueryMode = "blast-radius" | "dependencies";

export interface EdgeInfo {
  edge_type: string;
  source: string;
  confidence: number;
  evidence: string;
  timestamp: string;
}

export interface TraversalNode {
  node_type: string;
  identifier: string;
  properties: Record<string, unknown>;
  path: EdgeInfo[];
}

export interface TraversalResult {
  query_node: { type: string; identifier: string };
  results: TraversalNode[];
  total_nodes_traversed: number;
  edges_below_threshold: number;
}

export interface HealthStatus {
  status: string;
}

export interface RepoInfo {
  type: string;
  url: string;
  state: string | null;
}

export interface ResourceInfo {
  type: string;
  identifier: string;
}

export interface ProjectStats {
  library_count: number;
  direct_count: number;
  transitive_count: number;
  vuln_count: number;
  function_count: number;
  module_count: number;
}

export interface ProjectSummary {
  name: string;
  team: string;
  tier: string;
  health: "healthy" | "degraded" | "unknown";
  healthcheck_url: string | null;
  repo_count: number;
  library_count: number;
  vuln_count: number;
}

export interface ProjectDetail {
  name: string;
  team: string;
  tier: string;
  language: string;
  healthcheck_url: string | null;
  repositories: RepoInfo[];
  resources: ResourceInfo[];
  stats: ProjectStats;
  last_ingested: string;
}

export interface ProjectHealthStatus {
  url: string;
  status: "healthy" | "degraded" | "unknown";
  status_code: number | null;
}

export type ProjectGraphView = "overview" | "dependencies" | "classes" | "functions" | "infra";

export interface GraphNode {
  id: string;
  node_type: string;
  identifier: string;
  properties: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source_id: string;
  target_id: string;
  edge_type: string;
  confidence: number;
  source: string;
}

export interface ProjectGraphResult {
  view: string;
  project: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  node_count: number;
  edge_count: number;
}

export interface CallerInfo {
  name: string;
  file: string;
  line_start: number;
  class_name: string | null;
}
