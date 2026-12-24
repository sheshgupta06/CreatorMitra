"use client";

import {
  Calendar,
  ChevronRight,
  Clock,
  Hash,
  Lightbulb,
  Sparkles,
} from "lucide-react";
import Link from "next/link";

import type { CreatorMediaItem } from "@/lib/creator-data-types";
import { extractTopHashtags } from "@/lib/dashboard-helpers";
import type { GrowthStrategyResponse } from "@/lib/growth-strategy-types";
import type { PostingPatternsResponse } from "@/lib/intelligence-types";

interface GrowthSuggestionsProps {
  postingPatterns: PostingPatternsResponse | null;
  strategy: GrowthStrategyResponse | null;
  mediaItems: CreatorMediaItem[];
  loading: boolean;
}

export function GrowthSuggestions({
  postingPatterns,
  strategy,
  mediaItems,
  loading,
}: GrowthSuggestionsProps) {
  const topHashtags = extractTopHashtags(mediaItems, 4);
  const topRecommendation = strategy?.recommendations?.[0] ?? null;

  const frequencyTitle =
    postingPatterns?.posts_per_week !== null && postingPatterns?.posts_per_week !== undefined
      ? `Current pace: ${postingPatterns.posts_per_week.toFixed(1)} posts/week`
      : "Set a steady weekly posting cadence";

  const frequencySubtitle =
    strategy?.narrative?.posting_consistency_recommendations?.[0] ??
    "Generate an AI Growth Strategy to get personalized cadence targets.";

  const hashtagSubtitle =
    topHashtags.length > 0
      ? `Top observed tags: ${topHashtags.join(" ")}`
      : "No hashtags found in synced posts yet — generate ideas in AI Reel Studio.";

  const bestWindow = postingPatterns?.recommended_posting_window ?? null;
  const bestTimeSubtitle = bestWindow
    ? `${bestWindow.day_name} · ${bestWindow.utc_hour_bucket} (${bestWindow.supporting_posts} posts)`
    : postingPatterns?.recommendation_blocked_reason ||
      "Needs more timestamped posts to recommend a posting window.";

  return (
    <section
      id="ai-suggestions"
      className="flex flex-col rounded-2xl border border-[#E3DAFA] bg-gradient-to-br from-[#FAF7FF] via-white to-[#F5F0FF] p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2.5">
          <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#EDE9FE] to-[#FCE7F3] text-[#7C3AED]">
            <Sparkles className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <h2 className="font-sans text-base font-bold text-[#17112E]">
              AI Growth Suggestions
            </h2>
            <p className="text-xs text-[#645B84]">Personalized actions to grow faster</p>
          </div>
        </div>
        <span className="shrink-0 rounded-full bg-[#EFEBFB] px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[#6D28D9]">
          AI-Generated
        </span>
      </div>

      {loading ? (
        <div className="mt-4 space-y-2.5">
          {[1, 2, 3].map((row) => (
            <div
              key={row}
              className="h-14 animate-pulse rounded-xl border border-[#EFEBFB] bg-white/80"
            />
          ))}
        </div>
      ) : (
        <div className="mt-4 flex-1 space-y-2.5">
          <Link
            href="/growth-strategy"
            className="group flex items-center justify-between gap-3 rounded-xl border border-[#EAE3FA] bg-white p-3 transition hover:border-[#CBB8FA] hover:shadow-xs"
          >
            <div className="flex min-w-0 items-start gap-3">
              <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-rose-50 text-rose-600">
                <Calendar className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-[13px] font-semibold text-[#17112E]">
                  {frequencyTitle}
                </p>
                <p className="mt-0.5 truncate text-xs text-[#645B84]">{frequencySubtitle}</p>
              </div>
            </div>
            <ChevronRight
              className="h-4 w-4 shrink-0 text-[#9188B0] transition group-hover:translate-x-0.5 group-hover:text-[#6D28D9]"
              aria-hidden="true"
            />
          </Link>

          <Link
            href="/reel-studio"
            className="group flex items-center justify-between gap-3 rounded-xl border border-[#EAE3FA] bg-white p-3 transition hover:border-[#CBB8FA] hover:shadow-xs"
          >
            <div className="flex min-w-0 items-start gap-3">
              <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F3EFFE] text-[#7C3AED]">
                <Hash className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-[13px] font-semibold text-[#17112E]">
                  Use relevant hashtags
                </p>
                <p className="mt-0.5 truncate text-xs text-[#645B84]">{hashtagSubtitle}</p>
              </div>
            </div>
            <ChevronRight
              className="h-4 w-4 shrink-0 text-[#9188B0] transition group-hover:translate-x-0.5 group-hover:text-[#6D28D9]"
              aria-hidden="true"
            />
          </Link>

          <Link
            href="/growth-strategy"
            className="group flex items-center justify-between gap-3 rounded-xl border border-[#EAE3FA] bg-white p-3 transition hover:border-[#CBB8FA] hover:shadow-xs"
          >
            <div className="flex min-w-0 items-start gap-3">
              <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
                <Clock className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-[13px] font-semibold text-[#17112E]">
                  Suggested posting time
                </p>
                <p className="mt-0.5 truncate text-xs text-[#645B84]">{bestTimeSubtitle}</p>
              </div>
            </div>
            <ChevronRight
              className="h-4 w-4 shrink-0 text-[#9188B0] transition group-hover:translate-x-0.5 group-hover:text-[#6D28D9]"
              aria-hidden="true"
            />
          </Link>

          {topRecommendation ? (
            <Link
              href="/growth-strategy"
              className="group flex items-center justify-between gap-3 rounded-xl border border-[#EAE3FA] bg-white p-3 transition hover:border-[#CBB8FA] hover:shadow-xs"
            >
              <div className="flex min-w-0 items-start gap-3">
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
                  <Lightbulb className="h-4 w-4" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-[13px] font-semibold text-[#17112E]">
                    {topRecommendation.title}
                  </p>
                  <p className="mt-0.5 truncate text-xs text-[#645B84]">
                    {topRecommendation.required_action}
                  </p>
                </div>
              </div>
              <ChevronRight
                className="h-4 w-4 shrink-0 text-[#9188B0] transition group-hover:translate-x-0.5 group-hover:text-[#6D28D9]"
                aria-hidden="true"
              />
            </Link>
          ) : null}
        </div>
      )}

      <p className="mt-3 text-[11px] text-[#7B739A]">
        Suggestions are derived from available profile/media data and separated from measured KPIs.
      </p>
    </section>
  );
}
