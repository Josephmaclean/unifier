import { describe, it, expect } from "vitest";
import type { Node, Edge } from "@xyflow/react";
import { applyDagreLayout } from "../utils/layout";

function makeNode(id: string): Node {
  return { id, position: { x: 0, y: 0 }, data: { label: id } };
}

function makeEdge(id: string, source: string, target: string): Edge {
  return { id, source, target };
}

describe("applyDagreLayout", () => {
  it("returns empty array when no nodes", () => {
    expect(applyDagreLayout([], [])).toEqual([]);
  });

  it("assigns non-zero positions to nodes", () => {
    const nodes = [makeNode("a"), makeNode("b"), makeNode("c")];
    const edges = [makeEdge("e1", "a", "b"), makeEdge("e2", "b", "c")];
    const laid = applyDagreLayout(nodes, edges);
    expect(laid).toHaveLength(3);
    const positions = laid.map((n) => n.position);
    const unique = new Set(positions.map((p) => `${p.x},${p.y}`));
    expect(unique.size).toBeGreaterThan(1);
  });

  it("preserves node ids and data", () => {
    const nodes = [makeNode("svc"), makeNode("mod")];
    const edges = [makeEdge("e1", "svc", "mod")];
    const laid = applyDagreLayout(nodes, edges);
    const ids = laid.map((n) => n.id);
    expect(ids).toContain("svc");
    expect(ids).toContain("mod");
  });

  it("supports TB direction — child node position differs from LR", () => {
    const nodes = [makeNode("a"), makeNode("b")];
    const edges = [makeEdge("e1", "a", "b")];
    const laidLR = applyDagreLayout(nodes, edges, "LR");
    const laidTB = applyDagreLayout(nodes, edges, "TB");
    const bLR = laidLR.find((n) => n.id === "b")!.position;
    const bTB = laidTB.find((n) => n.id === "b")!.position;
    expect(bLR).not.toEqual(bTB);
  });
});
