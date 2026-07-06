import type { CSSProperties } from "react";
import { useCallers } from "../api/hooks";
import type { TraversalNode } from "../api/types";
import { buildSourceUrl } from "../utils/sourceUrl";

interface Props {
  node: TraversalNode | null;
  repoUrl?: string | null;
  projectName?: string;
}

const PANEL: CSSProperties = {
  width: 280,
  minWidth: 280,
  borderLeft: "1px solid var(--border)",
  background: "var(--surface)",
  overflowY: "auto",
  fontSize: 12,
};

const SECTION_LABEL: CSSProperties = {
  fontSize: 10,
  fontWeight: 600,
  letterSpacing: 0.8,
  textTransform: "uppercase",
  color: "var(--muted)",
  margin: "0 0 8px",
};

const ROW: CSSProperties = {
  display: "flex",
  gap: 8,
  marginBottom: 5,
};

const KEY: CSSProperties = {
  color: "var(--muted)",
  flexShrink: 0,
  width: 90,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
};

function confidenceColor(c: number) {
  if (c >= 0.85) return "var(--healthy)";
  if (c >= 0.5) return "var(--warn)";
  return "var(--error)";
}

function fileToModuleName(file: string): string {
  return file.replace(/\.(py|ts|js|tsx|jsx)$/, "").replace(/\//g, ".");
}

function AncestryStrip({
  node,
  projectName,
}: {
  node: TraversalNode;
  projectName: string;
}) {
  const isCode = node.node_type === "Function" || node.node_type === "Class" || node.node_type === "Module";
  if (!isCode) return null;

  const file = (node.properties.file ?? node.properties.file_path) as string | undefined;
  const className = node.properties.class_name as string | undefined;

  const parts: string[] = [projectName];
  if (file) parts.push(fileToModuleName(file));
  if (node.node_type === "Function" && className) parts.push(className);
  if (node.node_type !== "Module") parts.push(node.identifier);

  return (
    <div style={{ padding: "10px 16px", borderBottom: "1px solid var(--border)", color: "var(--muted)", fontSize: 11, lineHeight: 1.6, wordBreak: "break-all" }}>
      {parts.join("  /  ")}
    </div>
  );
}

function CallersSection({
  identifier,
  file,
  repoUrl,
}: {
  identifier: string;
  file: string;
  repoUrl?: string | null;
}) {
  const { data: callers, isLoading } = useCallers(identifier, file);

  return (
    <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--border)" }}>
      <p style={SECTION_LABEL}>
        Callers{callers ? ` (${callers.length})` : ""}
      </p>
      {isLoading && <span style={{ color: "var(--muted)" }}>Loading…</span>}
      {callers && callers.length === 0 && (
        <span style={{ color: "var(--muted)" }}>Not called from any ingested code.</span>
      )}
      {callers?.map((c, i) => {
        const label = c.class_name ? `${c.class_name}.${c.name}` : c.name;
        const href = repoUrl ? buildSourceUrl(repoUrl, c.file, c.line_start) : null;
        return (
          <div key={i} style={{ marginBottom: 6 }}>
            <span style={{ fontFamily: "monospace", fontWeight: 600 }}>{label}</span>
            {" · "}
            {href ? (
              <a href={href} target="_blank" rel="noreferrer" style={{ color: "var(--muted)", fontSize: 11, textDecoration: "none" }}>
                {c.file}:{c.line_start}
              </a>
            ) : (
              <span style={{ color: "var(--muted)" }}>{c.file}:{c.line_start}</span>
            )}
          </div>
        );
      })}
    </div>
  );
}

export function NodeInspector({ node, repoUrl, projectName = "" }: Props) {
  const isFunction = node?.node_type === "Function";
  const fnFile = isFunction ? ((node?.properties?.file as string) ?? "") : "";

  if (!node) {
    return (
      <div style={{ ...PANEL, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--muted)" }}>
        Select a node to inspect
      </div>
    );
  }

  const file = (node.properties.file ?? node.properties.file_path) as string | undefined;
  const lineStart = node.properties.line_start as number | undefined;
  const lineEnd = node.properties.line_end as number | undefined;
  const sourceUrl: string | null =
    repoUrl != null && file != null
      ? buildSourceUrl(repoUrl, file, lineStart, lineEnd)
      : null;

  // Skip noisy properties already shown elsewhere
  const SKIP = new Set(["file", "file_path", "line_start", "line_end", "class_name", "embedding", "signature"]);
  const props = Object.entries(node.properties).filter(([k]) => !SKIP.has(k));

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

      {/* Ancestry breadcrumb */}
      <AncestryStrip node={node} projectName={projectName} />

      {/* Source link */}
      {sourceUrl !== null ? (
        <div style={{ padding: "10px 16px", borderBottom: "1px solid var(--border)" }}>
          <a
            href={sourceUrl}
            target="_blank"
            rel="noreferrer"
            style={{ color: "var(--accent)", fontSize: 12, textDecoration: "none", fontWeight: 500 }}
          >
            {String(file)}{lineStart != null ? `:${lineStart}` : ""}  →  View source
          </a>
        </div>
      ) : null}

      {/* Callers (Function nodes only) */}
      {isFunction && fnFile && (
        <CallersSection identifier={node.identifier} file={fnFile} repoUrl={repoUrl} />
      )}

      {/* Properties */}
      {props.length > 0 && (
        <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--border)" }}>
          <p style={SECTION_LABEL}>Properties</p>
          {props.map(([k, v]) => (
            <div key={k} style={ROW}>
              <span style={KEY}>{k}</span>
              <span style={{ wordBreak: "break-all" }}>{String(v ?? "—")}</span>
            </div>
          ))}
        </div>
      )}

      {/* Signature */}
      {node.properties.signature != null ? (
        <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--border)" }}>
          <p style={SECTION_LABEL}>Signature</p>
          <code style={{ fontSize: 11, color: "var(--text)", wordBreak: "break-all" }}>
            {String(node.properties.signature)}
          </code>
        </div>
      ) : null}

      {/* Path edges (custom traversal only) */}
      {node.path.length > 0 && (
        <div style={{ padding: "12px 16px" }}>
          <p style={SECTION_LABEL}>Path · {node.path.length} edge{node.path.length !== 1 ? "s" : ""}</p>
          {node.path.map((edge, i) => (
            <div key={i} style={{ marginBottom: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontFamily: "monospace", fontWeight: 600 }}>{edge.edge_type}</span>
                <span style={{ color: confidenceColor(edge.confidence) }}>
                  {(edge.confidence * 100).toFixed(0)}%
                </span>
              </div>
              <div style={{ color: "var(--muted)", marginTop: 2 }}>source: {edge.source}</div>
              {edge.evidence && <div style={{ color: "var(--muted)", marginTop: 2, fontStyle: "italic" }}>{edge.evidence}</div>}
              {edge.timestamp && <div style={{ color: "var(--border)", marginTop: 2 }}>{edge.timestamp.slice(0, 19)}</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
