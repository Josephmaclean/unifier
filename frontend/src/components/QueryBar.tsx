import { useState } from "react";
import type { QueryMode } from "../api/types";

const NODE_TYPES = [
  "Service",
  "Function",
  "Class",
  "Module",
  "Library",
  "Resource",
  "Table",
  "Column",
  "TerraformRes",
  "Vulnerability",
];

interface Props {
  onQuery: (
    mode: QueryMode,
    nodeType: string,
    identifier: string,
    depth: number,
  ) => void;
}

export function QueryBar({ onQuery }: Props) {
  const [mode, setMode] = useState<QueryMode>("blast-radius");
  const [nodeType, setNodeType] = useState("Service");
  const [identifier, setIdentifier] = useState("");
  const [depth, setDepth] = useState(3);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!identifier.trim()) return;
    onQuery(mode, nodeType, identifier.trim(), depth);
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="flex items-center gap-3 px-4 py-3 bg-slate-900 border-b border-slate-700 flex-shrink-0"
    >
      {/* Mode toggle */}
      <div className="flex rounded-md overflow-hidden border border-slate-600 text-sm">
        {(["blast-radius", "dependencies"] as QueryMode[]).map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => setMode(m)}
            className={`px-3 py-1.5 transition-colors ${
              mode === m
                ? "bg-violet-600 text-white"
                : "text-slate-400 hover:text-white"
            }`}
          >
            {m === "blast-radius" ? "Blast Radius" : "Dependencies"}
          </button>
        ))}
      </div>

      {/* Node type */}
      <select
        value={nodeType}
        onChange={(e) => setNodeType(e.target.value)}
        className="bg-slate-800 border border-slate-600 text-slate-200 text-sm rounded px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-violet-500"
      >
        {NODE_TYPES.map((t) => (
          <option key={t}>{t}</option>
        ))}
      </select>

      {/* Identifier */}
      <input
        type="text"
        value={identifier}
        onChange={(e) => setIdentifier(e.target.value)}
        placeholder="identifier (e.g. payments-svc)"
        className="flex-1 bg-slate-800 border border-slate-600 text-slate-200 text-sm rounded px-3 py-1.5 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-violet-500"
      />

      {/* Depth */}
      <div className="flex items-center gap-2 text-sm text-slate-400">
        <span>depth</span>
        <input
          type="number"
          min={1}
          max={6}
          value={depth}
          onChange={(e) => setDepth(Number(e.target.value))}
          className="w-14 bg-slate-800 border border-slate-600 text-slate-200 rounded px-2 py-1.5 text-center focus:outline-none focus:ring-1 focus:ring-violet-500"
        />
      </div>

      <button
        type="submit"
        className="px-4 py-1.5 bg-violet-600 hover:bg-violet-500 text-white text-sm font-medium rounded transition-colors disabled:opacity-50"
        disabled={!identifier.trim()}
      >
        Query
      </button>
    </form>
  );
}
