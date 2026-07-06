import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement } from "react";
import { useBlastRadius, useDependencies, useProject, useProjectHealth, useProjects, useStatus } from "../api/hooks";
import type { HealthStatus, ProjectDetail, ProjectHealthStatus, ProjectSummary, TraversalResult } from "../api/types";

function wrapper(qc: QueryClient) {
  return ({ children }: { children: React.ReactNode }) =>
    createElement(QueryClientProvider, { client: qc }, children);
}

const MOCK_RESULT: TraversalResult = {
  query_node: { type: "Service", identifier: "payments" },
  results: [
    {
      node_type: "Library",
      identifier: "requests",
      properties: { version: "2.28.0" },
      path: [
        {
          edge_type: "DEPENDS_ON",
          source: "lockfile",
          confidence: 1.0,
          evidence: "direct dep",
          timestamp: "2026-07-06T00:00:00",
        },
      ],
    },
  ],
  total_nodes_traversed: 1,
  edges_below_threshold: 0,
};

const MOCK_HEALTH: HealthStatus = { status: "ok" };

const MOCK_PROJECT_SUMMARY: ProjectSummary = {
  name: "unifier",
  team: "platform-eng",
  tier: "critical",
  health: "unknown",
  healthcheck_url: null,
  repo_count: 1,
  library_count: 112,
  vuln_count: 1,
};

const MOCK_PROJECT_DETAIL: ProjectDetail = {
  name: "unifier",
  team: "platform-eng",
  tier: "critical",
  language: "python",
  healthcheck_url: null,
  repositories: [{ type: "backend", url: "https://github.com/org/unifier", state: null }],
  resources: [],
  stats: {
    library_count: 112,
    direct_count: 30,
    transitive_count: 82,
    vuln_count: 1,
    function_count: 50,
    module_count: 10,
  },
  last_ingested: "",
};

const MOCK_PROJECT_HEALTH: ProjectHealthStatus[] = [
  { url: "http://localhost:8000/health", status: "healthy", status_code: 200 },
];

describe("useBlastRadius", () => {
  let qc: QueryClient;

  beforeEach(() => {
    qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches blast-radius result", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => MOCK_RESULT,
    } as Response);

    const { result } = renderHook(
      () => useBlastRadius("Service", "payments", 3),
      { wrapper: wrapper(qc) },
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.total_nodes_traversed).toBe(1);
    expect(result.current.data?.results[0].identifier).toBe("requests");
  });

  it("is disabled when identifier is empty", () => {
    const { result } = renderHook(() => useBlastRadius("Service", "", 3), {
      wrapper: wrapper(qc),
    });
    expect(result.current.fetchStatus).toBe("idle");
  });

  it("returns error on non-ok response", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce({
      ok: false,
      status: 404,
      statusText: "Not Found",
    } as Response);

    const { result } = renderHook(
      () => useBlastRadius("Service", "missing", 3),
      { wrapper: wrapper(qc) },
    );
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error?.message).toMatch("404");
  });
});

describe("useDependencies", () => {
  let qc: QueryClient;

  beforeEach(() => {
    qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches dependencies result", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => MOCK_RESULT,
    } as Response);

    const { result } = renderHook(
      () => useDependencies("Service", "payments", 2),
      { wrapper: wrapper(qc) },
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.query_node.identifier).toBe("payments");
  });

  it("is disabled when nodeType is empty", () => {
    const { result } = renderHook(() => useDependencies("", "payments", 3), {
      wrapper: wrapper(qc),
    });
    expect(result.current.fetchStatus).toBe("idle");
  });
});

describe("useStatus", () => {
  let qc: QueryClient;

  beforeEach(() => {
    qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches health status", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => MOCK_HEALTH,
    } as Response);

    const { result } = renderHook(() => useStatus(), {
      wrapper: wrapper(qc),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.status).toBe("ok");
  });
});

describe("useProjects", () => {
  let qc: QueryClient;

  beforeEach(() => {
    qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches project list", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => [MOCK_PROJECT_SUMMARY],
    } as Response);

    const { result } = renderHook(() => useProjects(), { wrapper: wrapper(qc) });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.[0].name).toBe("unifier");
    expect(result.current.data?.[0].library_count).toBe(112);
  });
});

describe("useProject", () => {
  let qc: QueryClient;

  beforeEach(() => {
    qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches project detail", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => MOCK_PROJECT_DETAIL,
    } as Response);

    const { result } = renderHook(() => useProject("unifier"), { wrapper: wrapper(qc) });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.stats.library_count).toBe(112);
    expect(result.current.data?.repositories[0].type).toBe("backend");
  });

  it("is disabled when name is empty", () => {
    const { result } = renderHook(() => useProject(""), { wrapper: wrapper(qc) });
    expect(result.current.fetchStatus).toBe("idle");
  });
});

describe("useProjectHealth", () => {
  let qc: QueryClient;

  beforeEach(() => {
    qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches project health", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => MOCK_PROJECT_HEALTH,
    } as Response);

    const { result } = renderHook(() => useProjectHealth("unifier"), { wrapper: wrapper(qc) });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.[0].status).toBe("healthy");
  });
});
