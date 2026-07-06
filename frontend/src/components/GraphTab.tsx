import { useState } from "react";
import { useBlastRadius, useDependencies } from "../api/hooks";
import type { QueryMode, TraversalNode } from "../api/types";
import { GraphCanvas } from "./GraphCanvas";
import { NodeInspector } from "./NodeInspector";
import { QueryBar } from "./QueryBar";

interface GraphTabProps {
  projectName: string;
}

export function GraphTab({ projectName }: GraphTabProps) {
  const [mode, setMode] = useState<QueryMode>("dependencies");
  const [nodeType, setNodeType] = useState("Service");
  const [identifier, setIdentifier] = useState(projectName);
  const [depth, setDepth] = useState(3);
  const [selected, setSelected] = useState<TraversalNode | null>(null);

  const [params, setParams] = useState({
    mode: "dependencies" as QueryMode,
    nodeType: "Service",
    identifier: projectName,
    depth: 3,
  });

  const blastQuery = useBlastRadius(
    params.mode === "blast-radius" ? params.nodeType : "",
    params.mode === "blast-radius" ? params.identifier : "",
    params.depth,
  );
  const depsQuery = useDependencies(
    params.mode === "dependencies" ? params.nodeType : "",
    params.mode === "dependencies" ? params.identifier : "",
    params.depth,
  );

  const result = params.mode === "blast-radius" ? blastQuery.data : depsQuery.data;
  const isLoading = params.mode === "blast-radius" ? blastQuery.isLoading : depsQuery.isLoading;
  const isError = params.mode === "blast-radius" ? blastQuery.isError : depsQuery.isError;

  function handleQuery(
    m: QueryMode,
    nt: string,
    id: string,
    d: number,
  ) {
    setMode(m);
    setNodeType(nt);
    setIdentifier(id);
    setDepth(d);
    setParams({ mode: m, nodeType: nt, identifier: id, depth: d });
    setSelected(null);
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", flex: 1, overflow: "hidden" }}>
      <div style={{ padding: "16px 24px", borderBottom: "1px solid var(--border)" }}>
        <QueryBar
          initialMode={mode}
          initialNodeType={nodeType}
          initialIdentifier={identifier}
          initialDepth={depth}
          onQuery={handleQuery}
        />
      </div>
      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
        <div style={{ flex: 1, position: "relative" }}>
          <GraphCanvas
            result={result}
            isLoading={isLoading}
            isError={isError}
            onNodeSelect={setSelected}
          />
        </div>
        <NodeInspector node={selected} />
      </div>
    </div>
  );
}
