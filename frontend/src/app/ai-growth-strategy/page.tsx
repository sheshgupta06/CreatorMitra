"use client";

import {
  CheckCircle2,
  Circle,
  Clock,
  Hash,
  Lightbulb,
  Sparkles,
  Target,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout, ProfileSelectorBar } from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { useCreatorWorkspace } from "@/hooks/useCreatorWorkspace";
import { ApiClientError } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatCompactMetric, formatRelativeSyncTime } from "@/lib/dashboard-helpers";
import { growthStrategyApi } from "@/lib/growth-strategy-api";
import type { GrowthStrategyResponse, TaskStatus } from "@/lib/growth-strategy-types";

const GOAL_OPTIONS = [
  "Grow followers",
  "Improve engagement",
  "Increase content consistency",
  "Improve content quality",
  "Build creator brand",
] as const;

const TIMEFRAME_OPTIONS = [
  { label: "Next 30 Days", days: 30 },
  { label: "Next 90 Days", days: 90 },
  { label: "Next 7 Days", days: 7 },
] as const;

export default function AIGrowthStrategyPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <AIGrowthStrategyWorkspace />
    </ProtectedRoute>
  );
}

function AIGrowthStrategyWorkspace() {
  const {
    profileOptions,
    selectedProfileId,
    setSelectedProfileId,
    selectedProfile,
    loading: loadingProfiles,
  } = useCreatorWorkspace();

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedGoal, setSelectedGoal] = useState<string>(GOAL_OPTIONS[0]);
  const [targetNote, setTargetNote] = useState("");
  const [timeframeDays, setTimeframeDays] = useState<number>(30);
  const [focusTopics, setFocusTopics] = useState<string[]>(["Reels", "Carousels"]);

  const [strategy, setStrategy] = useState<GrowthStrategyResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [updatingTaskId, setUpdatingTaskId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadStrategy = useCallback(async () => {
    if (!selectedProfileId) {
      setStrategy(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await growthStrategyApi.getLatestStrategy({
        creator_id: selectedProfileId,
      });
      setStrategy(res);
    } catch (err) {
      setStrategy(null);
      if (!(err instanceof ApiClientError && err.statusCode === 404)) {
        setError(
          err instanceof ApiClientError ? err.message : "Failed to load growth strategy."
        );
      }
    } finally {
      setLoading(false);
    }
  }, [selectedProfileId]);

  useEffect(() => {
    void loadStrategy();
  }, [loadStrategy]);

  const handleGenerate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedProfileId) return;
    setGenerating(true);
    setError(null);
    try {
      const goalString = [
        selectedGoal,
        targetNote.trim() ? `Target: ${targetNote.trim()}` : "",
        focusTopics.length ? `Focus: ${focusTopics.join(", ")}` : "",
      ]
        .filter(Boolean)
        .join(" | ");

      const end = new Date();
      const start = new Date();
      start.setDate(start.getDate() - timeframeDays);

      const generated = await growthStrategyApi.generateStrategy({
        creator_id: selectedProfileId,
        focus_goal: goalString,
        start_date: start.toISOString().slice(0, 10),
        end_date: end.toISOString().slice(0, 10),
        idea_count: 4,
      });
      setStrategy(generated);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to generate growth strategy."
      );
    } finally {
      setGenerating(false);
    }
  };

  const handleToggleTask = async (taskId: string, current: TaskStatus) => {
    const next: TaskStatus =
      current === "completed" ? "pending" : current === "pending" ? "in_progress" : "completed";
    setUpdatingTaskId(taskId);
    try {
      await growthStrategyApi.updateTaskStatus(taskId, next);
      await loadStrategy();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to update task.");
    } finally {
      setUpdatingTaskId(null);
    }
  };

  const toggleTopic = (topic: string) => {
    setFocusTopics((prev) =>
      prev.includes(topic) ? prev.filter((t) => t !== topic) : [...prev, topic]
    );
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
            <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#EDE9FE] to-[#FCE7F3] text-[#7C3AED]">
              <Sparkles className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                AI Growth Strategy
              </h1>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Evidence-backed growth plans tailored to your selected Instagram profile.
                Recommendations are clearly separated from measured results.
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
          <StatusAlert tone="error" title="Strategy Error" description={error} />
        ) : null}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <form
            onSubmit={(e) => void handleGenerate(e)}
            className="space-y-4 rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-4"
          >
            <div className="flex items-center gap-2">
              <Target className="h-4 w-4 text-[#7C3AED]" aria-hidden="true" />
              <h2 className="font-sans text-base font-bold text-[#17112E]">Creator Goals</h2>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="strategy-goal"
                className="block text-xs font-semibold text-[#2A1F4D]"
              >
                Primary Goal
              </label>
              <select
                id="strategy-goal"
                value={selectedGoal}
                onChange={(e) => setSelectedGoal(e.target.value)}
                className="h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs font-medium text-[#17112E]"
              >
                {GOAL_OPTIONS.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="strategy-target"
                className="block text-xs font-semibold text-[#2A1F4D]"
              >
                Target Focus (optional)
              </label>
              <input
                id="strategy-target"
                type="text"
                value={targetNote}
                onChange={(e) => setTargetNote(e.target.value)}
                placeholder="e.g. Consistent 3x weekly Reels"
                className="h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs text-[#17112E]"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="strategy-timeframe"
                className="block text-xs font-semibold text-[#2A1F4D]"
              >
                Analysis Window
              </label>
              <select
                id="strategy-timeframe"
                value={timeframeDays}
                onChange={(e) => setTimeframeDays(Number(e.target.value))}
                className="h-10 w-full rounded-xl border border-[#DDD3FA] bg-[#FAF9FF] px-3 text-xs font-medium text-[#17112E]"
              >
                {TIMEFRAME_OPTIONS.map((opt) => (
                  <option key={opt.days} value={opt.days}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <p className="text-xs font-semibold text-[#2A1F4D]">Content Focus</p>
              <div className="flex flex-wrap gap-1.5">
                {["Reels", "Carousels", "Posts", "Tutorials", "Tools & Resources"].map(
                  (topic) => {
                    const active = focusTopics.includes(topic);
                    return (
                      <button
                        key={topic}
                        type="button"
                        onClick={() => toggleTopic(topic)}
                        className={cn(
                          "rounded-full border px-2.5 py-1 text-[11px] font-semibold transition",
                          active
                            ? "border-[#8B5CF6] bg-[#EFEBFB] text-[#5B21B6]"
                            : "border-[#EAE5FB] bg-white text-[#645B84] hover:bg-[#FAF8FF]"
                        )}
                      >
                        {topic}
                      </button>
                    );
                  }
                )}
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              disabled={generating || !selectedProfileId}
              className="w-full rounded-xl bg-gradient-to-r from-[#8B5CF6] via-[#A855F7] to-[#EC4899] text-xs font-semibold"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              {generating ? "Generating Strategy..." : "Generate Growth Strategy"}
            </Button>
          </form>

          <div className="space-y-5 lg:col-span-8">
            <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-sans text-sm font-bold text-[#17112E]">
                    Current Profile Analysis
                  </h2>
                  <p className="text-xs text-[#645B84]">
                    Measured profile snapshot used as strategy context
                  </p>
                </div>
                <span className="rounded-full bg-[#EFEBFB] px-2.5 py-0.5 text-[11px] font-semibold text-[#5B21B6]">
                  Measured Data
                </span>
              </div>

              {selectedProfile ? (
                <div className="mt-3 grid grid-cols-2 gap-3 rounded-xl bg-[#FAF8FF] p-3.5 sm:grid-cols-4">
                  <div>
                    <p className="text-xs font-bold text-[#17112E]">
                      @{selectedProfile.username}
                    </p>
                    <p className="truncate text-[11px] text-[#645B84]">
                      {selectedProfile.displayName}
                    </p>
                  </div>
                  <div>
                    <p className="font-sans text-base font-bold text-[#17112E] tabular-nums">
                      {formatCompactMetric(selectedProfile.followersCount) ?? "—"}
                    </p>
                    <p className="text-[11px] text-[#6B6488]">Followers</p>
                  </div>
                  <div>
                    <p className="font-sans text-base font-bold text-[#17112E] tabular-nums">
                      {formatCompactMetric(selectedProfile.mediaCount) ?? "—"}
                    </p>
                    <p className="text-[11px] text-[#6B6488]">Posts</p>
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-[#2C214D]">
                      {formatRelativeSyncTime(selectedProfile.lastSyncedAt)}
                    </p>
                    <p className="text-[11px] text-[#6B6488]">Last Sync</p>
                  </div>
                </div>
              ) : (
                <p className="mt-3 text-xs text-[#645B84]">
                  Import a public Instagram profile first to generate a personalized strategy.
                </p>
              )}
            </section>

            {loading ? (
              <div className="h-48 animate-pulse rounded-2xl bg-white" />
            ) : !strategy ? (
              <div className="rounded-2xl border border-dashed border-[#DDD3FA] bg-white p-8 text-center">
                <p className="font-sans text-sm font-semibold text-[#17112E]">
                  No growth strategy generated yet for this profile
                </p>
                <p className="mt-1 text-xs text-[#645B84]">
                  Select your goal on the left and click &ldquo;Generate Growth Strategy&rdquo;.
                </p>
              </div>
            ) : (
              <>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="font-sans text-sm font-bold text-[#17112E]">
                        Content Strategy
                      </h3>
                      <span className="rounded-full bg-[#EFEBFB] px-2 py-0.5 text-[10px] font-semibold text-[#6D28D9]">
                        AI Recommendation
                      </span>
                    </div>
                    <ul className="mt-3 space-y-2 text-xs text-[#332A54]">
                      {strategy.narrative.content_strategy.map((line, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <CheckCircle2
                            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#7C3AED]"
                            aria-hidden="true"
                          />
                          <span>{line}</span>
                        </li>
                      ))}
                    </ul>
                  </section>

                  <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="font-sans text-sm font-bold text-[#17112E]">
                        Posting Frequency &amp; Opportunities
                      </h3>
                      <span className="rounded-full bg-[#EFEBFB] px-2 py-0.5 text-[10px] font-semibold text-[#6D28D9]">
                        AI Recommendation
                      </span>
                    </div>
                    <ul className="mt-3 space-y-2 text-xs text-[#332A54]">
                      {strategy.narrative.posting_consistency_recommendations
                        .slice(0, 3)
                        .map((line, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <Clock
                              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#7C3AED]"
                              aria-hidden="true"
                            />
                            <span>{line}</span>
                          </li>
                        ))}
                      {strategy.narrative.growth_opportunities.slice(0, 2).map((line, i) => (
                        <li key={`opp-${i}`} className="flex items-start gap-2">
                          <Lightbulb
                            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600"
                            aria-hidden="true"
                          />
                          <span>{line}</span>
                        </li>
                      ))}
                    </ul>
                  </section>
                </div>

                {strategy.action_plan_7_day ? (
                  <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <h3 className="font-sans text-sm font-bold text-[#17112E]">
                          Weekly Action Plan (7 Days)
                        </h3>
                        <p className="text-xs text-[#645B84]">
                          Click tasks to update persisted progress (v{strategy.version_number})
                        </p>
                      </div>
                      <span className="rounded-full bg-[#EFEBFB] px-2.5 py-0.5 text-[10px] font-semibold text-[#6D28D9]">
                        AI Recommendation
                      </span>
                    </div>
                    <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                      {strategy.action_plan_7_day.tasks.map((task) => {
                        const completed = task.status === "completed";
                        return (
                          <button
                            key={task.id}
                            type="button"
                            disabled={updatingTaskId === task.id}
                            onClick={() => void handleToggleTask(task.id, task.status)}
                            className={cn(
                              "flex items-start gap-2.5 rounded-xl border p-3 text-left transition",
                              completed
                                ? "border-emerald-200 bg-emerald-50/70"
                                : "border-[#EFEBFB] bg-[#FAF8FF] hover:border-[#C4B5FD]"
                            )}
                          >
                            {completed ? (
                              <CheckCircle2
                                className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                                aria-hidden="true"
                              />
                            ) : (
                              <Circle
                                className="mt-0.5 h-4 w-4 shrink-0 text-[#7C3AED]"
                                aria-hidden="true"
                              />
                            )}
                            <div className="min-w-0">
                              <p className="text-[11px] font-bold text-[#6D28D9]">
                                Day {task.day_number} · {task.status.replace("_", " ")}
                              </p>
                              <p className="mt-0.5 text-xs font-semibold text-[#17112E]">
                                {task.title}
                              </p>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </section>
                ) : null}

                {strategy.content_ideas.length > 0 ? (
                  <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5">
                    <h3 className="flex items-center gap-2 font-sans text-sm font-bold text-[#17112E]">
                      <Hash className="h-4 w-4 text-[#7C3AED]" aria-hidden="true" />
                      Suggested Content Ideas ({strategy.content_ideas.length})
                    </h3>
                    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {strategy.content_ideas.map((idea) => (
                        <div
                          key={idea.id}
                          className="rounded-xl border border-[#EFEBFB] bg-[#FAF8FF] p-3"
                        >
                          <p className="text-[11px] font-bold uppercase text-[#6D28D9]">
                            {idea.format_type} · {idea.content_category}
                          </p>
                          <p className="mt-0.5 text-xs font-bold text-[#17112E]">
                            {idea.title}
                          </p>
                          <p className="mt-1 text-[11px] text-[#5F577C]">
                            Hook: {idea.opening_hook}
                          </p>
                        </div>
                      ))}
                    </div>
                  </section>
                ) : null}
              </>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
