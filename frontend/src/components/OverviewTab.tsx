import { useProject, useProjectHealth } from "../api/hooks";

const REPO_TYPE_LABEL: Record<string, string> = {
  backend: "Backend",
  frontend: "Frontend",
  infrastructure: "Infrastructure",
  "data-pipeline": "Data Pipeline",
  mobile: "Mobile",
  library: "Library",
};

function Card({ children, title }: { children: React.ReactNode; title: string }) {
  return (
    <div
      style={{
        background: "var(--surface)",
        border: "1px solid var(--border)",
        borderRadius: 8,
        padding: 20,
      }}
    >
      <p
        style={{
          margin: "0 0 14px",
          fontSize: 11,
          fontWeight: 600,
          letterSpacing: 0.8,
          textTransform: "uppercase",
          color: "var(--muted)",
        }}
      >
        {title}
      </p>
      {children}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const color =
    status === "healthy"
      ? "var(--healthy)"
      : status === "degraded"
        ? "var(--error)"
        : "var(--muted)";
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 5,
        fontSize: 12,
        color,
      }}
    >
      <span
        style={{
          width: 8,
          height: 8,
          borderRadius: "50%",
          background: color,
          display: "inline-block",
        }}
      />
      {status}
    </span>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
      <span style={{ fontSize: 24, fontWeight: 700 }}>{value}</span>
      <span style={{ fontSize: 12, color: "var(--muted)" }}>{label}</span>
    </div>
  );
}

export function OverviewTab({ name }: { name: string }) {
  const { data: project, isLoading, isError } = useProject(name);
  const { data: health = [] } = useProjectHealth(name);

  if (isLoading) {
    return (
      <p style={{ color: "var(--muted)", padding: 32 }}>Loading…</p>
    );
  }

  if (isError || !project) {
    return (
      <p style={{ color: "var(--error)", padding: 32 }}>
        Failed to load project.
      </p>
    );
  }

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "1fr 1fr",
        gap: 16,
        padding: 32,
        maxWidth: 900,
      }}
    >
      {/* Health */}
      <Card title="Health">
        {health.length === 0 || !project.healthcheck_url ? (
          <p style={{ color: "var(--muted)", margin: 0, fontSize: 13 }}>
            No healthcheck configured.
          </p>
        ) : (
          health.map((h) => (
            <div key={h.url} style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ color: "var(--muted)", fontSize: 12, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 220 }}>
                {h.url}
              </span>
              <StatusBadge status={h.status} />
            </div>
          ))
        )}
      </Card>

      {/* Dependencies */}
      <Card title="Dependencies">
        <div style={{ display: "flex", gap: 24 }}>
          <Stat label="Libraries" value={project.stats.library_count} />
          <Stat label="Functions" value={project.stats.function_count} />
          <Stat label="Modules" value={project.stats.module_count} />
          {project.stats.vuln_count > 0 && (
            <Stat
              label="Vulnerabilities"
              value={project.stats.vuln_count}
            />
          )}
        </div>
        {project.stats.vuln_count > 0 && (
          <p style={{ margin: "12px 0 0", fontSize: 12, color: "var(--error)" }}>
            ⚠ {project.stats.vuln_count} known vulnerabilities detected
          </p>
        )}
      </Card>

      {/* Repositories */}
      <Card title="Repositories">
        {project.repositories.length === 0 ? (
          <p style={{ color: "var(--muted)", margin: 0, fontSize: 13 }}>None declared.</p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {project.repositories.map((r) => (
              <div key={r.url} style={{ display: "flex", flexDirection: "column", gap: 3 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span
                    style={{
                      fontSize: 10,
                      fontWeight: 600,
                      letterSpacing: 0.5,
                      textTransform: "uppercase",
                      color: "var(--muted)",
                      background: "var(--border)",
                      borderRadius: 4,
                      padding: "1px 6px",
                    }}
                  >
                    {REPO_TYPE_LABEL[r.type] ?? r.type}
                  </span>
                  {r.state && (
                    <span style={{ fontSize: 10, color: "var(--muted)" }}>
                      + tfstate
                    </span>
                  )}
                </div>
                <a
                  href={r.url}
                  target="_blank"
                  rel="noreferrer"
                  style={{ fontSize: 12, color: "var(--muted)", wordBreak: "break-all" }}
                >
                  {r.url}
                </a>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Resources */}
      <Card title="Resources">
        {project.resources.length === 0 ? (
          <p style={{ color: "var(--muted)", margin: 0, fontSize: 13 }}>None declared.</p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {project.resources.map((r) => (
              <div key={r.identifier} style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span
                  style={{
                    fontSize: 10,
                    fontWeight: 600,
                    textTransform: "uppercase",
                    color: "var(--muted)",
                    background: "var(--border)",
                    borderRadius: 4,
                    padding: "1px 6px",
                    letterSpacing: 0.5,
                  }}
                >
                  {r.type}
                </span>
                <span style={{ fontSize: 13 }}>{r.identifier}</span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
