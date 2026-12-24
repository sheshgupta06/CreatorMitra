import type { CreatorMediaItem, PerformanceSnapshotItem } from "./creator-data-types";
import type { GrowthAnalysisResponse } from "./intelligence-types";

export type DashboardDateRange = "7d" | "30d" | "90d" | "all";

export const DATE_RANGE_OPTIONS: ReadonlyArray<{
  value: DashboardDateRange;
  label: string;
}> = [
  { value: "7d", label: "Last 7 Days" },
  { value: "30d", label: "Last 30 Days" },
  { value: "90d", label: "Last 90 Days" },
  { value: "all", label: "All Time" },
];

/**
 * Compute ISO YYYY-MM-DD start/end bounds for a dashboard date range.
 * Returns undefined bounds for "all".
 */
export function getDateRangeBounds(
  range: DashboardDateRange,
  now: Date = new Date()
): { startDate?: string; endDate?: string } {
  if (range === "all") {
    return {};
  }
  const days = range === "7d" ? 7 : range === "30d" ? 30 : 90;
  const end = new Date(now);
  const start = new Date(now);
  start.setDate(start.getDate() - days);

  return {
    startDate: start.toISOString().slice(0, 10),
    endDate: end.toISOString().slice(0, 10),
  };
}

/**
 * Format large counts compactly (e.g. 12400 -> "12.4K", 253 -> "253").
 * Returns null if the metric is missing so callers can show "Data unavailable".
 */
export function formatCompactMetric(value: number | null | undefined): string | null {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return null;
  }
  if (Math.abs(value) >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  }
  if (Math.abs(value) >= 10_000) {
    return `${(value / 1_000).toFixed(1).replace(/\.0$/, "")}K`;
  }
  if (Math.abs(value) >= 1_000) {
    return value.toLocaleString("en-US");
  }
  return String(Math.round(value));
}

export function formatRelativeSyncTime(isoDate: string | null | undefined): string {
  if (!isoDate) {
    return "Never synced";
  }
  const timestamp = Date.parse(isoDate);
  if (Number.isNaN(timestamp)) {
    return "Unknown";
  }
  const diffSeconds = Math.max(0, Math.floor((Date.now() - timestamp) / 1000));
  if (diffSeconds < 60) {
    return "Just now";
  }
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) {
    return `${diffMinutes} min ago`;
  }
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) {
    return `${diffHours} hr${diffHours === 1 ? "" : "s"} ago`;
  }
  const diffDays = Math.floor(diffHours / 24);
  return `${diffDays} day${diffDays === 1 ? "" : "s"} ago`;
}

export function formatDurationSeconds(seconds: number | null | undefined): string | null {
  if (seconds === null || seconds === undefined || seconds < 0) {
    return null;
  }
  const total = Math.round(seconds);
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function formatShortDate(isoDate: string): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) {
    return isoDate;
  }
  return parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function formatAxisDate(isoDate: string): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) {
    return isoDate;
  }
  return parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "2-digit",
  });
}

/**
 * Compute an honest percentage change between the first half and second half
 * of a chronological metric series. Returns null if insufficient comparison data exists.
 */
export function computeHalfPeriodDeltaPct(
  snapshots: readonly PerformanceSnapshotItem[],
  selector: (item: PerformanceSnapshotItem) => number | null
): number | null {
  const sorted = [...snapshots]
    .filter((item) => selector(item) !== null)
    .sort((a, b) => a.snapshot_date.localeCompare(b.snapshot_date));

  if (sorted.length < 2) {
    return null;
  }

  const midpoint = Math.floor(sorted.length / 2);
  const previousSlice = sorted.slice(0, midpoint);
  const recentSlice = sorted.slice(midpoint);

  const prevTotal = previousSlice.reduce((sum, item) => sum + (selector(item) ?? 0), 0);
  const recentTotal = recentSlice.reduce((sum, item) => sum + (selector(item) ?? 0), 0);

  if (prevTotal <= 0) {
    return null;
  }

  const pct = ((recentTotal - prevTotal) / prevTotal) * 100;
  return Number(pct.toFixed(1));
}

/**
 * Extract honest KPI metrics from real backend responses without inventing values.
 */
export function deriveDashboardKpis(params: {
  followersCount: number | null;
  snapshots: readonly PerformanceSnapshotItem[];
  summaryReach: number | null;
  summaryLikes: number | null;
  summaryComments: number | null;
  mediaItems: readonly CreatorMediaItem[];
  growth: GrowthAnalysisResponse | null;
}) {
  const {
    followersCount,
    snapshots,
    summaryReach,
    summaryLikes,
    summaryComments,
    mediaItems,
    growth,
  } = params;

  const mediaLikesValues = mediaItems
    .map((m) => m.metrics?.likes)
    .filter((v): v is number => v !== null && v !== undefined);
  const mediaCommentsValues = mediaItems
    .map((m) => m.metrics?.comments)
    .filter((v): v is number => v !== null && v !== undefined);
  const mediaReachValues = mediaItems
    .map((m) => m.metrics?.reach)
    .filter((v): v is number => v !== null && v !== undefined);

  const totalReach =
    summaryReach !== null
      ? summaryReach
      : mediaReachValues.length > 0
        ? mediaReachValues.reduce((a, b) => a + b, 0)
        : null;

  const totalLikes =
    summaryLikes !== null
      ? summaryLikes
      : mediaLikesValues.length > 0
        ? mediaLikesValues.reduce((a, b) => a + b, 0)
        : null;

  const totalComments =
    summaryComments !== null
      ? summaryComments
      : mediaCommentsValues.length > 0
        ? mediaCommentsValues.reduce((a, b) => a + b, 0)
        : null;

  const followerDeltaPct =
    growth?.follower_history_available && growth.follower_growth_rate_pct !== null
      ? Number(growth.follower_growth_rate_pct.toFixed(1))
      : null;

  return {
    followers: {
      value: followersCount,
      deltaPct: followerDeltaPct,
    },
    reach: {
      value: totalReach,
      deltaPct: computeHalfPeriodDeltaPct(snapshots, (item) => item.reach),
    },
    likes: {
      value: totalLikes,
      deltaPct: computeHalfPeriodDeltaPct(snapshots, (item) => item.likes),
    },
    comments: {
      value: totalComments,
      deltaPct: computeHalfPeriodDeltaPct(snapshots, (item) => item.comments),
    },
  };
}

/**
 * Extract top unique hashtags observed in real creator media items.
 */
export function extractTopHashtags(
  mediaItems: readonly CreatorMediaItem[],
  limit: number = 5
): string[] {
  const counts = new Map<string, number>();
  for (const item of mediaItems) {
    for (const rawTag of item.hashtags ?? []) {
      const normalized = rawTag.startsWith("#") ? rawTag : `#${rawTag}`;
      if (normalized.length > 1) {
        counts.set(normalized, (counts.get(normalized) ?? 0) + 1);
      }
    }
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([tag]) => tag);
}
