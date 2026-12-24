"use client";

import {
  AlertTriangle,
  BarChart3,
  Clock,
  Heart,
  Layers,
  UserPlus,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import {
  DashboardLayout,
  ProfileSelectorBar,
  StatCard,
} from "@/components/dashboard";
import { Button } from "@/components/ui";
import { useCreatorWorkspace } from "@/hooks/useCreatorWorkspace";
import { creatorDataApi } from "@/lib/creator-data-api";
import type { CreatorMediaItem } from "@/lib/creator-data-types";
import { extractTopHashtags } from "@/lib/dashboard-helpers";
import { intelligenceApi } from "@/lib/intelligence-api";
import type {
  ContentCategoriesResponse,
  EngagementAnalysisResponse,
  PostingPatternsResponse,
} from "@/lib/intelligence-types";

export default function AudienceInsightsPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <AudienceInsightsWorkspace />
    </ProtectedRoute>
  );
}

function AudienceInsightsWorkspace() {
  const {
    profileOptions,
    selectedProfileId,
    setSelectedProfileId,
    selectedProfile,
    loading: loadingProfiles,
  } = useCreatorWorkspace();

  const [searchQuery, setSearchQuery] = useState("");
  const [engagement, setEngagement] = useState<EngagementAnalysisResponse | null>(null);
  const [categories, setCategories] = useState<ContentCategoriesResponse | null>(null);
  const [patterns, setPatterns] = useState<PostingPatternsResponse | null>(null);
  const [mediaItems, setMediaItems] = useState<CreatorMediaItem[]>([]);
  const [loading, setLoading] = useState(false);

  const loadAudienceData = useCallback(async () => {
    if (!selectedProfileId) {
      setEngagement(null);
      setCategories(null);
      setPatterns(null);
      setMediaItems([]);
      return;
    }

    setLoading(true);
    const [engRes, catRes, patRes, mediaRes] = await Promise.allSettled([
      intelligenceApi.getEngagement({ creator_id: selectedProfileId }),
      intelligenceApi.getContentCategories({ creator_id: selectedProfileId }),
      intelligenceApi.getPostingPatterns({ creator_id: selectedProfileId }),
      creatorDataApi.listCreatorMedia(selectedProfileId, { page: 1, page_size: 20 }),
    ]);

    setEngagement(engRes.status === "fulfilled" ? engRes.value : null);
    setCategories(catRes.status === "fulfilled" ? catRes.value : null);
    setPatterns(patRes.status === "fulfilled" ? patRes.value : null);
    setMediaItems(mediaRes.status === "fulfilled" ? mediaRes.value.items : []);
    setLoading(false);
  }, [selectedProfileId]);

  useEffect(() => {
    void loadAudienceData();
  }, [loadAudienceData]);

  const avgComments = engagement?.overall.avg_comments ?? null;
  const avgLikes = engagement?.overall.avg_likes ?? null;
  const engagementRate = engagement?.overall.avg_engagement_rate_by_followers ?? null;
  const inferredTags = extractTopHashtags(mediaItems, 6);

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
              <Users className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                Audience Insights
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Audience signals derived strictly from available public profile and engagement
                data.
              </p>
            </div>
          </div>

          <ProfileSelectorBar
            profiles={profileOptions}
            selectedProfileId={selectedProfileId}
            onSelectProfile={setSelectedProfileId}
            loading={loadingProfiles}
          />
        </div>

        {!loadingProfiles && !selectedProfileId ? (
          <div className="rounded-2xl border border-dashed border-[#DDD3FA] bg-white p-8 text-center">
            <p className="font-sans text-base font-bold text-[#17112E]">
              No Instagram profile imported yet
            </p>
            <p className="mt-1 text-sm text-[#645B84]">
              Import a public Instagram profile to view available audience and engagement signals.
            </p>
            <Link href="/instagram-connect">
              <Button variant="primary" size="sm" className="mt-4">
                Import Public Profile
              </Button>
            </Link>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Followers"
                value={selectedProfile?.followersCount ?? null}
                deltaPct={null}
                icon={Users}
                loading={loading || loadingProfiles}
              />
              <StatCard
                label="Following"
                value={selectedProfile?.followingCount ?? null}
                deltaPct={null}
                icon={UserPlus}
                loading={loading || loadingProfiles}
              />
              <StatCard
                label="Avg Likes / Post"
                value={avgLikes}
                deltaPct={null}
                icon={Heart}
                iconBgClass="from-[#FCE7F3] to-[#FFF1F2]"
                iconColorClass="text-[#DB2777]"
                loading={loading}
              />
              <StatCard
                label="Total Posts"
                value={selectedProfile?.mediaCount ?? null}
                deltaPct={null}
                icon={Layers}
                loading={loading || loadingProfiles}
              />
            </div>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-sans text-sm font-bold text-[#17112E]">
                    Content Interests
                  </h2>
                  <span className="rounded-full bg-[#EFEBFB] px-2 py-0.5 text-[10px] font-semibold uppercase text-[#6D28D9]">
                    AI-Inferred
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-[#645B84]">
                  Inferred from actual public categories and hashtags
                </p>

                <div className="mt-4 space-y-2.5">
                  {categories?.dominant_categories.length ? (
                    categories.dominant_categories.map((bucket) => (
                      <div key={bucket.category_slug} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium text-[#241B44]">
                          <span>{bucket.category_name}</span>
                          <span className="tabular-nums">
                            {Math.round(bucket.share_ratio * 100)}%
                          </span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-[#F1ECFC]">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-[#8B5CF6] to-[#EC4899]"
                            style={{ width: `${Math.round(bucket.share_ratio * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))
                  ) : inferredTags.length > 0 ? (
                    <div className="flex flex-wrap gap-2">
                      {inferredTags.map((tag) => (
                        <span
                          key={tag}
                          className="rounded-lg border border-[#E5DDFB] bg-[#FAF8FF] px-2.5 py-1 text-xs font-medium text-[#4C1D95]"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="rounded-xl bg-[#FAF8FF] p-3 text-xs text-[#645B84]">
                      Not enough synced captions or hashtags yet to infer audience topic interests.
                    </p>
                  )}
                </div>
              </section>

              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4">
                <h2 className="font-sans text-sm font-bold text-[#17112E]">
                  Engagement Patterns
                </h2>
                <p className="mt-0.5 text-xs text-[#645B84]">
                  Based on measured likes &amp; comments
                </p>

                <dl className="mt-4 space-y-2.5 text-xs">
                  <div className="flex justify-between rounded-xl bg-[#FAF8FF] px-3 py-2.5">
                    <dt className="text-[#645B84]">Engagement Rate (Followers)</dt>
                    <dd className="font-semibold text-[#17112E] tabular-nums">
                      {engagementRate !== null ? `${engagementRate.toFixed(2)}%` : "Unavailable"}
                    </dd>
                  </div>
                  <div className="flex justify-between rounded-xl bg-[#FAF8FF] px-3 py-2.5">
                    <dt className="text-[#645B84]">Avg Comments / Post</dt>
                    <dd className="font-semibold text-[#17112E] tabular-nums">
                      {avgComments !== null ? avgComments.toFixed(1) : "Unavailable"}
                    </dd>
                  </div>
                  <div className="flex justify-between rounded-xl bg-[#FAF8FF] px-3 py-2.5">
                    <dt className="text-[#645B84]">Sample Size Evaluated</dt>
                    <dd className="font-semibold text-[#17112E] tabular-nums">
                      {engagement
                        ? `${engagement.explainability.sample_size_evaluated} / ${engagement.explainability.sample_size_total} posts`
                        : "0 posts"}
                    </dd>
                  </div>
                  <div className="rounded-xl bg-[#FAF8FF] px-3 py-2.5">
                    <dt className="flex items-center gap-1.5 font-semibold text-[#241B44]">
                      <Clock className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
                      Activity Timing
                    </dt>
                    <dd className="mt-1 text-[11px] text-[#645B84]">
                      {patterns?.recommended_posting_window
                        ? `Observed active window: ${patterns.recommended_posting_window.day_name} (${patterns.recommended_posting_window.utc_hour_bucket})`
                        : patterns?.recommendation_blocked_reason ||
                          "Insufficient timestamped posts to compute activity timing."}
                    </dd>
                  </div>
                </dl>
              </section>

              <section className="rounded-2xl border border-amber-200 bg-amber-50/70 p-5 lg:col-span-4">
                <div className="flex items-center gap-2 text-amber-900">
                  <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
                  <h2 className="font-sans text-sm font-bold">Data Limitations</h2>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-amber-900">
                  Public Instagram profile data does <strong>not</strong> provide:
                </p>
                <ul className="mt-2 space-y-1.5 text-xs text-amber-900">
                  <li>• Private audience age &amp; gender demographics</li>
                  <li>• Exact audience city or country breakdown</li>
                  <li>• Official follower online-activity heatmaps</li>
                  <li>• Private account reach and impressions</li>
                </ul>
                <div className="mt-3 flex items-start gap-2 rounded-xl bg-white/80 p-2.5 text-[11px] text-amber-950">
                  <BarChart3 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    CreatorMitra never fabricates demographic charts or activity heatmaps when
                    official Meta Insights are unavailable.
                  </span>
                </div>
              </section>
            </div>
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
