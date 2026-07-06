import { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { QueryBar } from "./components/QueryBar";
import { GraphCanvas } from "./components/GraphCanvas";
import { NodeInspector } from "./components/NodeInspector";
import { useBlastRadius, useDependencies, useStatus } from "./api/hooks";
import type { QueryMode, TraversalNode } from "./api/types";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
});

interface QueryParams {
  mode: QueryMode;
  nodeType: string;
  identifier: string;
  depth: number;
}

function GraphApp() {
  const [params, setParams] = useState<QueryParams | null>(null);
  const [selected, setSelected] = useState<TraversalNode | null>(null);
  const { data: health } = useStatus();

  const blastRadius = useBlastRadius(
    params?.mode === "blast-radius" ? (params.nodeType ?? "") : "",
    params?.mode === "blast-radius" ? (params.identifier ?? "") : "",
    params?.depth ?? 3,
  );

  const dependencies = useDependencies(
    params?.mode === "dependencies" ? (params.nodeType ?? "") : "",
    params?.mode === "dependencies" ? (params.identifier ?? "") : "",
    params?.depth ?? 3,
  );

  const active = params?.mode === "blast-radius" ? blastRadius : dependencies;

  function handleQuery(
    mode: QueryMode,
    nodeType: string,
    identifier: string,
    depth: number,
  ) {
    setSelected(null);
    setParams({ mode, nodeType, identifier, depth });
  }

  return (
    <div className="flex flex-col h-full">
      {/* Top bar */}
      <header className="flex items-center justify-between px-4 py-2 bg-slate-950 border-b border-slate-800 flex-shrink-0">
        <span className="text-slate-200 font-semibold tracking-tight">
          Unifier
        </span>
        <span
          className={`text-xs px-2 py-0.5 rounded-full ${
            health?.status === "ok"
              ? "bg-emerald-900 text-emerald-400"
              : "bg-slate-800 text-slate-500"
          }`}
        >
          {health?.status ?? "connecting…"}
        </span>
      </header>

      <QueryBar onQuery={handleQuery} />

      {/* Main content */}
      <div className="flex flex-1 overflow-hidden">
        <GraphCanvas
          result={active.data}
          isLoading={active.isLoading}
          error={active.error}
          onNodeSelect={setSelected}
        />
        <NodeInspector node={selected} />
      </div>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <GraphApp />
    </QueryClientProvider>
  );
}
