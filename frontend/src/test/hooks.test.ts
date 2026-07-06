import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement } from "react";
import { useBlastRadius, useDependencies, useStatus } from "../api/hooks";
import type { TraversalResult, HealthStatus } from "../api/types";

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
