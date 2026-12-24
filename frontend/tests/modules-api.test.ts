import { afterEach, describe, expect, it, vi } from "vitest";

import { modulesApi } from "@/lib/modules-api";

describe("modulesApi typed client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("calls content analyzer, calendar, discovery, and mcp endpoints cleanly", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ content_type: "REEL", strengths: [], weaknesses: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ items: [], counts: { total: 0, draft: 0, planned: 0, scheduled: 0, published: 0 }, publishing_supported: false, publishing_notice: "" }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ items: [], total: 0, broad_search_supported: false, limitation_notice: "" }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ server_name: "CreatorMitra MCP", status: "healthy", registered_tools_count: 7 }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      );

    vi.stubGlobal("fetch", fetchMock);

    await modulesApi.analyzeContent({ caption: "5 AI tools #aitools", content_type: "REEL" }, "/api/v1");
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/intelligence/analyze-content");

    await modulesApi.listCalendarEntries({ creator_profile_id: "cp-1", status: "planned" }, "/api/v1");
    expect(fetchMock.mock.calls[1]?.[0]).toBe(
      "/api/v1/calendar/entries?creator_profile_id=cp-1&status=planned"
    );

    await modulesApi.searchDiscovery({ q: "tech", min_followers: 1000 }, "/api/v1");
    expect(fetchMock.mock.calls[2]?.[0]).toBe(
      "/api/v1/discovery/search?q=tech&min_followers=1000"
    );

    await modulesApi.getMcpStatus("/api/v1");
    expect(fetchMock.mock.calls[3]?.[0]).toBe("/api/v1/mcp/status");
  });
});
