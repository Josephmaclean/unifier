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
import type { TraversalResult, TraversalNode } from "../api/types";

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

function buildGraph(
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

interface Props {
  result: TraversalResult | undefined;
  isLoading: boolean;
  isError: boolean;
  onNodeSelect: (node: TraversalNode | null) => void;
}

export function GraphCanvas({ result, isLoading, isError, onNodeSelect }: Props) {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  useEffect(() => {
    if (!result) {
      setNodes([]);
      setEdges([]);
      return;
    }
    const queryNodeId = `${result.query_node.type}:${result.query_node.identifier}`;
    const { nodes: n, edges: e } = buildGraph(result, queryNodeId);
    setNodes(n);
    setEdges(e);
  }, [result, setNodes, setEdges]);

  const onNodeClick: NodeMouseHandler<Node> = useCallback(
    (_, node) => {
      const tn = node.data.traversalNode as TraversalNode | undefined;
      onNodeSelect(tn ?? null);
    },
    [onNodeSelect],
  );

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

  if (!result) {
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
        {result.total_nodes_traversed} node{result.total_nodes_traversed !== 1 ? "s" : ""}
        {result.edges_below_threshold > 0 &&
          ` · ${result.edges_below_threshold} low-conf hidden`}
      </div>
    </div>
  );
}
