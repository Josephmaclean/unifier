import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Sidebar } from "./components/Sidebar";
import { ProjectDetail } from "./components/ProjectDetail";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
});

function ProjectsIndex() {
  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        flexDirection: "column",
        gap: 12,
        color: "var(--muted)",
      }}
    >
      <span style={{ fontSize: 32 }}>◆</span>
      <p style={{ margin: 0, fontSize: 14 }}>Select a project from the sidebar.</p>
      <p style={{ margin: 0, fontSize: 12 }}>
        No projects? Run{" "}
        <code
          style={{
            background: "var(--surface)",
            border: "1px solid var(--border)",
            borderRadius: 4,
            padding: "2px 6px",
            fontFamily: "monospace",
          }}
        >
          uv run python -m cli.main ingest --repo .
        </code>
      </p>
    </div>
  );
}

function Layout() {
  return (
    <>
      <Sidebar />
      <main style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        <Routes>
          <Route path="/" element={<Navigate to="/projects" replace />} />
          <Route path="/projects" element={<ProjectsIndex />} />
          <Route path="/projects/:name" element={<ProjectDetail />} />
          <Route path="/projects/:name/graph" element={<ProjectDetail />} />
        </Routes>
      </main>
    </>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Layout />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
