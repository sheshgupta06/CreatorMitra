import { afterEach, describe, expect, it, vi } from "vitest";

import { intelligenceApi } from "@/lib/intelligence-api";

describe("intelligenceApi typed client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("queries intelligence endpoints with creator_id, source_type, and date filters", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ creator_profile_id: "cp-1", overall_score: null }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ creator_profile_id: "cp-1", ranked_items: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      );
    vi.stubGlobal("fetch", fetchMock);

    await intelligenceApi.getCreatorScore(
      {
        creator_id: "cp-1",
        source_type: "synthetic_demo",
        start_date: "2026-11-01",
        end_date: "2026-12-15",
      },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      "/api/v1/intelligence/creator-score?creator_id=cp-1&source_type=synthetic_demo&start_date=2026-11-01&end_date=2026-12-15"
    );

    await intelligenceApi.getContentPerformance(
      { creator_id: "cp-1", page: 2, page_size: 5 },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[1]?.[0]).toBe(
      "/api/v1/intelligence/content-performance?creator_id=cp-1&page=2&page_size=5"
    );
  });
});
