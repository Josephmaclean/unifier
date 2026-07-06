import { useCallback, useEffect, useState } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  Panel,
  useNodesState,
  useEdgesState,
  type Node,
  type Edge,
  type NodeMouseHandler,
  BackgroundVariant,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { GraphNode, ProjectGraphResult, TraversalNode, TraversalResult } from "../api/types";
import { applyDagreLayout } from "../utils/layout";

export type LayoutMode = "circular" | "tree";

const NODE_COLOR: Record<string, string> = {
  Service: "#ffffff",
  Function: "#aaaaaa",
  Class: "#888888",
  Module: "#666666",
  Library: "#cccccc",
  Resource: "#999999",
  Table: "#bbbbbb",
  Column: "#777777",
  TerraformRes: "#555555",
  Vulnerability: "var(--error)",
  Unknown: "#444444",
};

function nodeColor(type: string) {
  return NODE_COLOR[type] ?? NODE_COLOR.Unknown;
}

const NODE_DEPTH: Record<string, number> = {
  Service: 0,
  Module: 1, Library: 1, Resource: 1,
  Class: 2, Function: 2, TerraformRes: 2,
  Column: 3, Vulnerability: 2,
};

type HighlightState = "selected" | "neighbor" | "dimmed" | "normal";

function nodeStyle(
  type: string,
  isRoot = false,
  highlight: HighlightState = "normal",
): React.CSSProperties {
  const base: React.CSSProperties = {
    background: nodeColor(type),
    color: "#000",
    borderRadius: 8,
    padding: isRoot ? "8px 12px" : "6px 10px",
    fontSize: 11,
    whiteSpace: "pre-line" as const,
    minWidth: isRoot ? 100 : 80,
    fontWeight: isRoot ? 700 : 400,
    transition: "opacity 0.2s ease, box-shadow 0.2s ease, border 0.2s ease",
  };

  if (highlight === "selected") {
    return {
      ...base,
      border: "2px solid #38bdf8",
      boxShadow: "0 0 0 3px rgba(56,189,248,0.35), 0 0 16px rgba(56,189,248,0.5)",
      opacity: 1,
      zIndex: 10,
    };
  }
  if (highlight === "neighbor") {
    return {
      ...base,
      border: "2px solid rgba(148,163,184,0.9)",
      boxShadow: "0 0 0 1px rgba(148,163,184,0.3)",
      opacity: 1,
    };
  }
  if (highlight === "dimmed") {
    return {
      ...base,
      border: isRoot ? "2px solid var(--border)" : "1px solid var(--border)",
      opacity: 0.15,
    };
  }
  return {
    ...base,
    border: isRoot ? "2px solid var(--border)" : "1px solid var(--border)",
    opacity: 1,
  };
}

function edgeStyle(
  confidence: number,
  highlight: "active" | "dimmed" | "normal",
): React.CSSProperties {
  if (highlight === "active") {
    return {
      stroke: "#38bdf8",
      strokeWidth: Math.max(2, Math.round(confidence * 4)),
      opacity: 1,
    };
  }
  if (highlight === "dimmed") {
    return {
      stroke: `rgba(255,255,255,${0.05 + confidence * 0.1})`,
      strokeWidth: 1,
      opacity: 0.15,
    };
  }
  return {
    stroke: `rgba(255,255,255,${0.15 + confidence * 0.5})`,
    strokeWidth: Math.max(1, Math.round(confidence * 3)),
    opacity: 1,
  };
}

function buildTraversalGraph(
  result: TraversalResult,
  queryNodeId: string,
): { nodes: Node[]; edges: Edge[] } {
  const nodes: Node[] = [];
  const edges: Edge[] = [];
  const seen = new Set<string>();

  nodes.push({
    id: queryNodeId,
    data: { label: `${result.query_node.type}\n${result.query_node.identifier}` },
    position: { x: 0, y: 0 },
    style: nodeStyle(result.query_node.type, true),
  });
  seen.add(queryNodeId);

  result.results.forEach((n: TraversalNode, idx: number) => {
    const nid = `${n.node_type}:${n.identifier}:${idx}`;
    const angle = (idx / Math.max(result.results.length, 1)) * 2 * Math.PI;
    const radius = 220 + Math.floor(idx / 8) * 140;

    if (!seen.has(nid)) {
      nodes.push({
        id: nid,
        data: { label: `${n.node_type}\n${n.identifier}`, traversalNode: n },
        position: { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius },
        style: nodeStyle(n.node_type),
      });
      seen.add(nid);
    }

    if (n.path.length > 0) {
      const lastEdge = n.path[n.path.length - 1];
      edges.push({
        id: `e-${queryNodeId}-${nid}`,
        source: queryNodeId,
        target: nid,
        label: lastEdge.edge_type,
        data: { confidence: lastEdge.confidence },
        style: edgeStyle(lastEdge.confidence, "normal"),
        labelStyle: { fill: "var(--muted)", fontSize: 9 },
        labelBgStyle: { fill: "var(--surface)" },
      });
    }
  });

  return { nodes, edges };
}

function buildProjectGraph(pg: ProjectGraphResult): { nodes: Node[]; edges: Edge[] } {
  const byType: Record<string, GraphNode[]> = {};
  for (const n of pg.nodes) {
    if (!byType[n.node_type]) byType[n.node_type] = [];
    byType[n.node_type].push(n);
  }

  const posMap: Record<string, { x: number; y: number }> = {};
  for (const [type, group] of Object.entries(byType)) {
    const depth = NODE_DEPTH[type] ?? 2;
    const radius = depth * 260 + 120;
    group.forEach((n, i) => {
      const angle = (i / Math.max(group.length, 1)) * 2 * Math.PI - Math.PI / 2;
      posMap[n.id] = { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius };
    });
  }

  const nodes: Node[] = pg.nodes.map((n) => ({
    id: n.id,
    data: { label: `${n.node_type}\n${n.identifier}`, graphNode: n },
    position: posMap[n.id] ?? { x: 0, y: 0 },
    style: nodeStyle(n.node_type, n.node_type === "Service"),
  }));

  const edges: Edge[] = pg.edges.map((e) => ({
    id: e.id,
    source: e.source_id,
    target: e.target_id,
    label: e.edge_type,
    data: { confidence: e.confidence },
    style: edgeStyle(e.confidence, "normal"),
    labelStyle: { fill: "var(--muted)", fontSize: 9 },
    labelBgStyle: { fill: "var(--surface)" },
  }));

  return { nodes, edges };
}

const BTN_ACTIVE: React.CSSProperties = {
  background: "var(--accent)",
  color: "var(--bg)",
  padding: "3px 10px",
  border: "none",
  fontSize: 11,
  fontWeight: 600,
  cursor: "pointer",
};

const BTN_INACTIVE: React.CSSProperties = {
  background: "var(--surface)",
  color: "var(--muted)",
  padding: "3px 10px",
  border: "none",
  fontSize: 11,
  cursor: "pointer",
};

interface Props {
  result?: TraversalResult;
  projectGraph?: ProjectGraphResult;
  isLoading: boolean;
  isError: boolean;
  layout: LayoutMode;
  onLayoutChange: (l: LayoutMode) => void;
  onNodeSelect: (node: TraversalNode | null) => void;
}

export function GraphCanvas({
  result,
  projectGraph,
  isLoading,
  isError,
  layout,
  onLayoutChange,
  onNodeSelect,
}: Props) {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // Rebuild graph when data or layout changes; clear selection
  useEffect(() => {
    let n: Node[] = [];
    let e: Edge[] = [];

    if (projectGraph) {
      ({ nodes: n, edges: e } = buildProjectGraph(projectGraph));
    } else if (result) {
      const queryNodeId = `${result.query_node.type}:${result.query_node.identifier}`;
      ({ nodes: n, edges: e } = buildTraversalGraph(result, queryNodeId));
    }

    if (layout === "tree" && n.length > 0) {
      n = applyDagreLayout(n, e);
    }

    setNodes(n);
    setEdges(e);
    setSelectedId(null);
  }, [result, projectGraph, layout, setNodes, setEdges]);

  // Apply Kiali-style highlight whenever selection changes
  useEffect(() => {
    if (selectedId === null) {
      // Restore all nodes and edges to normal
      setNodes((ns) =>
        ns.map((n) => {
          const type = (n.data.label as string).split("\n")[0] ?? "Unknown";
          const isRoot = !n.data.traversalNode && !n.data.graphNode;
          return { ...n, style: nodeStyle(type, isRoot, "normal") };
        }),
      );
      setEdges((es) =>
        es.map((e) => {
          const conf = (e.data?.confidence as number | undefined) ?? 1.0;
          return { ...e, style: edgeStyle(conf, "normal") };
        }),
      );
      return;
    }

    // Compute neighbor node IDs and connected edge IDs
    const neighborIds = new Set<string>();
    const connectedEdgeIds = new Set<string>();
    setEdges((es) => {
      es.forEach((e) => {
        if (e.source === selectedId || e.target === selectedId) {
          connectedEdgeIds.add(e.id);
          neighborIds.add(e.source === selectedId ? e.target : e.source);
        }
      });
      return es.map((e) => {
        const conf = (e.data?.confidence as number | undefined) ?? 1.0;
        const h = connectedEdgeIds.has(e.id) ? "active" : "dimmed";
        return {
          ...e,
          style: edgeStyle(conf, h),
          animated: connectedEdgeIds.has(e.id),
        };
      });
    });

    setNodes((ns) =>
      ns.map((n) => {
        const type = (n.data.label as string).split("\n")[0] ?? "Unknown";
        const isRoot = !n.data.traversalNode && !n.data.graphNode;
        let h: HighlightState = "dimmed";
        if (n.id === selectedId) h = "selected";
        else if (neighborIds.has(n.id)) h = "neighbor";
        return { ...n, style: nodeStyle(type, isRoot, h) };
      }),
    );
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  const onNodeClick: NodeMouseHandler<Node> = useCallback(
    (_, node) => {
      setSelectedId((prev) => (prev === node.id ? null : node.id));
      const tn = node.data.traversalNode as TraversalNode | undefined;
      if (tn) { onNodeSelect(tn); return; }
      const gn = node.data.graphNode as GraphNode | undefined;
      if (gn) {
        onNodeSelect({
          node_type: gn.node_type,
          identifier: gn.identifier,
          properties: gn.properties,
          path: [],
        });
        return;
      }
      onNodeSelect(null);
    },
    [onNodeSelect],
  );

  const onPaneClick = useCallback(() => {
    setSelectedId(null);
    onNodeSelect(null);
  }, [onNodeSelect]);

  const totalNodes = projectGraph?.node_count ?? result?.total_nodes_traversed;
  const belowThreshold = result?.edges_below_threshold ?? 0;

  if (isLoading) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", flex: 1, color: "var(--muted)", fontSize: 13 }}>
        Querying graph…
      </div>
    );
  }

  if (isError) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", flex: 1, color: "var(--error)", fontSize: 13 }}>
        Failed to fetch graph.
      </div>
    );
  }

  if (!result && !projectGraph) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", flex: 1, color: "var(--muted)", fontSize: 13 }}>
        Submit a query above to explore the graph.
      </div>
    );
  }

  return (
    <div style={{ position: "relative", flex: 1, height: "100%" }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={onNodeClick}
        onPaneClick={onPaneClick}
        fitView
        colorMode="dark"
        minZoom={0.1}
      >
        <Background variant={BackgroundVariant.Dots} gap={24} color="#222" />
        <Controls />
        <MiniMap
          nodeColor={(n) => nodeColor((n.data?.label as string ?? "").split("\n")[0] ?? "Unknown")}
          style={{ background: "var(--surface)" }}
        />
        <Panel position="top-left">
          <div style={{ display: "flex", border: "1px solid var(--border)", borderRadius: 4, overflow: "hidden" }}>
            {(["tree", "circular"] as LayoutMode[]).map((l) => (
              <button key={l} type="button" onClick={() => onLayoutChange(l)} style={layout === l ? BTN_ACTIVE : BTN_INACTIVE}>
                {l === "tree" ? "⊞ Tree" : "○ Circular"}
              </button>
            ))}
          </div>
        </Panel>
      </ReactFlow>
      {totalNodes !== undefined && (
        <div style={{ position: "absolute", top: 10, right: 10, fontSize: 11, color: "var(--muted)", background: "rgba(0,0,0,0.7)", borderRadius: 4, padding: "3px 8px" }}>
          {totalNodes} node{totalNodes !== 1 ? "s" : ""}
          {belowThreshold > 0 && ` · ${belowThreshold} low-conf hidden`}
        </div>
      )}
    </div>
  );
}
