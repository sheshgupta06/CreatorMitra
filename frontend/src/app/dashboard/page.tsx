"use client";

import { Heart, MessageCircle, PlayCircle, Users } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { useInstagramProfile } from "@/components/dashboard/InstagramProfileProvider";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import {
  DashboardLayout,
  GrowthSuggestions,
  InstagramAccountCard,
  PerformanceChart,
  QuickActions,
  RecentReels,
  StatCard,
  WelcomeSection,
  type TopbarNotification,
} from "@/components/dashboard";
import { ApiClientError } from "@/lib/api-client";
import { creatorDataApi } from "@/lib/creator-data-api";
import type {
  CreatorMediaItem,
  PerformanceHistoryResponse,
} from "@/lib/creator-data-types";
import {
  deriveDashboardKpis,
  formatRelativeSyncTime,
  getDateRangeBounds,
  type DashboardDateRange,
} from "@/lib/dashboard-helpers";
import { growthStrategyApi } from "@/lib/growth-strategy-api";
import type { GrowthStrategyResponse } from "@/lib/growth-strategy-types";
import { intelligenceApi } from "@/lib/intelligence-api";
import type {
  GrowthAnalysisResponse,
  PostingPatternsResponse,
} from "@/lib/intelligence-types";

export default function DashboardPage() {
  return (
    <ProtectedRoute>
      <DashboardWorkspace />
    </ProtectedRoute>
  );
}

function getReadableError(error: unknown, fallback: string): string {
  if (error instanceof ApiClientError) {
    return error.message || fallback;
  }
  if (error instanceof Error) {
    return error.message || fallback;
  }
  return fallback;
}

function DashboardWorkspace() {
  const { user } = useAuth();
  const {
    connections,
    creatorProfiles,
    selectedProfileId,
    setSelectedProfileId,
    loading: loadingProfiles,
    error: profilesError,
    reloadProfiles,
  } = useInstagramProfile();

  const [dateRange, setDateRange] = useState<DashboardDateRange>("30d");
  const [searchQuery, setSearchQuery] = useState("");

  const [performance, setPerformance] = useState<PerformanceHistoryResponse | null>(null);
  const [performanceError, setPerformanceError] = useState<string | null>(null);
  const [mediaItems, setMediaItems] = useState<CreatorMediaItem[]>([]);
  const [mediaError, setMediaError] = useState<string | null>(null);
  const [growthAnalysis, setGrowthAnalysis] = useState<GrowthAnalysisResponse | null>(null);
  const [postingPatterns, setPostingPatterns] = useState<PostingPatternsResponse | null>(null);
  const [strategy, setStrategy] = useState<GrowthStrategyResponse | null>(null);
  const [loadingAnalytics, setLoadingAnalytics] = useState(false);

  const loadDashboardAnalytics = useCallback(async () => {
    if (!selectedProfileId) {
      setPerformance(null);
      setMediaItems([]);
      setGrowthAnalysis(null);
      setPostingPatterns(null);
      setStrategy(null);
      setPerformanceError(null);
      setMediaError(null);
      return;
    }

    setLoadingAnalytics(true);
    setPerformanceError(null);
    setMediaError(null);

    const { startDate, endDate } = getDateRangeBounds(dateRange);

    const [perfRes, mediaRes, growthRes, patternsRes, strategyRes] =
      await Promise.allSettled([
        creatorDataApi.getCreatorPerformance(selectedProfileId, {
          page: 1,
          page_size: 30,
          start_date: startDate,
          end_date: endDate,
        }),
        creatorDataApi.listCreatorMedia(selectedProfileId, {
          page: 1,
          page_size: 12,
        }),
        intelligenceApi.getGrowth({
          creator_id: selectedProfileId,
          start_date: startDate,
          end_date: endDate,
        }),
        intelligenceApi.getPostingPatterns({
          creator_id: selectedProfileId,
        }),
        growthStrategyApi.getLatestStrategy({
          creator_id: selectedProfileId,
        }),
      ]);

    if (perfRes.status === "fulfilled") {
      setPerformance(perfRes.value);
    } else {
      setPerformance(null);
      if (
        !(perfRes.reason instanceof ApiClientError && perfRes.reason.statusCode === 404)
      ) {
        setPerformanceError(
          getReadableError(perfRes.reason, "Failed to load performance history.")
        );
      }
    }

    if (mediaRes.status === "fulfilled") {
      setMediaItems(mediaRes.value.items);
    } else {
      setMediaItems([]);
      if (
        !(mediaRes.reason instanceof ApiClientError && mediaRes.reason.statusCode === 404)
      ) {
        setMediaError(getReadableError(mediaRes.reason, "Failed to load media items."));
      }
    }

    setGrowthAnalysis(growthRes.status === "fulfilled" ? growthRes.value : null);
    setPostingPatterns(patternsRes.status === "fulfilled" ? patternsRes.value : null);
    setStrategy(strategyRes.status === "fulfilled" ? strategyRes.value : null);
    setLoadingAnalytics(false);
  }, [selectedProfileId, dateRange]);

  useEffect(() => {
    void loadDashboardAnalytics();
  }, [loadDashboardAnalytics]);

  const activeConnection = useMemo(
    () => connections.find((c) => c.profile_id === selectedProfileId) ?? null,
    [connections, selectedProfileId]
  );

  const activeCreatorProfile = useMemo(
    () => creatorProfiles.find((p) => p.id === selectedProfileId) ?? null,
    [creatorProfiles, selectedProfileId]
  );

  const followersCount =
    activeConnection?.follower_count ?? activeCreatorProfile?.followers_count ?? null;

  const kpis = useMemo(
    () =>
      deriveDashboardKpis({
        followersCount,
        snapshots: performance?.items ?? [],
        summaryReach: performance?.summary.total_reach ?? null,
        summaryLikes: performance?.summary.total_likes ?? null,
        summaryComments: performance?.summary.total_comments ?? null,
        mediaItems,
        growth: growthAnalysis,
      }),
    [followersCount, performance, mediaItems, growthAnalysis]
  );

  const notifications = useMemo<TopbarNotification[]>(() => {
    const items: TopbarNotification[] = [];
    if (activeConnection) {
      items.push({
        id: `sync-${activeConnection.profile_id}`,
        title: `Public snapshot: @${activeConnection.username}`,
        detail: `Last synced ${formatRelativeSyncTime(activeConnection.last_synced_at)}.`,
        tone: "info",
      });
    }
    if (strategy) {
      items.push({
        id: `strategy-${strategy.strategy_id}`,
        title: "AI Growth Strategy ready",
        detail: `${strategy.recommendations.length} recommendations available for your profile.`,
        tone: "success",
      });
    }
    if (user && !user.is_email_verified) {
      items.push({
        id: "verify-email",
        title: "Email verification pending",
        detail: "Verify your email to unlock all protected workspace capabilities.",
        tone: "warning",
      });
    }
    return items;
  }, [activeConnection, strategy, user]);

  if (!user) {
    return null;
  }

  const displayName = user.display_name || user.email.split("@")[0] || "Creator";
  const kpiLoading = loadingProfiles || loadingAnalytics;

  return (
    <DashboardLayout
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      notifications={notifications}
    >
      <WelcomeSection
        userName={displayName}
        dateRange={dateRange}
        onDateRangeChange={setDateRange}
      />

      <section
        aria-label="Key performance indicators"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        <StatCard
          label="Followers"
          value={kpis.followers.value}
          deltaPct={kpis.followers.deltaPct}
          icon={Users}
          iconBgClass="from-[#EDE9FE] to-[#F5F3FF]"
          iconColorClass="text-[#7C3AED]"
          loading={kpiLoading}
        />
        <StatCard
          label="Total Reach"
          value={kpis.reach.value}
          deltaPct={kpis.reach.deltaPct}
          icon={PlayCircle}
          iconBgClass="from-[#F3E8FF] to-[#FAE8FF]"
          iconColorClass="text-[#9333EA]"
          loading={kpiLoading}
        />
        <StatCard
          label="Total Likes"
          value={kpis.likes.value}
          deltaPct={kpis.likes.deltaPct}
          icon={Heart}
          iconBgClass="from-[#FCE7F3] to-[#FFF1F2]"
          iconColorClass="text-[#DB2777]"
          loading={kpiLoading}
        />
        <StatCard
          label="Total Comments"
          value={kpis.comments.value}
          deltaPct={kpis.comments.deltaPct}
          icon={MessageCircle}
          iconBgClass="from-[#EEF2FF] to-[#F5F3FF]"
          iconColorClass="text-[#4F46E5]"
          loading={kpiLoading}
        />
      </section>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <InstagramAccountCard
            connections={connections}
            selectedProfileId={selectedProfileId}
            loading={loadingProfiles}
            loadError={profilesError}
            onSelectProfile={setSelectedProfileId}
            onConnectionsChanged={reloadProfiles}
          />
        </div>
        <div className="lg:col-span-7">
          <PerformanceChart
            snapshots={performance?.items ?? []}
            loading={loadingAnalytics}
            error={performanceError}
            onRetry={() => void loadDashboardAnalytics()}
            hasProfile={Boolean(selectedProfileId)}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <RecentReels
            items={mediaItems}
            loading={loadingAnalytics}
            error={mediaError}
            onRetry={() => void loadDashboardAnalytics()}
            searchQuery={searchQuery}
          />
        </div>
        <div className="lg:col-span-4">
          <GrowthSuggestions
            postingPatterns={postingPatterns}
            strategy={strategy}
            mediaItems={mediaItems}
            loading={loadingAnalytics}
          />
        </div>
        <div className="lg:col-span-3">
          <QuickActions />
        </div>
      </div>
    </DashboardLayout>
  );
}
