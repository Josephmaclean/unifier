import type { TraversalNode } from "../api/types";

const CONFIDENCE_COLOR: Record<string, string> = {
  high: "text-emerald-400",
  medium: "text-yellow-400",
  low: "text-red-400",
};

function confidenceLabel(c: number) {
  if (c >= 0.85) return "high";
  if (c >= 0.5) return "medium";
  return "low";
}

interface Props {
  node: TraversalNode | null;
}

export function NodeInspector({ node }: Props) {
  if (!node) {
    return (
      <div className="w-72 flex-shrink-0 border-l border-slate-700 bg-slate-900 p-4 text-slate-500 text-sm flex items-center justify-center">
        Select a node to inspect
      </div>
    );
  }

  return (
    <div className="w-72 flex-shrink-0 border-l border-slate-700 bg-slate-900 overflow-y-auto">
      {/* Header */}
      <div className="px-4 py-3 border-b border-slate-700">
        <div className="text-xs font-medium text-violet-400 uppercase tracking-wider">
          {node.node_type}
        </div>
        <div className="text-slate-100 font-semibold mt-0.5 break-all">
          {node.identifier}
        </div>
      </div>

      {/* Properties */}
      {Object.keys(node.properties).length > 0 && (
        <section className="px-4 py-3 border-b border-slate-700">
          <div className="text-xs text-slate-500 uppercase tracking-wider mb-2">
            Properties
          </div>
          {Object.entries(node.properties).map(([k, v]) => (
            <div key={k} className="flex gap-2 text-xs mb-1">
              <span className="text-slate-400 shrink-0 w-28 truncate">{k}</span>
              <span className="text-slate-200 break-all">
                {String(v ?? "—")}
              </span>
            </div>
          ))}
        </section>
      )}

      {/* Path / edges */}
      {node.path.length > 0 && (
        <section className="px-4 py-3">
          <div className="text-xs text-slate-500 uppercase tracking-wider mb-2">
            Path ({node.path.length} edge{node.path.length !== 1 ? "s" : ""})
          </div>
          {node.path.map((edge, i) => {
            const label = confidenceLabel(edge.confidence);
            return (
              <div key={i} className="mb-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-slate-300">
                    {edge.edge_type}
                  </span>
                  <span className={CONFIDENCE_COLOR[label]}>
                    {(edge.confidence * 100).toFixed(0)}%
                  </span>
                </div>
                <div className="text-slate-500 mt-0.5">
                  source: {edge.source}
                </div>
                {edge.evidence && (
                  <div className="text-slate-600 mt-0.5 italic">
                    {edge.evidence}
                  </div>
                )}
                {edge.timestamp && (
                  <div className="text-slate-700 mt-0.5">
                    {edge.timestamp.slice(0, 19)}
                  </div>
                )}
              </div>
            );
          })}
        </section>
      )}
    </div>
  );
}
