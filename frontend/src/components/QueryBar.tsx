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
  initialMode?: QueryMode;
  initialNodeType?: string;
  initialIdentifier?: string;
  initialDepth?: number;
  onQuery: (mode: QueryMode, nodeType: string, identifier: string, depth: number) => void;
}

const BTN_ACTIVE: React.CSSProperties = {
  background: "var(--accent)",
  color: "var(--bg)",
  padding: "5px 12px",
  border: "none",
  fontSize: 13,
  fontWeight: 600,
  cursor: "pointer",
};

const BTN_INACTIVE: React.CSSProperties = {
  background: "transparent",
  color: "var(--muted)",
  padding: "5px 12px",
  border: "none",
  fontSize: 13,
  cursor: "pointer",
};

const INPUT: React.CSSProperties = {
  background: "var(--surface)",
  border: "1px solid var(--border)",
  color: "var(--text)",
  borderRadius: 6,
  padding: "5px 10px",
  fontSize: 13,
  outline: "none",
};

export function QueryBar({
  initialMode = "blast-radius",
  initialNodeType = "Service",
  initialIdentifier = "",
  initialDepth = 3,
  onQuery,
}: Props) {
  const [mode, setMode] = useState<QueryMode>(initialMode);
  const [nodeType, setNodeType] = useState(initialNodeType);
  const [identifier, setIdentifier] = useState(initialIdentifier);
  const [depth, setDepth] = useState(initialDepth);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!identifier.trim()) return;
    onQuery(mode, nodeType, identifier.trim(), depth);
  }

  return (
    <form onSubmit={handleSubmit} style={{ display: "flex", alignItems: "center", gap: 10 }}>
      {/* Mode toggle */}
      <div
        style={{
          display: "flex",
          border: "1px solid var(--border)",
          borderRadius: 6,
          overflow: "hidden",
        }}
      >
        {(["blast-radius", "dependencies"] as QueryMode[]).map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => setMode(m)}
            style={mode === m ? BTN_ACTIVE : BTN_INACTIVE}
          >
            {m === "blast-radius" ? "Blast Radius" : "Dependencies"}
          </button>
        ))}
      </div>

      {/* Node type */}
      <select
        value={nodeType}
        onChange={(e) => setNodeType(e.target.value)}
        style={INPUT}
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
        placeholder="identifier (e.g. unifier)"
        style={{ ...INPUT, flex: 1 }}
      />

      {/* Depth */}
      <label style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--muted)", fontSize: 13 }}>
        depth
        <input
          type="number"
          min={1}
          max={6}
          value={depth}
          onChange={(e) => setDepth(Number(e.target.value))}
          style={{ ...INPUT, width: 52, textAlign: "center" }}
        />
      </label>

      <button
        type="submit"
        disabled={!identifier.trim()}
        style={{
          background: "var(--accent)",
          color: "var(--bg)",
          border: "none",
          borderRadius: 6,
          padding: "5px 16px",
          fontSize: 13,
          fontWeight: 600,
          opacity: identifier.trim() ? 1 : 0.4,
        }}
      >
        Query
      </button>
    </form>
  );
}
