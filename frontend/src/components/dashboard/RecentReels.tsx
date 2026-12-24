"use client";

import { ArrowRight, Eye, Film, Heart, MessageCircle, Play } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui";
import type { CreatorMediaItem } from "@/lib/creator-data-types";
import {
  formatCompactMetric,
  formatDurationSeconds,
  formatShortDate,
} from "@/lib/dashboard-helpers";

interface RecentReelsProps {
  items: CreatorMediaItem[];
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
  searchQuery: string;
}

export function RecentReels({
  items,
  loading,
  error,
  onRetry,
  searchQuery,
}: RecentReelsProps) {
  const reelsOnly = items.filter((item) => item.media_product_type === "REELS");
  const baseList = reelsOnly.length > 0 ? reelsOnly : items;

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filtered = normalizedQuery
    ? baseList.filter((item) => {
        const caption = (item.caption ?? "").toLowerCase();
        const tags = (item.hashtags ?? []).join(" ").toLowerCase();
        return caption.includes(normalizedQuery) || tags.includes(normalizedQuery);
      })
    : baseList;

  const visibleItems = filtered.slice(0, 4);

  return (
    <section
      id="recent-reels"
      className="flex flex-col rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#F3EFFE] text-[#7C3AED]">
            <Film className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <h2 className="font-sans text-base font-bold text-[#17112E]">Recent Reels</h2>
            <p className="text-xs text-[#645B84]">Your latest Instagram Reels performance</p>
          </div>
        </div>

        <Link
          href="/reel-studio"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#7C3AED] transition hover:text-[#5B21B6]"
        >
          View All
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      <div className="mt-4 flex-1 space-y-2.5">
        {loading ? (
          <div className="space-y-2.5">
            {[1, 2, 3].map((row) => (
              <div
                key={row}
                className="flex items-center gap-3 rounded-xl border border-[#EFEBFB] bg-[#FCFBFF] p-3"
              >
                <div className="h-12 w-16 shrink-0 animate-pulse rounded-lg bg-[#EAE3FA]" />
                <div className="flex-1 space-y-2">
                  <div className="h-3.5 w-3/4 animate-pulse rounded bg-[#EAE3FA]" />
                  <div className="h-3 w-1/3 animate-pulse rounded bg-[#F2EEFC]" />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
          <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-4 text-center">
            <p className="text-xs font-semibold text-rose-900">Unable to load recent Reels</p>
            <p className="mt-1 text-xs text-rose-700">{error}</p>
            {onRetry ? (
              <Button variant="outline" size="sm" className="mt-2.5" onClick={onRetry}>
                Retry
              </Button>
            ) : null}
          </div>
        ) : visibleItems.length === 0 ? (
          <div className="flex h-full min-h-[160px] flex-col items-center justify-center rounded-2xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-5 text-center">
            <p className="font-sans text-sm font-semibold text-[#241B44]">
              {normalizedQuery ? "No matching Reels found" : "No Reels synced yet"}
            </p>
            <p className="mt-1 text-xs text-[#645B84]">
              {normalizedQuery
                ? "Try clearing your search query."
                : "Create or sync Reel content in AI Reel Studio or import media snapshots."}
            </p>
          </div>
        ) : (
          visibleItems.map((item) => {
            const duration = formatDurationSeconds(item.video_duration_seconds);
            const views = formatCompactMetric(item.metrics?.views);
            const likes = formatCompactMetric(item.metrics?.likes);
            const comments = formatCompactMetric(item.metrics?.comments);
            const title =
              item.caption?.trim().split("\n")[0] ||
              `${item.media_product_type ?? item.media_type} Post`;

            return (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#EFEBFB] bg-[#FCFBFF] p-2.5 transition hover:border-[#D4C7FA] hover:bg-[#F7F4FF]"
              >
                <div className="flex min-w-0 flex-1 items-center gap-3">
                  <div className="relative flex h-12 w-16 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-gradient-to-br from-[#2B1557] via-[#5B21B6] to-[#9333EA] text-white">
                    <Play className="h-4 w-4 fill-white/90" aria-hidden="true" />
                    {duration ? (
                      <span className="absolute bottom-1 right-1 rounded bg-black/70 px-1 py-0.5 text-[10px] font-semibold leading-none tabular-nums">
                        {duration}
                      </span>
                    ) : null}
                  </div>

                  <div className="min-w-0 flex-1">
                    <p className="truncate font-sans text-[13px] font-semibold text-[#17112E]">
                      {title}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#6B6488]">
                      {formatShortDate(item.published_at)}
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-3 text-xs font-medium text-[#4F476E] tabular-nums">
                  <span className="inline-flex items-center gap-1" title="Views / Plays">
                    <Eye className="h-3.5 w-3.5 text-[#7E7699]" aria-hidden="true" />
                    {views ?? "—"}
                  </span>
                  <span className="inline-flex items-center gap-1" title="Likes">
                    <Heart className="h-3.5 w-3.5 text-rose-500" aria-hidden="true" />
                    {likes ?? "—"}
                  </span>
                  <span className="inline-flex items-center gap-1" title="Comments">
                    <MessageCircle className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />
                    {comments ?? "—"}
                  </span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
