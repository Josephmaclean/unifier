import { NavLink, useLocation, useParams } from "react-router-dom";
import { GraphTab } from "./GraphTab";
import { OverviewTab } from "./OverviewTab";

const TAB_BASE: React.CSSProperties = {
  padding: "8px 16px",
  fontSize: 13,
  fontWeight: 500,
  border: "none",
  background: "transparent",
  cursor: "pointer",
  borderBottom: "2px solid transparent",
  color: "var(--muted)",
  textDecoration: "none",
  display: "inline-block",
};

const TAB_ACTIVE: React.CSSProperties = {
  ...TAB_BASE,
  color: "var(--text)",
  borderBottomColor: "var(--accent)",
};

export function ProjectDetail() {
  const { name = "" } = useParams<{ name: string }>();
  const { pathname } = useLocation();
  const isGraph = pathname.endsWith("/graph");

  return (
    <div style={{ display: "flex", flexDirection: "column", flex: 1, overflow: "hidden" }}>
      {/* Header */}
      <div style={{ borderBottom: "1px solid var(--border)", padding: "16px 32px 0" }}>
        <h1 style={{ margin: "0 0 12px", fontSize: 18, fontWeight: 700 }}>{name}</h1>
        <div style={{ display: "flex", gap: 4 }}>
          <NavLink
            to={`/projects/${name}`}
            end
            style={({ isActive }) => (isActive ? TAB_ACTIVE : TAB_BASE)}
          >
            Overview
          </NavLink>
          <NavLink
            to={`/projects/${name}/graph`}
            style={({ isActive }) => (isActive ? TAB_ACTIVE : TAB_BASE)}
          >
            Graph
          </NavLink>
        </div>
      </div>

      {/* Tab content */}
      <div style={{ flex: 1, overflow: "auto", display: "flex", flexDirection: "column" }}>
        {isGraph ? <GraphTab projectName={name} /> : <OverviewTab name={name} />}
      </div>
    </div>
  );
}
