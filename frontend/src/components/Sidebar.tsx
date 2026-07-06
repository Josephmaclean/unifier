import { NavLink } from "react-router-dom";
import { useProjects } from "../api/hooks";
import type { ProjectSummary } from "../api/types";

function HealthDot({ health }: { health: ProjectSummary["health"] }) {
  const color =
    health === "healthy"
      ? "var(--healthy)"
      : health === "degraded"
        ? "var(--error)"
        : "var(--muted)";
  return (
    <span
      style={{
        display: "inline-block",
        width: 7,
        height: 7,
        borderRadius: "50%",
        background: color,
        flexShrink: 0,
      }}
    />
  );
}

export function Sidebar() {
  const { data: projects = [], isLoading } = useProjects();

  return (
    <nav
      style={{
        width: 240,
        minWidth: 240,
        height: "100dvh",
        background: "var(--surface)",
        borderRight: "1px solid var(--border)",
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
      }}
    >
      {/* Logo */}
      <div
        style={{
          padding: "18px 20px 14px",
          borderBottom: "1px solid var(--border)",
          display: "flex",
          alignItems: "center",
          gap: 10,
        }}
      >
        <span style={{ fontSize: 18, fontWeight: 700, letterSpacing: -0.5 }}>
          ◆ Unifier
        </span>
      </div>

      {/* Projects section */}
      <div style={{ flex: 1, overflowY: "auto", padding: "12px 0" }}>
        <p
          style={{
            margin: "0 0 6px",
            padding: "0 20px",
            fontSize: 11,
            fontWeight: 600,
            letterSpacing: 0.8,
            textTransform: "uppercase",
            color: "var(--muted)",
          }}
        >
          Projects
        </p>

        {isLoading && (
          <p style={{ padding: "4px 20px", color: "var(--muted)", fontSize: 13 }}>
            Loading…
          </p>
        )}

        {!isLoading && projects.length === 0 && (
          <p style={{ padding: "4px 20px", color: "var(--muted)", fontSize: 13 }}>
            No projects yet.
          </p>
        )}

        {projects.map((p) => (
          <NavLink
            key={p.name}
            to={`/projects/${p.name}`}
            style={({ isActive }) => ({
              display: "flex",
              alignItems: "center",
              gap: 8,
              padding: "7px 20px",
              fontSize: 13,
              color: isActive ? "var(--text)" : "var(--muted)",
              background: isActive ? "rgba(255,255,255,0.06)" : "transparent",
              borderLeft: isActive
                ? "2px solid var(--accent)"
                : "2px solid transparent",
              transition: "background 0.1s, color 0.1s",
            })}
          >
            <HealthDot health={p.health} />
            <span style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {p.name}
            </span>
            {p.vuln_count > 0 && (
              <span
                style={{
                  fontSize: 10,
                  fontWeight: 600,
                  color: "var(--error)",
                  background: "rgba(239,68,68,0.15)",
                  borderRadius: 4,
                  padding: "1px 5px",
                }}
              >
                {p.vuln_count} vuln
              </span>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
