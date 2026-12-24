import { afterEach, describe, expect, it, vi } from "vitest";

import { creatorDataApi } from "@/lib/creator-data-api";

describe("creatorDataApi typed contracts", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("serializes filters cleanly and preserves NULL metrics without zero fabrication", async () => {
    vi.stubGlobal("document", { cookie: "cm_csrf_token=csrf_creator_1" } as unknown as Document);
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            creator_profile_id: "cp-1",
            source_type: "user_upload",
            items: [
              {
                id: "m-1",
                creator_profile_id: "cp-1",
                import_job_id: null,
                external_media_id: "ext-1",
                shortcode: null,
                dedup_key: "ext:ext-1",
                media_type: "VIDEO",
                media_product_type: "REELS",
                caption: "Demo caption",
                hashtags: ["#ai"],
                permalink: null,
                video_duration_seconds: null,
                published_at: "2026-12-01T10:00:00Z",
                metrics: {
                  id: "mm-1",
                  media_id: "m-1",
                  views: 1200,
                  reach: null,
                  likes: 90,
                  comments: 10,
                  shares: null,
                  saves: null,
                  total_interactions: null,
                  engagement_rate_by_reach: null,
                  save_rate: null,
                  availability_notes: { reach: "unavailable_in_user_upload" },
                  provenance: {
                    source_type: "user_upload",
                    source_id: "src-1",
                    external_source_ref: "ext-1",
                    collected_at: "2026-12-01T10:05:00Z",
                    license_reference: "user_authorized_export",
                    data_freshness: "user_uploaded_snapshot",
                    is_synthetic: false,
                    is_public_research: false,
                  },
                  created_at: "2026-12-01T10:05:00Z",
                  updated_at: "2026-12-01T10:05:00Z",
                },
                provenance: {
                  source_type: "user_upload",
                  source_id: "src-1",
                  external_source_ref: "ext-1",
                  collected_at: "2026-12-01T10:05:00Z",
                  license_reference: "user_authorized_export",
                  data_freshness: "user_uploaded_snapshot",
                  is_synthetic: false,
                  is_public_research: false,
                },
                created_at: "2026-12-01T10:05:00Z",
                updated_at: "2026-12-01T10:05:00Z",
              },
            ],
            pagination: { page: 2, page_size: 10, total_items: 11, total_pages: 2 },
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            id: "cp-1",
            social_account_id: null,
            import_job_id: null,
            username: "maya_creator",
            display_name: "Maya",
            bio: "AI Educator",
            profile_picture_url: null,
            account_type: "creator",
            followers_count: null,
            following_count: null,
            media_count: null,
            detected_niche: "AI & Tech",
            detected_category: "tech",
            categories: [],
            provenance: {
              source_type: "user_upload",
              source_id: "src-1",
              external_source_ref: null,
              collected_at: "2026-12-01T10:05:00Z",
              license_reference: "user_authorized_export",
              data_freshness: "user_uploaded_snapshot",
              is_synthetic: false,
              is_public_research: false,
            },
            created_at: "2026-12-01T10:05:00Z",
            updated_at: "2026-12-01T10:05:00Z",
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      );
    vi.stubGlobal("fetch", fetchMock);

    const mediaRes = await creatorDataApi.listCreatorMedia(
      "cp-1",
      { page: 2, page_size: 10, media_type: "VIDEO", media_product_type: "REELS" },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      "/api/v1/creators/cp-1/media?page=2&page_size=10&media_type=VIDEO&media_product_type=REELS"
    );
    expect(mediaRes.items[0]?.metrics?.reach).toBeNull();
    expect(mediaRes.items[0]?.metrics?.saves).toBeNull();

    const updated = await creatorDataApi.updateMyCreatorProfile(
      { detected_niche: "AI & Tech" },
      "/api/v1"
    );
    const patchOpts = fetchMock.mock.calls[1]?.[1];
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/v1/creators/me");
    expect(patchOpts?.method).toBe("PATCH");
    expect((patchOpts?.headers as Record<string, string>)["X-CSRF-Token"]).toBe("csrf_creator_1");
    expect(updated.followers_count).toBeNull();
  });

  it("constructs performance and audience-insights URLs cleanly", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            creator_profile_id: "cp-1",
            source_type: "user_upload",
            summary: {
              snapshots_count: 0,
              total_views: null,
              total_reach: null,
              total_likes: null,
              total_comments: null,
              total_shares: null,
              total_saves: null,
              avg_engagement_rate_by_reach: null,
            },
            items: [],
            pagination: { page: 1, page_size: 30, total_items: 0, total_pages: 0 },
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            creator_profile_id: "cp-1",
            source_type: "instagram_api",
            items: [],
            pagination: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      );
    vi.stubGlobal("fetch", fetchMock);

    await creatorDataApi.getCreatorPerformance(
      "cp-1",
      { start_date: "2026-12-01", end_date: "2026-12-10", page: 1, page_size: 30 },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      "/api/v1/creators/cp-1/performance?page=1&page_size=30&start_date=2026-12-01&end_date=2026-12-10"
    );

    await creatorDataApi.getCreatorAudienceInsights(
      "cp-1",
      { breakdown_type: "age_gender", period: "lifetime" },
      "/api/v1"
    );
    expect(fetchMock.mock.calls[1]?.[0]).toBe(
      "/api/v1/creators/cp-1/audience-insights?breakdown_type=age_gender&period=lifetime"
    );
  });
});
