import { useState } from "react";
import { useBlastRadius, useDependencies, useProject, useProjectGraph } from "../api/hooks";
import type { ProjectGraphView, QueryMode, TraversalNode } from "../api/types";
import type { LayoutMode } from "./GraphCanvas";
import { GraphCanvas } from "./GraphCanvas";
import { NodeInspector } from "./NodeInspector";
import { QueryBar } from "./QueryBar";

interface GraphTabProps {
  projectName: string;
}

type ActiveView = ProjectGraphView | "custom";

const VIEWS: { id: ActiveView; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "dependencies", label: "Dependencies" },
  { id: "classes", label: "Classes" },
  { id: "functions", label: "Functions" },
  { id: "infra", label: "Infra" },
  { id: "custom", label: "Custom" },
];

const BTN_ACTIVE: React.CSSProperties = {
  background: "var(--accent)",
  color: "var(--bg)",
  padding: "5px 14px",
  border: "none",
  fontSize: 12,
  fontWeight: 600,
  cursor: "pointer",
};

const BTN_INACTIVE: React.CSSProperties = {
  background: "transparent",
  color: "var(--muted)",
  padding: "5px 14px",
  border: "none",
  fontSize: 12,
  cursor: "pointer",
};

export function GraphTab({ projectName }: GraphTabProps) {
  const [activeView, setActiveView] = useState<ActiveView>("dependencies");
  const [layout, setLayout] = useState<LayoutMode>("tree");
  const [customParams, setCustomParams] = useState({
    mode: "dependencies" as QueryMode,
    nodeType: "Service",
    identifier: projectName,
    depth: 3,
  });
  const [selected, setSelected] = useState<TraversalNode | null>(null);

  const { data: projectDetail } = useProject(projectName);
  const repoUrl = projectDetail?.repositories?.[0]?.url ?? null;

  const isCustom = activeView === "custom";
  const presetView: ProjectGraphView | null = isCustom ? null : activeView;

  const projectGraph = useProjectGraph(projectName, presetView);

  const blastQuery = useBlastRadius(
    isCustom && customParams.mode === "blast-radius" ? customParams.nodeType : "",
    isCustom && customParams.mode === "blast-radius" ? customParams.identifier : "",
    customParams.depth,
  );
  const depsQuery = useDependencies(
    isCustom && customParams.mode === "dependencies" ? customParams.nodeType : "",
    isCustom && customParams.mode === "dependencies" ? customParams.identifier : "",
    customParams.depth,
  );

  const traversalResult = isCustom
    ? customParams.mode === "blast-radius"
      ? blastQuery.data
      : depsQuery.data
    : undefined;

  const isLoading = isCustom
    ? customParams.mode === "blast-radius" ? blastQuery.isLoading : depsQuery.isLoading
    : projectGraph.isLoading;

  const isError = isCustom
    ? customParams.mode === "blast-radius" ? blastQuery.isError : depsQuery.isError
    : projectGraph.isError;

  function handleCustomQuery(m: QueryMode, nt: string, id: string, d: number) {
    setCustomParams({ mode: m, nodeType: nt, identifier: id, depth: d });
    setSelected(null);
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", flex: 1, overflow: "hidden" }}>
      {/* View selector */}
      <div style={{ display: "flex", alignItems: "center", gap: 2, padding: "12px 24px", borderBottom: "1px solid var(--border)" }}>
        <div style={{ display: "flex", border: "1px solid var(--border)", borderRadius: 6, overflow: "hidden" }}>
          {VIEWS.map((v) => (
            <button
              key={v.id}
              type="button"
              onClick={() => { setActiveView(v.id); setSelected(null); }}
              style={activeView === v.id ? BTN_ACTIVE : BTN_INACTIVE}
            >
              {v.label}
            </button>
          ))}
        </div>
      </div>

      {/* Custom query bar */}
      {isCustom && (
        <div style={{ padding: "12px 24px", borderBottom: "1px solid var(--border)" }}>
          <QueryBar
            initialMode={customParams.mode}
            initialNodeType={customParams.nodeType}
            initialIdentifier={customParams.identifier}
            initialDepth={customParams.depth}
            onQuery={handleCustomQuery}
          />
        </div>
      )}

      {/* Canvas + inspector */}
      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
        <div style={{ flex: 1, position: "relative" }}>
          <GraphCanvas
            result={traversalResult}
            projectGraph={isCustom ? undefined : projectGraph.data}
            isLoading={isLoading}
            isError={isError}
            layout={layout}
            onLayoutChange={setLayout}
            onNodeSelect={setSelected}
          />
        </div>
        <NodeInspector node={selected} repoUrl={repoUrl} projectName={projectName} />
      </div>
    </div>
  );
}
