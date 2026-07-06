import type { TraversalNode } from "../api/types";

function confidenceColor(c: number) {
  if (c >= 0.85) return "var(--healthy)";
  if (c >= 0.5) return "var(--warn)";
  return "var(--error)";
}

interface Props {
  node: TraversalNode | null;
}

const PANEL: React.CSSProperties = {
  width: 272,
  minWidth: 272,
  borderLeft: "1px solid var(--border)",
  background: "var(--surface)",
  overflowY: "auto",
  fontSize: 12,
};

const SECTION_LABEL: React.CSSProperties = {
  fontSize: 10,
  fontWeight: 600,
  letterSpacing: 0.8,
  textTransform: "uppercase",
  color: "var(--muted)",
  marginBottom: 10,
};

export function NodeInspector({ node }: Props) {
  if (!node) {
    return (
      <div
        style={{
          ...PANEL,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "var(--muted)",
        }}
      >
        Select a node to inspect
      </div>
    );
  }

  return (
    <div style={PANEL}>
      {/* Header */}
      <div style={{ padding: "14px 16px", borderBottom: "1px solid var(--border)" }}>
        <div style={{ fontSize: 10, fontWeight: 600, letterSpacing: 0.8, textTransform: "uppercase", color: "var(--muted)" }}>
          {node.node_type}
        </div>
        <div style={{ fontWeight: 700, fontSize: 14, marginTop: 3, wordBreak: "break-all" }}>
          {node.identifier}
        </div>
      </div>

      {/* Properties */}
      {Object.keys(node.properties).length > 0 && (
        <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--border)" }}>
          <p style={{ ...SECTION_LABEL, margin: "0 0 10px" }}>Properties</p>
          {Object.entries(node.properties).map(([k, v]) => (
            <div key={k} style={{ display: "flex", gap: 8, marginBottom: 5 }}>
              <span style={{ color: "var(--muted)", flexShrink: 0, width: 100, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {k}
              </span>
              <span style={{ wordBreak: "break-all" }}>{String(v ?? "—")}</span>
            </div>
          ))}
        </div>
      )}

      {/* Path edges */}
      {node.path.length > 0 && (
        <div style={{ padding: "12px 16px" }}>
          <p style={{ ...SECTION_LABEL, margin: "0 0 10px" }}>
            Path · {node.path.length} edge{node.path.length !== 1 ? "s" : ""}
          </p>
          {node.path.map((edge, i) => (
            <div key={i} style={{ marginBottom: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontFamily: "monospace", fontWeight: 600 }}>{edge.edge_type}</span>
                <span style={{ color: confidenceColor(edge.confidence) }}>
                  {(edge.confidence * 100).toFixed(0)}%
                </span>
              </div>
              <div style={{ color: "var(--muted)", marginTop: 2 }}>source: {edge.source}</div>
              {edge.evidence && (
                <div style={{ color: "var(--muted)", marginTop: 2, fontStyle: "italic" }}>{edge.evidence}</div>
              )}
              {edge.timestamp && (
                <div style={{ color: "var(--border)", marginTop: 2 }}>{edge.timestamp.slice(0, 19)}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
