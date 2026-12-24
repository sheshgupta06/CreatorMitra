"use client";

import {
  BarChart2,
  Bookmark,
  Calendar,
  Eye,
  Heart,
  MessageCircle,
  PlayCircle,
  RefreshCw,
  Share2,
  ShieldAlert,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import {
  DashboardLayout,
  PerformanceChart,
  ProfileSelectorBar,
  StatCard,
} from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { useCreatorWorkspace } from "@/hooks/useCreatorWorkspace";
import { ApiClientError } from "@/lib/api-client";
import { creatorDataApi } from "@/lib/creator-data-api";
import type {
  CreatorMediaItem,
  PerformanceHistoryResponse,
} from "@/lib/creator-data-types";
import {
  DATE_RANGE_OPTIONS,
  computeHalfPeriodDeltaPct,
  formatCompactMetric,
  formatShortDate,
  getDateRangeBounds,
  type DashboardDateRange,
} from "@/lib/dashboard-helpers";
import { hikerapiApi } from "@/lib/hikerapi-api";
import { getPublicProfileErrorMessage } from "@/lib/hikerapi-connection-ui";

export default function PerformanceAnalyticsPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <PerformanceAnalyticsWorkspace />
    </ProtectedRoute>
  );
}

function PerformanceAnalyticsWorkspace() {
  const {
    profileOptions,
    selectedProfileId,
    setSelectedProfileId,
    loading: loadingProfiles,
  } = useCreatorWorkspace();

  const [dateRange, setDateRange] = useState<DashboardDateRange>("30d");
  const [searchQuery, setSearchQuery] = useState("");
  const [performance, setPerformance] = useState<PerformanceHistoryResponse | null>(null);
  const [mediaItems, setMediaItems] = useState<CreatorMediaItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [syncingContent, setSyncingContent] = useState(false);
  const [syncNotice, setSyncNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    if (!selectedProfileId) {
      setPerformance(null);
      setMediaItems([]);
      return;
    }

    setLoading(true);
    setError(null);
    const { startDate, endDate } = getDateRangeBounds(dateRange);

    const [perfRes, mediaRes] = await Promise.allSettled([
      creatorDataApi.getCreatorPerformance(selectedProfileId, {
        page: 1,
        page_size: 60,
        start_date: startDate,
        end_date: endDate,
      }),
      creatorDataApi.listCreatorMedia(selectedProfileId, {
        page: 1,
        page_size: 30,
      }),
    ]);

    if (perfRes.status === "fulfilled") {
      setPerformance(perfRes.value);
    } else {
      setPerformance(null);
      if (
        !(perfRes.reason instanceof ApiClientError && perfRes.reason.statusCode === 404)
      ) {
        setError(
          perfRes.reason instanceof ApiClientError
            ? perfRes.reason.message
            : "Failed to load performance history."
        );
      }
    }

    setMediaItems(mediaRes.status === "fulfilled" ? mediaRes.value.items : []);
    setLoading(false);
  }, [selectedProfileId, dateRange]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleSyncContent = async () => {
    if (!selectedProfileId) return;
    setSyncingContent(true);
    setError(null);
    setSyncNotice(null);
    try {
      const res = await hikerapiApi.syncContent(selectedProfileId);
      setSyncNotice(
        `Synced ${res.synced_count} public post(s)/Reel(s) for @${res.username}.`
      );
      await loadAnalytics();
    } catch (err) {
      setError(getPublicProfileErrorMessage(err));
    } finally {
      setSyncingContent(false);
    }
  };

  const snapshots = performance?.items ?? [];
  const summary = performance?.summary;

  const filteredMedia = mediaItems.filter((item) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.trim().toLowerCase();
    return (item.caption ?? "").toLowerCase().includes(q);
  });

  return (
    <DashboardLayout
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      notifications={[]}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#EFEBFB] text-[#7C3AED]">
              <BarChart2 className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                Performance Analytics
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Stored reach, engagement, and post-wise performance metrics for your selected
                Instagram profile.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <ProfileSelectorBar
              profiles={profileOptions}
              selectedProfileId={selectedProfileId}
              onSelectProfile={setSelectedProfileId}
              loading={loadingProfiles}
            />
            <div className="relative">
              <Calendar
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6D28D9]"
                aria-hidden="true"
              />
              <select
                aria-label="Select performance date range"
                value={dateRange}
                onChange={(e) => setDateRange(e.target.value as DashboardDateRange)}
                className="h-10 rounded-xl border border-[#E4DDF9] bg-white pl-9 pr-4 text-sm font-medium text-[#241B44]"
              >
                {DATE_RANGE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <StatusAlert
          tone="info"
          title="Public Data vs. Official Instagram Insights"
          description="Private account reach, impressions, shares, and saves are only shown when legitimately available from an authorized source. Missing metrics display as Data unavailable."
        />

        {error ? <StatusAlert tone="error" title="Analytics Error" description={error} /> : null}
        {syncNotice ? (
          <StatusAlert tone="success" title="Content Synced" description={syncNotice} />
        ) : null}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <StatCard
            label="Total Reach"
            value={summary?.total_reach ?? null}
            deltaPct={computeHalfPeriodDeltaPct(snapshots, (s) => s.reach)}
            icon={PlayCircle}
            loading={loading}
          />
          <StatCard
            label="Views / Plays"
            value={summary?.total_views ?? null}
            deltaPct={computeHalfPeriodDeltaPct(snapshots, (s) => s.views)}
            icon={Eye}
            loading={loading}
          />
          <StatCard
            label="Total Likes"
            value={summary?.total_likes ?? null}
            deltaPct={computeHalfPeriodDeltaPct(snapshots, (s) => s.likes)}
            icon={Heart}
            iconBgClass="from-[#FCE7F3] to-[#FFF1F2]"
            iconColorClass="text-[#DB2777]"
            loading={loading}
          />
          <StatCard
            label="Total Comments"
            value={summary?.total_comments ?? null}
            deltaPct={computeHalfPeriodDeltaPct(snapshots, (s) => s.comments)}
            icon={MessageCircle}
            loading={loading}
          />
          <StatCard
            label="Total Shares"
            value={summary?.total_shares ?? null}
            deltaPct={computeHalfPeriodDeltaPct(snapshots, (s) => s.shares)}
            icon={Share2}
            loading={loading}
          />
          <StatCard
            label="Total Saves"
            value={summary?.total_saves ?? null}
            deltaPct={computeHalfPeriodDeltaPct(snapshots, (s) => s.saves)}
            icon={Bookmark}
            loading={loading}
          />
        </div>

        <PerformanceChart
          snapshots={snapshots}
          loading={loading}
          error={error}
          onRetry={() => void loadAnalytics()}
          hasProfile={Boolean(selectedProfileId)}
        />

        <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-sans text-base font-bold text-[#17112E]">
                Post-wise Performance
              </h2>
              <p className="text-xs text-[#645B84]">
                Available metrics for synced posts and Reels
              </p>
            </div>
            <div className="flex items-center gap-2">
              {selectedProfileId ? (
                <Button
                  variant="primary"
                  size="sm"
                  disabled={syncingContent}
                  onClick={() => void handleSyncContent()}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  {syncingContent ? "Syncing Content..." : "Sync Content"}
                </Button>
              ) : null}
              <Link href="/instagram-connect">
                <Button variant="outline" size="sm">
                  Manage Profiles
                </Button>
              </Link>
            </div>
          </div>

          {loading ? (
            <div className="mt-4 h-36 animate-pulse rounded-xl bg-[#FAF8FF]" />
          ) : filteredMedia.length === 0 ? (
            <div className="mt-4 flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-8 text-center">
              <ShieldAlert className="h-6 w-6 text-[#7C3AED]" aria-hidden="true" />
              <p className="mt-2 font-sans text-sm font-semibold text-[#17112E]">
                No content metrics stored yet
              </p>
              <p className="mt-1 max-w-md text-xs text-[#645B84]">
                Content synchronization is required before post-level performance rows can appear.
              </p>
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-xs">
                <thead>
                  <tr className="border-b border-[#EFEBFB] text-[#6B6488]">
                    <th className="pb-2.5 font-semibold">Content</th>
                    <th className="pb-2.5 font-semibold">Type</th>
                    <th className="pb-2.5 font-semibold">Published</th>
                    <th className="pb-2.5 font-semibold">Reach</th>
                    <th className="pb-2.5 font-semibold">Views</th>
                    <th className="pb-2.5 font-semibold">Likes</th>
                    <th className="pb-2.5 font-semibold">Comments</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F4F0FC]">
                  {filteredMedia.map((item) => (
                    <tr key={item.id} className="hover:bg-[#FAF8FF]">
                      <td className="max-w-[260px] truncate py-3 pr-3 font-medium text-[#17112E]">
                        {item.caption?.split("\n")[0] || item.media_type}
                      </td>
                      <td className="py-3 pr-3 text-[#5F577C]">
                        {item.media_product_type ?? item.media_type}
                      </td>
                      <td className="py-3 pr-3 text-[#5F577C]">
                        {formatShortDate(item.published_at)}
                      </td>
                      <td className="py-3 pr-3 tabular-nums">
                        {formatCompactMetric(item.metrics?.reach) ?? "—"}
                      </td>
                      <td className="py-3 pr-3 tabular-nums">
                        {formatCompactMetric(item.metrics?.views) ?? "—"}
                      </td>
                      <td className="py-3 pr-3 tabular-nums">
                        {formatCompactMetric(item.metrics?.likes) ?? "—"}
                      </td>
                      <td className="py-3 tabular-nums">
                        {formatCompactMetric(item.metrics?.comments) ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </DashboardLayout>
  );
}
