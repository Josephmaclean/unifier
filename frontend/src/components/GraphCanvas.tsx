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

// Node type → color mapping
const NODE_COLOR: Record<string, string> = {
  Service: "#7c3aed",
  Function: "#0891b2",
  Class: "#0284c7",
  Module: "#0369a1",
  Library: "#059669",
  Resource: "#d97706",
  Table: "#b45309",
  Column: "#92400e",
  TerraformRes: "#9f1239",
  Vulnerability: "#dc2626",
  Unknown: "#475569",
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

  // Root query node
  nodes.push({
    id: queryNodeId,
    data: {
      label: `${result.query_node.type}\n${result.query_node.identifier}`,
    },
    position: { x: 0, y: 0 },
    style: {
      background: nodeColor(result.query_node.type),
      color: "#fff",
      border: "2px solid rgba(255,255,255,0.3)",
      borderRadius: 8,
      padding: "8px 12px",
      fontSize: 11,
      whiteSpace: "pre-line",
      minWidth: 100,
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
          color: "#fff",
          border: "1px solid rgba(255,255,255,0.15)",
          borderRadius: 8,
          padding: "6px 10px",
          fontSize: 11,
          whiteSpace: "pre-line",
          minWidth: 80,
        },
      });
      seen.add(nid);
    }

    // Draw one edge per path step (connect root → leaf for simplicity)
    if (n.path.length > 0) {
      const lastEdge = n.path[n.path.length - 1];
      const strokeWidth = Math.max(1, Math.round(lastEdge.confidence * 4));
      edges.push({
        id: `e-${queryNodeId}-${nid}`,
        source: queryNodeId,
        target: nid,
        label: lastEdge.edge_type,
        style: {
          stroke: `rgba(139, 92, 246, ${0.3 + lastEdge.confidence * 0.7})`,
          strokeWidth,
        },
        labelStyle: { fill: "#94a3b8", fontSize: 9 },
        labelBgStyle: { fill: "#1e293b" },
      });
    }
  });

  return { nodes, edges };
}

interface Props {
  result: TraversalResult | undefined;
  isLoading: boolean;
  error: Error | null;
  onNodeSelect: (node: TraversalNode | null) => void;
}

export function GraphCanvas({ result, isLoading, error, onNodeSelect }: Props) {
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
      <div className="flex-1 flex items-center justify-center text-slate-500 text-sm">
        Querying graph…
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex-1 flex items-center justify-center text-red-400 text-sm">
        {error.message}
      </div>
    );
  }

  if (!result) {
    return (
      <div className="flex-1 flex items-center justify-center text-slate-600 text-sm select-none">
        Enter a node type and identifier above to explore the graph.
      </div>
    );
  }

  return (
    <div className="flex-1 relative">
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
        <Background variant={BackgroundVariant.Dots} gap={24} color="#334155" />
        <Controls />
        <MiniMap
          nodeColor={(n) => {
            const label = (n.data?.label as string) ?? "";
            const type = label.split("\n")[0] ?? "Unknown";
            return nodeColor(type);
          }}
          style={{ background: "#1e293b" }}
        />
      </ReactFlow>
      <div className="absolute top-2 right-2 text-xs text-slate-500 bg-slate-900/80 rounded px-2 py-1">
        {result.total_nodes_traversed} node
        {result.total_nodes_traversed !== 1 ? "s" : ""}
        {result.edges_below_threshold > 0 &&
          ` · ${result.edges_below_threshold} low-confidence edge${result.edges_below_threshold !== 1 ? "s" : ""} hidden`}
      </div>
    </div>
  );
}
