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
