import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "@/components/ui/Toast";
import { DashboardPage } from "@/pages/DashboardPage";

describe("DashboardPage", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/api/stats/summary")) {
          return new Response(
            JSON.stringify({
              total_queries: 1250,
              blocked_queries: 312,
              cached_queries: 600,
              allowed_queries: 338,
              error_queries: 0,
              blocked_pct: 25.0,
              cache_hit_pct: 48.0,
              avg_latency_ms: 1.42,
              blocklist_size: 120000,
              paused_until: null,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
  });

  it("renders KPI cards from mocked API summary", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <DashboardPage />
        </ToastProvider>
      </QueryClientProvider>,
    );

    expect((await screen.findAllByText("1,250")).length).toBeGreaterThanOrEqual(1);
    expect((await screen.findAllByText("25.0%")).length).toBeGreaterThanOrEqual(1);
    expect((await screen.findAllByText("48.0%")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Processed Frames")).toBeInTheDocument();
    expect(screen.getByText("Null-Routed Traffic")).toBeInTheDocument();
  });
});
