import { useCallback, useEffect } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  type Node,
  type Edge,
  type NodeMouseHandler,
  BackgroundVariant,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { GraphNode, ProjectGraphResult, TraversalNode, TraversalResult } from "../api/types";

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
    style: {
      background: nodeColor(result.query_node.type),
      color: "#000",
      border: "2px solid var(--border)",
      borderRadius: 8,
      padding: "8px 12px",
      fontSize: 11,
      whiteSpace: "pre-line",
      minWidth: 100,
      fontWeight: 700,
    },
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
        position: {
          x: Math.cos(angle) * radius,
          y: Math.sin(angle) * radius,
        },
        style: {
          background: nodeColor(n.node_type),
          color: "#000",
          border: "1px solid var(--border)",
          borderRadius: 8,
          padding: "6px 10px",
          fontSize: 11,
          whiteSpace: "pre-line",
          minWidth: 80,
        },
      });
      seen.add(nid);
    }

    if (n.path.length > 0) {
      const lastEdge = n.path[n.path.length - 1];
      const strokeWidth = Math.max(1, Math.round(lastEdge.confidence * 3));
      edges.push({
        id: `e-${queryNodeId}-${nid}`,
        source: queryNodeId,
        target: nid,
        label: lastEdge.edge_type,
        style: {
          stroke: `rgba(255,255,255,${0.15 + lastEdge.confidence * 0.5})`,
          strokeWidth,
        },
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
      posMap[n.id] = {
        x: Math.cos(angle) * radius,
        y: Math.sin(angle) * radius,
      };
    });
  }

  const nodes: Node[] = pg.nodes.map((n) => ({
    id: n.id,
    data: { label: `${n.node_type}\n${n.identifier}`, graphNode: n },
    position: posMap[n.id] ?? { x: 0, y: 0 },
    style: {
      background: nodeColor(n.node_type),
      color: "#000",
      border: n.node_type === "Service" ? "2px solid var(--border)" : "1px solid var(--border)",
      borderRadius: 8,
      padding: n.node_type === "Service" ? "8px 12px" : "6px 10px",
      fontSize: 11,
      whiteSpace: "pre-line",
      minWidth: n.node_type === "Service" ? 100 : 80,
      fontWeight: n.node_type === "Service" ? 700 : 400,
    },
  }));

  const edges: Edge[] = pg.edges.map((e) => ({
    id: e.id,
    source: e.source_id,
    target: e.target_id,
    label: e.edge_type,
    style: {
      stroke: `rgba(255,255,255,${0.15 + e.confidence * 0.5})`,
      strokeWidth: Math.max(1, Math.round(e.confidence * 3)),
    },
    labelStyle: { fill: "var(--muted)", fontSize: 9 },
    labelBgStyle: { fill: "var(--surface)" },
  }));

  return { nodes, edges };
}

interface Props {
  result?: TraversalResult;
  projectGraph?: ProjectGraphResult;
  isLoading: boolean;
  isError: boolean;
  onNodeSelect: (node: TraversalNode | null) => void;
}

export function GraphCanvas({ result, projectGraph, isLoading, isError, onNodeSelect }: Props) {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  useEffect(() => {
    if (projectGraph) {
      const { nodes: n, edges: e } = buildProjectGraph(projectGraph);
      setNodes(n);
      setEdges(e);
    } else if (result) {
      const queryNodeId = `${result.query_node.type}:${result.query_node.identifier}`;
      const { nodes: n, edges: e } = buildTraversalGraph(result, queryNodeId);
      setNodes(n);
      setEdges(e);
    } else {
      setNodes([]);
      setEdges([]);
    }
  }, [result, projectGraph, setNodes, setEdges]);

  const onNodeClick: NodeMouseHandler<Node> = useCallback(
    (_, node) => {
      const tn = node.data.traversalNode as TraversalNode | undefined;
      if (tn) {
        onNodeSelect(tn);
        return;
      }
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

  const totalNodes = projectGraph?.node_count ?? result?.total_nodes_traversed;
  const totalEdgesBelowThreshold = result?.edges_below_threshold ?? 0;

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
        fitView
        colorMode="dark"
        minZoom={0.1}
      >
        <Background variant={BackgroundVariant.Dots} gap={24} color="#222" />
        <Controls />
        <MiniMap
          nodeColor={(n) => {
            const label = (n.data?.label as string) ?? "";
            const type = label.split("\n")[0] ?? "Unknown";
            return nodeColor(type);
          }}
          style={{ background: "var(--surface)" }}
        />
      </ReactFlow>
      {totalNodes !== undefined && (
        <div
          style={{
            position: "absolute",
            top: 10,
            right: 10,
            fontSize: 11,
            color: "var(--muted)",
            background: "rgba(0,0,0,0.7)",
            borderRadius: 4,
            padding: "3px 8px",
          }}
        >
          {totalNodes} node{totalNodes !== 1 ? "s" : ""}
          {totalEdgesBelowThreshold > 0 &&
            ` · ${totalEdgesBelowThreshold} low-conf hidden`}
        </div>
      )}
    </div>
  );
}
