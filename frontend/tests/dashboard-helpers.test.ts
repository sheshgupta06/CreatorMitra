import { describe, expect, it } from "vitest";

import type {
  CreatorMediaItem,
  PerformanceSnapshotItem,
  ProvenanceMetadata,
} from "../src/lib/creator-data-types";
import {
  computeHalfPeriodDeltaPct,
  deriveDashboardKpis,
  extractTopHashtags,
  formatCompactMetric,
  formatDurationSeconds,
  getDateRangeBounds,
} from "../src/lib/dashboard-helpers";

const PROVENANCE: ProvenanceMetadata = {
  source_type: "public_research",
  source_id: "src-1",
  external_source_ref: "HIKERAPI_PUBLIC",
  collected_at: "2026-12-20T00:00:00Z",
  license_reference: "public",
  data_freshness: "fresh",
  is_synthetic: false,
  is_public_research: true,
};

function makeSnapshot(
  date: string,
  reach: number | null,
  likes: number | null,
  comments: number | null
): PerformanceSnapshotItem {
  return {
    id: `snap-${date}`,
    creator_profile_id: "creator-1",
    media_id: null,
    snapshot_date: date,
    followers_count: 253,
    views: null,
    reach,
    likes,
    comments,
    shares: null,
    saves: null,
    total_interactions: null,
    engagement_rate_by_reach: null,
    provenance: PROVENANCE,
    created_at: "2026-12-20T00:00:00Z",
    updated_at: "2026-12-20T00:00:00Z",
  };
}

describe("dashboard-helpers", () => {
  it("formats compact metrics and preserves null as unavailable", () => {
    expect(formatCompactMetric(null)).toBeNull();
    expect(formatCompactMetric(undefined)).toBeNull();
    expect(formatCompactMetric(253)).toBe("253");
    expect(formatCompactMetric(1842)).toBe("1,842");
    expect(formatCompactMetric(12400)).toBe("12.4K");
    expect(formatCompactMetric(2_500_000)).toBe("2.5M");
  });

  it("formats video durations cleanly", () => {
    expect(formatDurationSeconds(null)).toBeNull();
    expect(formatDurationSeconds(28)).toBe("0:28");
    expect(formatDurationSeconds(95)).toBe("1:35");
  });

  it("computes date range bounds and omits bounds for all-time", () => {
    const fixedNow = new Date("2026-12-20T10:00:00Z");
    expect(getDateRangeBounds("all", fixedNow)).toEqual({});
    expect(getDateRangeBounds("7d", fixedNow)).toEqual({
      startDate: "2026-12-13",
      endDate: "2026-12-20",
    });
  });

  it("never invents KPI values or growth percentages when data is missing", () => {
    const kpis = deriveDashboardKpis({
      followersCount: null,
      snapshots: [],
      summaryReach: null,
      summaryLikes: null,
      summaryComments: null,
      mediaItems: [],
      growth: null,
    });

    expect(kpis).toEqual({
      followers: { value: null, deltaPct: null },
      reach: { value: null, deltaPct: null },
      likes: { value: null, deltaPct: null },
      comments: { value: null, deltaPct: null },
    });
  });

  it("computes half-period delta only when >= 2 valid snapshots exist", () => {
    expect(
      computeHalfPeriodDeltaPct([makeSnapshot("2026-12-01", 1000, 100, 10)], (s) => s.reach)
    ).toBeNull();

    const delta = computeHalfPeriodDeltaPct(
      [
        makeSnapshot("2026-12-01", 1000, 100, 10),
        makeSnapshot("2026-12-08", 1500, 120, 15),
      ],
      (s) => s.reach
    );
    expect(delta).toBe(50);
  });

  it("extracts top hashtags from creator media items", () => {
    const media: CreatorMediaItem[] = [
      {
        id: "m1",
        creator_profile_id: "c1",
        import_job_id: null,
        external_media_id: "ext-1",
        shortcode: "abc",
        dedup_key: "k1",
        media_type: "VIDEO",
        media_product_type: "REELS",
        caption: "AI tools",
        hashtags: ["aitools", "#productivity", "#aitools"],
        permalink: null,
        video_duration_seconds: 28,
        published_at: "2026-12-16T10:00:00Z",
        metrics: null,
        provenance: PROVENANCE,
        created_at: "2026-12-16T10:00:00Z",
        updated_at: "2026-12-16T10:00:00Z",
      },
    ];

    expect(extractTopHashtags(media, 3)).toEqual(["#aitools", "#productivity"]);
  });
});
