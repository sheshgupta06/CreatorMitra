"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  Hash,
  Heart,
  Layers,
  Link as LinkIcon,
  MessageCircle,
  Sparkles,
  Upload,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout, ProfileSelectorBar } from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { useCreatorWorkspace } from "@/hooks/useCreatorWorkspace";
import { ApiClientError } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { creatorDataApi } from "@/lib/creator-data-api";
import type { CreatorMediaItem } from "@/lib/creator-data-types";
import { formatCompactMetric, formatShortDate } from "@/lib/dashboard-helpers";
import { modulesApi, type ContentAnalyzeResponse } from "@/lib/modules-api";

type AnalyzerTab = "overview" | "caption" | "hashtags" | "recommendations";

export default function ContentAnalyzerPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <ContentAnalyzerWorkspace />
    </ProtectedRoute>
  );
}

function ContentAnalyzerWorkspace() {
  const {
    profileOptions,
    selectedProfileId,
    setSelectedProfileId,
    loading: loadingProfiles,
  } = useCreatorWorkspace();

  const [searchQuery, setSearchQuery] = useState("");
  const [mediaItems, setMediaItems] = useState<CreatorMediaItem[]>([]);
  const [loadingMedia, setLoadingMedia] = useState(false);

  const [inputMode, setInputMode] = useState<"synced" | "url" | "caption">("synced");
  const [selectedMediaId, setSelectedMediaId] = useState<string>("");
  const [contentUrl, setContentUrl] = useState("");
  const [captionInput, setCaptionInput] = useState("");
  const [contentType, setContentType] = useState<"REEL" | "POST" | "CAROUSEL">("REEL");

  const [activeTab, setActiveTab] = useState<AnalyzerTab>("overview");
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<ContentAnalyzeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSyncedMedia = useCallback(async () => {
    if (!selectedProfileId) {
      setMediaItems([]);
      setSelectedMediaId("");
      return;
    }
    setLoadingMedia(true);
    try {
      const res = await creatorDataApi.listCreatorMedia(selectedProfileId, {
        page: 1,
        page_size: 20,
      });
      setMediaItems(res.items);
      if (res.items.length > 0) {
        setSelectedMediaId(res.items[0].id);
      } else {
        setSelectedMediaId("");
      }
    } catch {
      setMediaItems([]);
    } finally {
      setLoadingMedia(false);
    }
  }, [selectedProfileId]);

  useEffect(() => {
    void loadSyncedMedia();
  }, [loadSyncedMedia]);

  const handleAnalyze = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAnalyzing(true);
    setError(null);
    try {
      const payload =
        inputMode === "synced"
          ? {
              creator_profile_id: selectedProfileId,
              media_id: selectedMediaId || null,
            }
          : inputMode === "url"
            ? {
                creator_profile_id: selectedProfileId,
                content_url: contentUrl.trim(),
                caption: captionInput.trim() || null,
                content_type: contentType,
              }
            : {
                creator_profile_id: selectedProfileId,
                caption: captionInput.trim(),
                content_type: contentType,
              };

      const res = await modulesApi.analyzeContent(payload);
      setAnalysis(res);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to analyze content. Provide a valid synced item, URL, or caption."
      );
    } finally {
      setAnalyzing(false);
    }
  };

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
              <Layers className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                Content Analyzer
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Evaluate captions, hashtags, hooks, and available engagement signals without
                fabricated metrics.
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

        {error ? (
          <StatusAlert tone="error" title="Analysis Failed" description={error} />
        ) : null}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <form
            onSubmit={(e) => void handleAnalyze(e)}
            className="space-y-4 rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4"
          >
            <div>
              <h2 className="font-sans text-base font-bold text-[#17112E]">
                Analyze Content
              </h2>
              <p className="text-xs text-[#645B84]">
                Select synced content, paste an Instagram URL, or analyze draft caption text.
              </p>
            </div>

            <div className="grid grid-cols-3 gap-1.5 rounded-xl bg-[#FAF8FF] p-1">
              {(
                [
                  { id: "synced", label: "Synced Post" },
                  { id: "url", label: "Reel / URL" },
                  { id: "caption", label: "Caption Text" },
                ] as const
              ).map((mode) => (
                <button
                  key={mode.id}
                  type="button"
                  onClick={() => setInputMode(mode.id)}
                  className={cn(
                    "rounded-lg px-2 py-1.5 text-xs font-semibold transition",
                    inputMode === mode.id
                      ? "bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-white shadow-xs"
                      : "text-[#5C5478] hover:text-[#17112E]"
                  )}
                >
                  {mode.label}
                </button>
              ))}
            </div>

            {inputMode === "synced" ? (
              <div className="space-y-2">
                <label
                  htmlFor="synced-media-select"
                  className="block text-xs font-semibold text-[#2A1F4D]"
                >
                  Select synced media
                </label>
                {loadingMedia ? (
                  <div className="h-10 animate-pulse rounded-xl bg-[#FAF8FF]" />
                ) : mediaItems.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-3 text-xs text-[#645B84]">
                    No synced posts or Reels found for this profile. Switch to &ldquo;Reel /
                    URL&rdquo; or &ldquo;Caption Text&rdquo; to analyze directly.
                  </p>
                ) : (
                  <select
                    id="synced-media-select"
                    value={selectedMediaId}
                    onChange={(e) => setSelectedMediaId(e.target.value)}
                    className="h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs font-medium text-[#17112E] focus:border-[#8B5CF6] focus:outline-none"
                  >
                    {mediaItems.map((item) => (
                      <option key={item.id} value={item.id}>
                        {(item.caption?.split("\n")[0] || item.media_type).slice(0, 48)} (
                        {formatShortDate(item.published_at)})
                      </option>
                    ))}
                  </select>
                )}
              </div>
            ) : null}

            {inputMode === "url" ? (
              <div className="space-y-2.5">
                <label
                  htmlFor="content-url-input"
                  className="block text-xs font-semibold text-[#2A1F4D]"
                >
                  Public Instagram Reel or Post URL
                </label>
                <div className="relative">
                  <LinkIcon
                    className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#7E7699]"
                    aria-hidden="true"
                  />
                  <input
                    id="content-url-input"
                    type="url"
                    value={contentUrl}
                    onChange={(e) => setContentUrl(e.target.value)}
                    placeholder="https://www.instagram.com/reel/..."
                    className="h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] pl-9 pr-3 text-xs text-[#17112E] focus:border-[#8B5CF6] focus:outline-none"
                  />
                </div>
              </div>
            ) : null}

            {inputMode !== "synced" ? (
              <>
                <div className="space-y-1.5">
                  <label
                    htmlFor="content-type-select"
                    className="block text-xs font-semibold text-[#2A1F4D]"
                  >
                    Content Type
                  </label>
                  <select
                    id="content-type-select"
                    value={contentType}
                    onChange={(e) =>
                      setContentType(e.target.value as "REEL" | "POST" | "CAROUSEL")
                    }
                    className="h-9 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs font-medium text-[#17112E]"
                  >
                    <option value="REEL">Instagram Reel</option>
                    <option value="POST">Instagram Post</option>
                    <option value="CAROUSEL">Carousel</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="caption-input"
                    className="block text-xs font-semibold text-[#2A1F4D]"
                  >
                    Caption / Script Text {inputMode === "url" ? "(optional)" : ""}
                  </label>
                  <textarea
                    id="caption-input"
                    rows={5}
                    value={captionInput}
                    onChange={(e) => setCaptionInput(e.target.value)}
                    placeholder="Paste your Reel caption, hook, and hashtags..."
                    className="w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] p-3 text-xs text-[#17112E] placeholder:text-[#8E86A8] focus:border-[#8B5CF6] focus:outline-none"
                  />
                </div>

                <div className="rounded-xl border border-dashed border-[#DDD3FA] bg-[#FAF8FF] p-3 text-[11px] text-[#645B84]">
                  <div className="flex items-center gap-2 font-semibold text-[#4C1D95]">
                    <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                    Direct video upload analysis
                  </div>
                  <p className="mt-1">
                    Client-side video transcoding is not active yet; paste your caption or select
                    synced Reels for immediate evaluation.
                  </p>
                </div>
              </>
            ) : null}

            <Button
              type="submit"
              variant="primary"
              disabled={analyzing || (inputMode === "synced" && !selectedMediaId)}
              className="w-full rounded-xl bg-gradient-to-r from-[#8B5CF6] via-[#A855F7] to-[#EC4899] text-xs font-semibold"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              {analyzing ? "Analyzing..." : "Analyze Content"}
            </Button>
          </form>

          <div className="space-y-5 lg:col-span-8">
            <div className="flex flex-wrap gap-2">
              {(
                [
                  { id: "overview", label: "Analysis Overview" },
                  { id: "caption", label: "Caption Analysis" },
                  { id: "hashtags", label: "Hashtag Analysis" },
                  { id: "recommendations", label: "AI Recommendations" },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={cn(
                    "rounded-xl border px-3.5 py-2 text-xs font-semibold transition",
                    activeTab === tab.id
                      ? "border-transparent bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-white shadow-xs"
                      : "border-[#EAE5FB] bg-white text-[#4F476E] hover:bg-[#FAF8FF]"
                  )}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {!analysis ? (
              <div className="rounded-2xl border border-dashed border-[#DDD3FA] bg-white p-10 text-center">
                <p className="font-sans text-base font-bold text-[#17112E]">
                  Ready to analyze content
                </p>
                <p className="mt-1 text-xs text-[#645B84]">
                  Choose a synced post/Reel or enter a URL or caption on the left and click
                  &ldquo;Analyze Content&rdquo;.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="font-sans text-base font-bold text-[#17112E]">
                        Content Analysis Overview
                      </h2>
                      <p className="text-xs text-[#645B84]">
                        Type: {analysis.content_type}
                        {analysis.published_at
                          ? ` · Published ${formatShortDate(analysis.published_at)}`
                          : ""}
                      </p>
                    </div>
                    <span className="rounded-full bg-[#EFEBFB] px-3 py-1 text-[11px] font-semibold text-[#6D28D9]">
                      AI-Assisted Evaluation
                    </span>
                  </div>

                  {analysis.caption ? (
                    <p className="mt-3 whitespace-pre-line rounded-xl bg-[#FAF8FF] p-3 text-xs leading-relaxed text-[#241B44]">
                      {analysis.caption}
                    </p>
                  ) : null}

                  <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="rounded-xl border border-[#EFEBFB] p-3">
                      <dt className="flex items-center gap-1 text-[11px] text-[#6B6488]">
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" /> Views
                      </dt>
                      <dd className="mt-1 font-sans text-base font-bold text-[#17112E] tabular-nums">
                        {formatCompactMetric(analysis.metrics.views) ?? "Unavailable"}
                      </dd>
                    </div>
                    <div className="rounded-xl border border-[#EFEBFB] p-3">
                      <dt className="flex items-center gap-1 text-[11px] text-[#6B6488]">
                        <Heart className="h-3.5 w-3.5 text-rose-500" aria-hidden="true" /> Likes
                      </dt>
                      <dd className="mt-1 font-sans text-base font-bold text-[#17112E] tabular-nums">
                        {formatCompactMetric(analysis.metrics.likes) ?? "Unavailable"}
                      </dd>
                    </div>
                    <div className="rounded-xl border border-[#EFEBFB] p-3">
                      <dt className="flex items-center gap-1 text-[11px] text-[#6B6488]">
                        <MessageCircle className="h-3.5 w-3.5 text-[#7C3AED]" aria-hidden="true" />{" "}
                        Comments
                      </dt>
                      <dd className="mt-1 font-sans text-base font-bold text-[#17112E] tabular-nums">
                        {formatCompactMetric(analysis.metrics.comments) ?? "Unavailable"}
                      </dd>
                    </div>
                    <div className="rounded-xl border border-[#EFEBFB] p-3">
                      <dt className="text-[11px] text-[#6B6488]">Saves</dt>
                      <dd className="mt-1 font-sans text-base font-bold text-[#17112E] tabular-nums">
                        {formatCompactMetric(analysis.metrics.saves) ?? "Unavailable"}
                      </dd>
                    </div>
                  </dl>
                </section>

                {activeTab === "overview" || activeTab === "caption" ? (
                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5">
                      <h3 className="font-sans text-sm font-bold text-emerald-900">
                        Content Strengths
                      </h3>
                      <ul className="mt-3 space-y-2 text-xs text-[#2D244B]">
                        {analysis.strengths.map((s, idx) => (
                          <li key={idx} className="flex items-start gap-2">
                            <CheckCircle2
                              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600"
                              aria-hidden="true"
                            />
                            <span>{s}</span>
                          </li>
                        ))}
                      </ul>
                    </section>

                    <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5">
                      <h3 className="font-sans text-sm font-bold text-rose-900">
                        Content Weaknesses
                      </h3>
                      <ul className="mt-3 space-y-2 text-xs text-[#2D244B]">
                        {analysis.weaknesses.length === 0 ? (
                          <li className="text-[#645B84]">
                            No structural caption weaknesses detected.
                          </li>
                        ) : (
                          analysis.weaknesses.map((w, idx) => (
                            <li key={idx} className="flex items-start gap-2">
                              <AlertTriangle
                                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600"
                                aria-hidden="true"
                              />
                              <span>{w}</span>
                            </li>
                          ))
                        )}
                      </ul>
                    </section>
                  </div>
                ) : null}

                {activeTab === "hashtags" ? (
                  <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5">
                    <div className="flex items-center justify-between">
                      <h3 className="flex items-center gap-2 font-sans text-sm font-bold text-[#17112E]">
                        <Hash className="h-4 w-4 text-[#7C3AED]" aria-hidden="true" />
                        Hashtag Analysis ({analysis.hashtag_analysis.count})
                      </h3>
                      <span className="rounded-full bg-[#FAF8FF] px-2.5 py-0.5 text-xs font-semibold text-[#5B21B6]">
                        {analysis.hashtag_analysis.assessment}
                      </span>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2">
                      {analysis.hashtag_analysis.hashtags.length === 0 ? (
                        <p className="text-xs text-[#645B84]">No hashtags detected.</p>
                      ) : (
                        analysis.hashtag_analysis.hashtags.map((tag) => (
                          <span
                            key={tag}
                            className="rounded-lg border border-[#E5DDFB] bg-[#FAF8FF] px-2.5 py-1 text-xs font-medium text-[#4C1D95]"
                          >
                            {tag}
                          </span>
                        ))
                      )}
                    </div>
                  </section>
                ) : null}

                {activeTab === "overview" || activeTab === "recommendations" ? (
                  <section className="rounded-2xl border border-[#E3DAFA] bg-gradient-to-br from-[#FAF7FF] to-white p-5">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="font-sans text-sm font-bold text-[#17112E]">
                        AI Optimization Recommendations
                      </h3>
                      <span className="rounded-full bg-[#EFEBFB] px-2.5 py-0.5 text-[10px] font-semibold uppercase text-[#6D28D9]">
                        AI-Generated
                      </span>
                    </div>
                    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {analysis.ai_optimizations.map((opt) => (
                        <div
                          key={opt.category}
                          className="rounded-xl border border-[#EAE3FA] bg-white p-3.5"
                        >
                          <p className="text-xs font-bold text-[#17112E]">{opt.title}</p>
                          <p className="mt-1 text-xs leading-relaxed text-[#5F577C]">
                            {opt.suggestion}
                          </p>
                        </div>
                      ))}
                    </div>
                    <p className="mt-3 text-[11px] text-[#7B739A]">{analysis.disclaimer}</p>
                  </section>
                ) : null}
              </div>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
