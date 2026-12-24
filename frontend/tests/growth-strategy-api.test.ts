import { afterEach, describe, expect, it, vi } from "vitest";

import { growthStrategyApi } from "@/lib/growth-strategy-api";

describe("growthStrategyApi typed client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("queries latest strategy, recommendations, content ideas, and action plans with provenance params", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ strategy_id: "st-1", version_number: 1 }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ items: [], pagination: { page: 1 } }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ items: [], pagination: { page: 1 } }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ plans: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      );
    vi.stubGlobal("fetch", fetchMock);

    await growthStrategyApi.getLatestStrategy(
      { creator_id: "cp-1", source_type: "user_upload" },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      "/api/v1/growth-strategy?creator_id=cp-1&source_type=user_upload"
    );

    await growthStrategyApi.listRecommendations(
      {
        strategy_id: "st-1",
        category: "reel_optimization",
        priority: "high",
        page: 2,
        page_size: 10,
      },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[1]?.[0]).toBe(
      "/api/v1/growth-strategy/recommendations?strategy_id=st-1&category=reel_optimization&priority=high&page=2&page_size=10"
    );

    await growthStrategyApi.listContentIdeas(
      { creator_id: "cp-1", format_type: "REEL", content_category: "Productivity" },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[2]?.[0]).toBe(
      "/api/v1/growth-strategy/content-ideas?creator_id=cp-1&format_type=REEL&content_category=Productivity"
    );

    await growthStrategyApi.getActionPlan(
      { strategy_id: "st-1", plan_horizon: "7_day" },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[3]?.[0]).toBe(
      "/api/v1/growth-strategy/action-plan?strategy_id=st-1&plan_horizon=7_day"
    );
  });

  it("sends X-CSRF-Token on POST and PATCH growth strategy mutations", async () => {
    vi.stubGlobal("document", {
      cookie: "cm_csrf_token=csrf-growth-test-token",
    });

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ strategy_id: "st-1", version_number: 2 }), {
          status: 201,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: "task-1", status: "completed" }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: "rec-1", feedback: { status: "helpful" } }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      );
    vi.stubGlobal("fetch", fetchMock);

    await growthStrategyApi.generateStrategy(
      { creator_id: "cp-1", source_type: "synthetic_demo", idea_count: 3 },
      "/api/v1"
    );
    const call0Init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/growth-strategy/generate");
    expect(call0Init.method).toBe("POST");
    expect((call0Init.headers as Record<string, string>)["X-CSRF-Token"]).toBe(
      "csrf-growth-test-token"
    );

    await growthStrategyApi.updateTaskStatus("task-1", "completed", "/api/v1");
    const call1Init = fetchMock.mock.calls[1]?.[1] as RequestInit;
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/v1/growth-strategy/tasks/task-1");
    expect(call1Init.method).toBe("PATCH");
    expect((call1Init.headers as Record<string, string>)["X-CSRF-Token"]).toBe(
      "csrf-growth-test-token"
    );

    await growthStrategyApi.submitRecommendationFeedback(
      "rec-1",
      { helpful: true, status: "helpful", comment: "Clear action" },
      "/api/v1"
    );
    const call2Init = fetchMock.mock.calls[2]?.[1] as RequestInit;
    expect(fetchMock.mock.calls[2]?.[0]).toBe(
      "/api/v1/growth-strategy/recommendations/rec-1/feedback"
    );
    expect(call2Init.method).toBe("POST");
    expect((call2Init.headers as Record<string, string>)["X-CSRF-Token"]).toBe(
      "csrf-growth-test-token"
    );
  });
});
