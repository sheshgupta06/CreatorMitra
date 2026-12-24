"use client";

import {
  AlertCircle,
  BarChart2,
  CheckCircle2,
  ExternalLink,
  RefreshCw,
  Sparkles,
  UserCheck,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout, ProfileSelectorBar } from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { useCreatorWorkspace } from "@/hooks/useCreatorWorkspace";
import { ApiClientError } from "@/lib/api-client";
import { creatorDataApi } from "@/lib/creator-data-api";
import type { CreatorProfileDetail } from "@/lib/creator-data-types";
import { formatCompactMetric } from "@/lib/dashboard-helpers";
import { growthStrategyApi } from "@/lib/growth-strategy-api";
import type { GrowthStrategyResponse } from "@/lib/growth-strategy-types";
import { intelligenceApi } from "@/lib/intelligence-api";
import type { IntelligenceOverviewResponse } from "@/lib/intelligence-types";

export default function ProfileIntelligencePage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <ProfileIntelligenceWorkspace />
    </ProtectedRoute>
  );
}

function ProfileIntelligenceWorkspace() {
  const {
    profileOptions,
    selectedProfileId,
    setSelectedProfileId,
    loading: loadingProfiles,
  } = useCreatorWorkspace();

  const [searchQuery, setSearchQuery] = useState("");
  const [detail, setDetail] = useState<CreatorProfileDetail | null>(null);
  const [overview, setOverview] = useState<IntelligenceOverviewResponse | null>(null);
  const [strategy, setStrategy] = useState<GrowthStrategyResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [brokenAvatar, setBrokenAvatar] = useState(false);

  const loadData = useCallback(async () => {
    if (!selectedProfileId) {
      setDetail(null);
      setOverview(null);
      setStrategy(null);
      return;
    }

    setLoading(true);
    setError(null);
    setBrokenAvatar(false);

    const [detailRes, overviewRes, strategyRes] = await Promise.allSettled([
      creatorDataApi.getCreatorProfile(selectedProfileId),
      intelligenceApi.getOverview({ creator_id: selectedProfileId }),
      growthStrategyApi.getLatestStrategy({ creator_id: selectedProfileId }),
    ]);

    if (detailRes.status === "fulfilled") {
      setDetail(detailRes.value);
    } else {
      setDetail(null);
      setError(
        detailRes.reason instanceof ApiClientError
          ? detailRes.reason.message
          : "Failed to load profile details."
      );
    }

    setOverview(overviewRes.status === "fulfilled" ? overviewRes.value : null);
    setStrategy(strategyRes.status === "fulfilled" ? strategyRes.value : null);
    setLoading(false);
  }, [selectedProfileId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleGenerateAnalysis = async () => {
    if (!selectedProfileId) return;
    setGenerating(true);
    setError(null);
    try {
      const generated = await growthStrategyApi.generateStrategy({
        creator_id: selectedProfileId,
      });
      setStrategy(generated);
      await loadData();
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to generate profile analysis."
      );
    } finally {
      setGenerating(false);
    }
  };

  const postingFreq = overview?.posting_patterns.posts_per_week;
  const niche = detail?.detected_niche || overview?.categories.declared_niche || "Not detected yet";
  const category =
    detail?.detected_category || overview?.categories.declared_category || "Uncategorized";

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
                Profile Intelligence
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Deep analysis of your selected Instagram profile, niche positioning, and content
                opportunities.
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
            {selectedProfileId ? (
              <Button
                variant="outline"
                size="sm"
                disabled={loading}
                onClick={() => void loadData()}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Refresh Analysis
              </Button>
            ) : null}
          </div>
        </div>

        {error ? (
          <StatusAlert tone="error" title="Analysis Error" description={error} />
        ) : null}

        {!loadingProfiles && !selectedProfileId ? (
          <div className="rounded-2xl border border-dashed border-[#DDD3FA] bg-white p-8 text-center">
            <p className="font-sans text-base font-bold text-[#17112E]">
              No Instagram profile imported yet
            </p>
            <p className="mt-1 text-sm text-[#645B84]">
              Import a public Instagram profile first to inspect its bio positioning, niche, and AI
              profile recommendations.
            </p>
            <Link href="/instagram-connect">
              <Button variant="primary" size="sm" className="mt-4">
                Import Public Profile
              </Button>
            </Link>
          </div>
        ) : loading ? (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="h-48 animate-pulse rounded-2xl bg-white lg:col-span-7" />
            <div className="h-48 animate-pulse rounded-2xl bg-white lg:col-span-5" />
          </div>
        ) : detail ? (
          <>
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-7">
                <h2 className="font-sans text-sm font-bold text-[#17112E]">Profile Overview</h2>
                <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
                  <div className="flex min-w-0 flex-1 items-start gap-3.5">
                    {!detail.profile_picture_url || brokenAvatar ? (
                      <span className="inline-flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#EC4899] text-lg font-bold text-white">
                        {detail.username.slice(0, 2).toUpperCase()}
                      </span>
                    ) : (
                      <Image
                        src={detail.profile_picture_url}
                        alt={`@${detail.username}`}
                        width={64}
                        height={64}
                        unoptimized
                        loader={({ src }) => src}
                        referrerPolicy="no-referrer"
                        onError={() => setBrokenAvatar(true)}
                        className="h-16 w-16 shrink-0 rounded-full border-2 border-[#E5DDFB] object-cover"
                      />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <p className="truncate font-sans text-base font-bold text-[#17112E]">
                          @{detail.username}
                        </p>
                        <a
                          href={`https://www.instagram.com/${detail.username}/`}
                          target="_blank"
                          rel="noreferrer"
                          aria-label={`Open @${detail.username} on Instagram`}
                          className="text-[#7C3AED] hover:text-[#5B21B6]"
                        >
                          <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                        </a>
                      </div>
                      <p className="text-xs font-medium text-[#5F577C]">
                        {detail.display_name || "Public Instagram Profile"}
                      </p>
                      <p className="mt-2 whitespace-pre-line text-xs leading-relaxed text-[#332A54]">
                        {detail.bio || "No public bio text available for this snapshot."}
                      </p>
                    </div>
                  </div>

                  <dl className="grid w-full grid-cols-3 gap-2.5 sm:w-auto sm:min-w-[220px]">
                    <div className="rounded-xl bg-[#FAF8FF] p-3 text-center">
                      <dt className="text-[11px] text-[#6B6488]">Followers</dt>
                      <dd className="mt-0.5 font-sans text-base font-bold text-[#17112E] tabular-nums">
                        {formatCompactMetric(detail.followers_count) ?? "—"}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-[#FAF8FF] p-3 text-center">
                      <dt className="text-[11px] text-[#6B6488]">Following</dt>
                      <dd className="mt-0.5 font-sans text-base font-bold text-[#17112E] tabular-nums">
                        {formatCompactMetric(detail.following_count) ?? "—"}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-[#FAF8FF] p-3 text-center">
                      <dt className="text-[11px] text-[#6B6488]">Posts</dt>
                      <dd className="mt-0.5 font-sans text-base font-bold text-[#17112E] tabular-nums">
                        {formatCompactMetric(detail.media_count) ?? "—"}
                      </dd>
                    </div>
                  </dl>
                </div>
              </section>

              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-5">
                <h2 className="font-sans text-sm font-bold text-[#17112E]">Creator Snapshot</h2>
                <dl className="mt-3.5 space-y-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2 rounded-xl bg-[#FAF8FF] px-3 py-2">
                    <dt className="text-[#645B84]">Posting Frequency</dt>
                    <dd className="font-semibold text-[#17112E]">
                      {postingFreq !== null && postingFreq !== undefined
                        ? `${postingFreq.toFixed(1)} posts / week`
                        : "Insufficient post timestamps"}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-2 rounded-xl bg-[#FAF8FF] px-3 py-2">
                    <dt className="text-[#645B84]">Creator Niche</dt>
                    <dd className="rounded-full bg-[#EFEBFB] px-2.5 py-0.5 font-semibold text-[#5B21B6]">
                      {niche}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-2 rounded-xl bg-[#FAF8FF] px-3 py-2">
                    <dt className="text-[#645B84]">Content Category</dt>
                    <dd className="font-semibold text-[#17112E]">{category}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-2 rounded-xl bg-[#FAF8FF] px-3 py-2">
                    <dt className="text-[#645B84]">Account Type</dt>
                    <dd className="font-semibold capitalize text-[#17112E]">
                      {detail.account_type || "Public Profile"}
                    </dd>
                  </div>
                </dl>
              </section>
            </div>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-6">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-sans text-sm font-bold text-[#17112E]">
                    Profile Analysis Summary
                  </h2>
                  <span className="rounded-full bg-[#EFEBFB] px-2.5 py-0.5 text-[10px] font-semibold uppercase text-[#6D28D9]">
                    {strategy ? "AI-Generated" : "Data Summary"}
                  </span>
                </div>

                {strategy ? (
                  <div className="mt-3 space-y-3">
                    <p className="text-xs leading-relaxed text-[#332A54]">
                      {strategy.narrative.creator_profile_summary}
                    </p>
                    <p className="text-xs leading-relaxed text-[#5F577C]">
                      {strategy.narrative.current_performance_assessment}
                    </p>
                  </div>
                ) : (
                  <div className="mt-3 rounded-xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-4">
                    <p className="text-xs text-[#4F476E]">
                      AI profile analysis has not been generated yet for @{detail.username}.
                      CreatorMitra never displays a fabricated profile score.
                    </p>
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={generating}
                      onClick={() => void handleGenerateAnalysis()}
                      className="mt-3"
                    >
                      <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                      {generating ? "Generating Analysis..." : "Generate Analysis"}
                    </Button>
                  </div>
                )}
              </section>

              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-6">
                <h2 className="font-sans text-sm font-bold text-[#17112E]">Key Insights</h2>
                <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-[#F5F1FF] p-3">
                    <p className="text-xs font-bold text-[#4C1D95]">Consistent Niche</p>
                    <p className="mt-1 text-[11px] leading-relaxed text-[#5F577C]">
                      {overview?.categories.niche_consistency_score !== null &&
                      overview?.categories.niche_consistency_score !== undefined
                        ? `Niche consistency: ${overview.categories.niche_consistency_score.toFixed(0)}%`
                        : `Declared focus: ${niche}`}
                    </p>
                  </div>
                  <div className="rounded-xl bg-sky-50 p-3">
                    <p className="text-xs font-bold text-sky-900">Data Coverage</p>
                    <p className="mt-1 text-[11px] leading-relaxed text-sky-800">
                      {overview
                        ? `${overview.explainability.sample_size_evaluated} / ${overview.explainability.sample_size_total} media evaluated`
                        : "Sync media posts to evaluate content coverage"}
                    </p>
                  </div>
                  <div className="rounded-xl bg-fuchsia-50 p-3">
                    <p className="text-xs font-bold text-fuchsia-900">Engagement Scope</p>
                    <p className="mt-1 text-[11px] leading-relaxed text-fuchsia-800">
                      {overview?.engagement.overall.avg_engagement_rate_by_followers !== null &&
                      overview?.engagement.overall.avg_engagement_rate_by_followers !== undefined
                        ? `Avg ER (followers): ${overview.engagement.overall.avg_engagement_rate_by_followers.toFixed(2)}%`
                        : "Public engagement baseline pending media metrics"}
                    </p>
                  </div>
                </div>
              </section>
            </div>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4">
                <h2 className="font-sans text-sm font-bold text-[#17112E]">
                  Profile Strengths
                </h2>
                <ul className="mt-3 space-y-2 text-xs text-[#2D244B]">
                  {(strategy?.narrative.strengths.length
                    ? strategy.narrative.strengths
                    : [
                        detail.bio
                          ? "Public bio text is present for positioning analysis."
                          : "Profile identity is persisted in your workspace.",
                      ]
                  ).map((item, idx) => (
                    <li key={idx} className="flex items-start gap-2 rounded-lg bg-emerald-50/70 p-2.5">
                      <CheckCircle2
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600"
                        aria-hidden="true"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4">
                <h2 className="font-sans text-sm font-bold text-[#17112E]">
                  Improvement Opportunities
                </h2>
                <ul className="mt-3 space-y-2 text-xs text-[#2D244B]">
                  {(strategy?.narrative.weaknesses.length
                    ? strategy.narrative.weaknesses
                    : [
                        "Sync recent posts/Reels or generate an AI strategy to identify specific growth gaps.",
                      ]
                  ).map((item, idx) => (
                    <li key={idx} className="flex items-start gap-2 rounded-lg bg-amber-50/70 p-2.5">
                      <AlertCircle
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600"
                        aria-hidden="true"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="rounded-2xl border border-[#E3DAFA] bg-gradient-to-br from-[#FAF7FF] to-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-sans text-sm font-bold text-[#17112E]">
                    AI Profile Recommendations
                  </h2>
                  <span className="rounded-full bg-[#EFEBFB] px-2 py-0.5 text-[10px] font-semibold uppercase text-[#6D28D9]">
                    AI-Generated
                  </span>
                </div>
                <div className="mt-3 space-y-2.5">
                  {strategy?.recommendations.length ? (
                    strategy.recommendations.slice(0, 3).map((rec) => (
                      <Link
                        key={rec.id}
                        href={`/ai-growth-strategy?profileId=${detail.id}`}
                        className="block rounded-xl border border-[#EAE3FA] bg-white p-3 transition hover:border-[#C4B5FD]"
                      >
                        <p className="text-xs font-bold text-[#17112E]">{rec.title}</p>
                        <p className="mt-0.5 line-clamp-2 text-[11px] text-[#5F577C]">
                          {rec.required_action}
                        </p>
                      </Link>
                    ))
                  ) : (
                    <div className="rounded-xl border border-dashed border-[#DDD3FA] bg-white p-3 text-xs text-[#645B84]">
                      <UserCheck className="mb-1.5 h-4 w-4 text-[#7C3AED]" aria-hidden="true" />
                      Click &ldquo;Generate Analysis&rdquo; above to create bio, niche, and
                      content strategy recommendations.
                    </div>
                  )}
                </div>
              </section>
            </div>
          </>
        ) : null}
      </div>
    </DashboardLayout>
  );
}
