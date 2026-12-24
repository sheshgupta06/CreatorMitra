"use client";

import {
  CheckCircle2,
  Circle,
  Clock,
  Lightbulb,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { DashboardLayout } from "@/components/dashboard";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  LoadingState,
  StatusAlert,
  TextField,
} from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { creatorDataApi } from "@/lib/creator-data-api";
import type { CreatorProfileSummary } from "@/lib/creator-data-types";
import { growthStrategyApi } from "@/lib/growth-strategy-api";
import type {
  ActionPlanTaskItem,
  ContentIdeaFormat,
  FeedbackStatus,
  GeneratedContentIdeaItem,
  GrowthRecommendationItem,
  GrowthStrategyResponse,
  PriorityLevel,
  TaskStatus,
} from "@/lib/growth-strategy-types";

function priorityBadgeTone(priority: PriorityLevel): "error" | "warning" | "info" | "neutral" {
  if (priority === "critical") return "error";
  if (priority === "high") return "warning";
  if (priority === "medium") return "info";
  return "neutral";
}

function nextTaskStatus(current: TaskStatus): TaskStatus {
  if (current === "pending") return "in_progress";
  if (current === "in_progress") return "completed";
  if (current === "completed") return "pending";
  return "pending";
}

export default function GrowthStrategyPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <GrowthStrategyWorkspace />
    </ProtectedRoute>
  );
}

function GrowthStrategyWorkspace() {
  const [profiles, setProfiles] = useState<CreatorProfileSummary[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>("");
  const [focusGoal, setFocusGoal] = useState<string>("");
  const [formatFilter, setFormatFilter] = useState<ContentIdeaFormat | "ALL">("ALL");

  const [searchQuery, setSearchQuery] = useState<string>("");
  const [strategy, setStrategy] = useState<GrowthStrategyResponse | null>(null);
  const [extraIdeas, setExtraIdeas] = useState<GeneratedContentIdeaItem[]>([]);
  const [loadingInitial, setLoadingInitial] = useState<boolean>(true);
  const [loadingStrategy, setLoadingStrategy] = useState<boolean>(false);
  const [generatingStrategy, setGeneratingStrategy] = useState<boolean>(false);
  const [generatingIdeas, setGeneratingIdeas] = useState<boolean>(false);
  const [busyTaskId, setBusyTaskId] = useState<string | null>(null);
  const [busyRecId, setBusyRecId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [noticeMsg, setNoticeMsg] = useState<string | null>(null);

  const activeProfile = profiles.find((p) => p.id === selectedProfileId) ?? null;

  const loadStrategyForProfile = useCallback(async (profile: CreatorProfileSummary) => {
    setLoadingStrategy(true);
    setErrorMsg(null);
    setNoticeMsg(null);
    try {
      const latest = await growthStrategyApi.getLatestStrategy({
        creator_id: profile.id,
        source_type: profile.provenance.source_type,
      });
      setStrategy(latest);
      setExtraIdeas(latest.content_ideas);
    } catch (err) {
      if (err instanceof ApiClientError && err.statusCode === 404) {
        setStrategy(null);
        setExtraIdeas([]);
      } else {
        setErrorMsg(
          err instanceof Error ? err.message : "Failed to load active growth strategy."
        );
      }
    } finally {
      setLoadingStrategy(false);
    }
  }, []);

  const loadProfilesAndInitialStrategy = useCallback(async () => {
    setLoadingInitial(true);
    setErrorMsg(null);
    try {
      const res = await creatorDataApi.listMyCreatorProfiles({
        page: 1,
        page_size: 20,
        include_synthetic: true,
        include_public_research: true,
      });
      setProfiles(res.items);
      if (res.items.length > 0) {
        const first = res.items[0];
        setSelectedProfileId(first.id);
        await loadStrategyForProfile(first);
      } else {
        setStrategy(null);
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Unable to load creator profiles."
      );
    } finally {
      setLoadingInitial(false);
    }
  }, [loadStrategyForProfile]);

  useEffect(() => {
    void loadProfilesAndInitialStrategy();
  }, [loadProfilesAndInitialStrategy]);

  const handleProfileChange = async (profileId: string) => {
    setSelectedProfileId(profileId);
    const chosen = profiles.find((p) => p.id === profileId);
    if (chosen) {
      await loadStrategyForProfile(chosen);
    }
  };

  const handleGenerateStrategy = async () => {
    if (!activeProfile) return;
    setGeneratingStrategy(true);
    setErrorMsg(null);
    setNoticeMsg(null);
    try {
      const generated = await growthStrategyApi.generateStrategy({
        creator_id: activeProfile.id,
        source_type: activeProfile.provenance.source_type,
        focus_goal: focusGoal.trim() || null,
        idea_count: 4,
      });
      setStrategy(generated);
      setExtraIdeas(generated.content_ideas);
      setNoticeMsg(
        generated.generation_mode === "ai_generated"
          ? `Strategy v${generated.version_number} generated via ${generated.ai_provider}.`
          : `Strategy v${generated.version_number} generated using verified deterministic fallback engine.`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not generate growth strategy."
      );
    } finally {
      setGeneratingStrategy(false);
    }
  };

  const handleGenerateMoreIdeas = async () => {
    if (!activeProfile) return;
    setGeneratingIdeas(true);
    setErrorMsg(null);
    try {
      const resp = await growthStrategyApi.generateContentIdeas({
        creator_id: activeProfile.id,
        source_type: activeProfile.provenance.source_type,
        count: 3,
        focus_topic: focusGoal.trim() || null,
        format_preference: formatFilter === "ALL" ? null : formatFilter,
      });
      setExtraIdeas((prev) => [...resp.items, ...prev]);
      setNoticeMsg(`Generated ${resp.items.length} fresh personalized content ideas.`);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to generate content ideas."
      );
    } finally {
      setGeneratingIdeas(false);
    }
  };

  const handleCycleTaskStatus = async (task: ActionPlanTaskItem) => {
    const nextStatus = nextTaskStatus(task.status);
    setBusyTaskId(task.id);
    setErrorMsg(null);
    try {
      const updated = await growthStrategyApi.updateTaskStatus(task.id, nextStatus);
      setStrategy((prev) => {
        if (!prev) return prev;
        const patchPlan = (plan: typeof prev.action_plan_7_day) =>
          plan
            ? {
                ...plan,
                tasks: plan.tasks.map((item) => (item.id === updated.id ? updated : item)),
              }
            : null;
        return {
          ...prev,
          action_plan_7_day: patchPlan(prev.action_plan_7_day),
          action_plan_30_day: patchPlan(prev.action_plan_30_day),
        };
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to update task status.");
    } finally {
      setBusyTaskId(null);
    }
  };

  const handleRecommendationFeedback = async (
    rec: GrowthRecommendationItem,
    helpful: boolean,
    feedbackStatus: FeedbackStatus
  ) => {
    setBusyRecId(rec.id);
    setErrorMsg(null);
    try {
      const updated = await growthStrategyApi.submitRecommendationFeedback(rec.id, {
        helpful,
        status: feedbackStatus,
      });
      setStrategy((prev) =>
        prev
          ? {
              ...prev,
              recommendations: prev.recommendations.map((item) =>
                item.id === updated.id ? updated : item
              ),
            }
          : prev
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save recommendation feedback.");
    } finally {
      setBusyRecId(null);
    }
  };

  const displayedIdeas =
    formatFilter === "ALL"
      ? extraIdeas
      : extraIdeas.filter((idea) => idea.format_type === formatFilter);

  return (
    <DashboardLayout
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      notifications={[]}
    >
      <section className="rounded-2xl border border-borderSubtle bg-canvas p-5 shadow-card sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="info">Module 7 — AI Growth Strategy</Badge>
              {strategy ? (
                <Badge
                  tone={strategy.generation_mode === "ai_generated" ? "success" : "neutral"}
                >
                  {strategy.generation_mode === "ai_generated"
                    ? `AI Generated (${strategy.ai_provider})`
                    : "Deterministic Fallback"}
                </Badge>
              ) : null}
              {strategy?.provenance.is_synthetic ? (
                <Badge tone="warning">Synthetic Demo Dataset</Badge>
              ) : null}
              {strategy?.provenance.is_public_research ? (
                <Badge tone="warning">Public Research Source</Badge>
              ) : null}
            </div>
            <h1 className="font-sans text-xl font-bold tracking-tight text-ink-primary sm:text-2xl">
              AI Growth Strategy &amp; Action Planner
            </h1>
            <p className="max-w-2xl text-sm text-ink-secondary">
              Evidence-backed strategy recommendations, tailored Reel and Carousel ideas, and
              trackable 7-day and 30-day execution steps built directly from your analyzed metrics.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link href="/dashboard">
              <Button variant="outline" size="sm">
                Back to Dashboard
              </Button>
            </Link>
            <Button
              variant="primary"
              size="md"
              disabled={!activeProfile || generatingStrategy || loadingInitial}
              onClick={() => void handleGenerateStrategy()}
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              {generatingStrategy
                ? "Generating Strategy..."
                : strategy
                  ? "Regenerate Strategy"
                  : "Generate Growth Strategy"}
            </Button>
          </div>
        </div>

        {profiles.length > 0 ? (
          <div className="mt-5 grid grid-cols-1 gap-4 border-t border-borderSubtle pt-4 md:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="strategy-profile-select"
                className="block text-sm font-medium text-ink-primary"
              >
                Creator Profile &amp; Data Provenance
              </label>
              <select
                id="strategy-profile-select"
                value={selectedProfileId}
                onChange={(e) => void handleProfileChange(e.target.value)}
                className="h-10 w-full rounded-lg border border-borderSubtle bg-canvas px-3 text-sm text-ink-primary focus:border-brand-blue focus:outline-none focus:ring-2 focus:ring-brand-blue/20"
              >
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    @{p.username} ({p.provenance.source_type}
                    {p.followers_count !== null ? ` • ${p.followers_count.toLocaleString()} followers` : ""})
                  </option>
                ))}
              </select>
            </div>

            <TextField
              label="Optional Strategy Focus Goal"
              placeholder="e.g. Increase Reel saves and consistent 3x/week tutorials"
              value={focusGoal}
              maxLength={200}
              onChange={(e) => setFocusGoal(e.target.value)}
              hint="Guides topic focus without fabricating unsupported metrics."
            />
          </div>
        ) : null}
      </section>

      {errorMsg ? (
        <ErrorState
          title="Growth Strategy request failed"
          description={errorMsg}
          onRetry={() => void loadProfilesAndInitialStrategy()}
        />
      ) : null}

      {noticeMsg ? (
        <StatusAlert tone="info" title="Strategy Updated" description={noticeMsg} />
      ) : null}

      {loadingInitial || loadingStrategy ? (
        <LoadingState label="Analyzing creator intelligence and loading growth strategy..." />
      ) : profiles.length === 0 ? (
        <EmptyState
          title="No creator profiles found yet"
          description="Import or sync a creator profile dataset first so CreatorMitra can compute real intelligence signals and generate a grounded growth strategy."
          action={
            <Link href="/dashboard">
              <Button variant="primary" size="sm">
                Go to Dashboard
              </Button>
            </Link>
          }
        />
      ) : !strategy ? (
        <EmptyState
          title={`No strategy generated yet for @${activeProfile?.username ?? "profile"}`}
          description="Click Generate Growth Strategy above to build evidence-backed recommendations, content ideas, and a 7-day / 30-day roadmap."
          action={
            <Button
              variant="primary"
              size="sm"
              disabled={generatingStrategy}
              onClick={() => void handleGenerateStrategy()}
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              {generatingStrategy ? "Generating..." : "Generate First Strategy"}
            </Button>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Strategy Summary & Diagnostics */}
          <Card>
            <CardHeader>
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle>
                    Strategy Snapshot v{strategy.version_number}
                  </CardTitle>
                  <Badge tone="neutral">Sample: {strategy.sample_size} item(s)</Badge>
                  <Badge tone={strategy.confidence_level === "high" ? "success" : "info"}>
                    Confidence: {strategy.confidence_level}
                  </Badge>
                  <Badge tone="neutral" className="tabular-nums">
                    Coverage: {Math.round(strategy.coverage_ratio * 100)}%
                  </Badge>
                </div>
                <CardDescription>{strategy.narrative.creator_profile_summary}</CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => activeProfile && void loadStrategyForProfile(activeProfile)}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Refresh
              </Button>
            </CardHeader>

            <p className="mb-4 text-sm leading-relaxed text-ink-primary">
              {strategy.narrative.current_performance_assessment}
            </p>

            {strategy.fallback_reason ? (
              <div className="mb-4">
                <StatusAlert
                  tone="warning"
                  title="Fallback Notice"
                  description={`Generated deterministically (${strategy.fallback_reason}). All priority scores and metrics remain verified directly from your stored analytics.`}
                />
              </div>
            ) : null}

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
                <h3 className="mb-2 font-sans text-sm font-semibold text-emerald-950">
                  Observed Strengths
                </h3>
                <ul className="list-disc space-y-1.5 pl-4 text-sm text-emerald-900">
                  {strategy.narrative.strengths.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4">
                <h3 className="mb-2 font-sans text-sm font-semibold text-amber-950">
                  Detected Weaknesses &amp; Gaps
                </h3>
                <ul className="list-disc space-y-1.5 pl-4 text-sm text-amber-900">
                  {strategy.narrative.weaknesses.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>

            {strategy.narrative.limitations.length > 0 ? (
              <div className="mt-4 rounded-xl border border-borderSubtle bg-surface p-3.5">
                <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-ink-primary">
                  <ShieldAlert className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />
                  Data Boundaries &amp; Limitations
                </div>
                <ul className="list-disc space-y-1 pl-4 text-xs text-ink-secondary">
                  {strategy.narrative.limitations.map((lim, idx) => (
                    <li key={idx}>{lim}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </Card>

          {/* Prioritized Recommendations */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Prioritized Growth Recommendations</CardTitle>
                <CardDescription>
                  Ranked deterministically by Impact × Evidence Confidence / Effort
                </CardDescription>
              </div>
              <Badge tone="neutral">{strategy.recommendations.length} recommendations</Badge>
            </CardHeader>

            <div className="space-y-4">
              {strategy.recommendations.map((rec) => (
                <div
                  key={rec.id}
                  className="rounded-xl border border-borderSubtle bg-surface p-4 transition hover:border-slate-300"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={priorityBadgeTone(rec.priority)}>
                          {rec.priority.toUpperCase()} ({rec.priority_score})
                        </Badge>
                        <Badge tone="neutral">{rec.category.replace(/_/g, " ")}</Badge>
                        <Badge tone="neutral">Impact: {rec.impact_level}</Badge>
                        <Badge tone="neutral">Effort: {rec.effort_level}</Badge>
                      </div>
                      <h3 className="font-sans text-base font-semibold text-ink-primary">
                        {rec.title}
                      </h3>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <Button
                        variant={rec.feedback?.status === "helpful" ? "primary" : "outline"}
                        size="sm"
                        disabled={busyRecId === rec.id}
                        onClick={() =>
                          void handleRecommendationFeedback(rec, true, "helpful")
                        }
                      >
                        <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
                        Helpful
                      </Button>
                      <Button
                        variant={rec.feedback?.status === "applied" ? "secondary" : "outline"}
                        size="sm"
                        disabled={busyRecId === rec.id}
                        onClick={() =>
                          void handleRecommendationFeedback(rec, true, "applied")
                        }
                      >
                        Applied
                      </Button>
                      <Button
                        variant={rec.feedback?.status === "dismissed" ? "secondary" : "ghost"}
                        size="sm"
                        disabled={busyRecId === rec.id}
                        onClick={() =>
                          void handleRecommendationFeedback(rec, false, "dismissed")
                        }
                      >
                        <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </div>
                  </div>

                  <p className="mt-2 text-sm text-ink-secondary">{rec.reasoning}</p>

                  <div className="mt-3 grid grid-cols-1 gap-2 rounded-lg border border-borderSubtle bg-canvas p-3 text-xs sm:grid-cols-2">
                    <div>
                      <span className="font-semibold text-ink-primary">Required Action: </span>
                      <span className="text-ink-secondary">{rec.required_action}</span>
                    </div>
                    <div>
                      <span className="font-semibold text-ink-primary">Measurement: </span>
                      <span className="text-ink-secondary">{rec.measurement_method}</span>
                    </div>
                  </div>

                  {rec.evidence.length > 0 ? (
                    <div className="mt-2.5 flex flex-wrap gap-2">
                      {rec.evidence.map((ev, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center rounded-md border border-borderSubtle bg-canvas px-2 py-0.5 text-xs text-ink-secondary tabular-nums"
                        >
                          {ev.metric_key}: <strong className="ml-1 text-ink-primary">{ev.observed_value}</strong>
                        </span>
                      ))}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          </Card>

          {/* Personalized Content Ideas */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Personalized Content Ideas</CardTitle>
                <CardDescription>
                  Original hooks, outlines, and captions tailored to your profile performance
                </CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {(["ALL", "REEL", "CAROUSEL", "POST"] as const).map((fmt) => (
                  <Button
                    key={fmt}
                    variant={formatFilter === fmt ? "secondary" : "ghost"}
                    size="sm"
                    onClick={() => setFormatFilter(fmt)}
                  >
                    {fmt}
                  </Button>
                ))}
                <Button
                  variant="primary"
                  size="sm"
                  disabled={generatingIdeas || !activeProfile}
                  onClick={() => void handleGenerateMoreIdeas()}
                >
                  <Lightbulb className="h-3.5 w-3.5" aria-hidden="true" />
                  {generatingIdeas ? "Generating..." : "Generate More Ideas"}
                </Button>
              </div>
            </CardHeader>

            {displayedIdeas.length === 0 ? (
              <EmptyState
                title="No content ideas match this filter"
                description="Switch the format filter above or click Generate More Ideas to create fresh Reel or Carousel drafts."
              />
            ) : (
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {displayedIdeas.map((idea) => (
                  <article
                    key={idea.id}
                    className="flex flex-col justify-between rounded-xl border border-borderSubtle bg-surface p-4"
                  >
                    <div className="space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge tone="info">{idea.format_type}</Badge>
                          <Badge tone="neutral">{idea.content_category}</Badge>
                        </div>
                        <Badge
                          tone={idea.generation_mode === "ai_generated" ? "success" : "neutral"}
                        >
                          {idea.ai_provider}
                        </Badge>
                      </div>

                      <h3 className="font-sans text-base font-semibold text-ink-primary">
                        {idea.title}
                      </h3>

                      <p className="rounded-lg border border-borderSubtle bg-canvas p-2.5 text-xs text-ink-primary">
                        <strong>Opening Hook: </strong>
                        {idea.opening_hook}
                      </p>

                      <ol className="list-decimal space-y-1 pl-4 text-xs text-ink-secondary">
                        {idea.video_outline.map((step, idx) => (
                          <li key={idx}>{step}</li>
                        ))}
                      </ol>

                      <p className="text-xs text-ink-secondary">
                        <strong className="text-ink-primary">Caption Draft: </strong>
                        {idea.caption_draft}
                      </p>
                    </div>

                    <div className="mt-3 space-y-1 border-t border-borderSubtle pt-2.5 text-xs text-ink-muted">
                      <p>
                        <strong className="text-ink-secondary">CTA: </strong>
                        {idea.cta_suggestion}
                      </p>
                      <p>
                        <strong className="text-ink-secondary">Evidence: </strong>
                        {idea.supporting_evidence}
                      </p>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </Card>

          {/* 7-Day Action Plan & 30-Day Growth Roadmap */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            {strategy.action_plan_7_day ? (
              <Card>
                <CardHeader>
                  <div>
                    <CardTitle>{strategy.action_plan_7_day.title}</CardTitle>
                    <CardDescription>{strategy.action_plan_7_day.summary}</CardDescription>
                  </div>
                  <Badge tone="info">7-Day Execution</Badge>
                </CardHeader>

                <div className="space-y-2.5">
                  {strategy.action_plan_7_day.tasks.map((task) => {
                    const isDone = task.status === "completed";
                    return (
                      <div
                        key={task.id}
                        className="flex items-start justify-between gap-3 rounded-xl border border-borderSubtle bg-surface p-3"
                      >
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-semibold text-brand-purple">
                              Day {task.day_number}
                            </span>
                            <Badge tone={priorityBadgeTone(task.priority)}>{task.priority}</Badge>
                            <span className="inline-flex items-center gap-1 text-xs text-ink-muted">
                              <Clock className="h-3 w-3" aria-hidden="true" />
                              {task.estimated_effort_minutes}m
                            </span>
                          </div>
                          <p
                            className={`text-sm font-medium ${
                              isDone ? "line-through text-ink-muted" : "text-ink-primary"
                            }`}
                          >
                            {task.title}
                          </p>
                          <p className="text-xs text-ink-secondary">{task.description}</p>
                        </div>

                        <Button
                          variant={isDone ? "secondary" : "outline"}
                          size="sm"
                          disabled={busyTaskId === task.id}
                          onClick={() => void handleCycleTaskStatus(task)}
                        >
                          {isDone ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
                          ) : (
                            <Circle className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                          {task.status.replace("_", " ")}
                        </Button>
                      </div>
                    );
                  })}
                </div>
              </Card>
            ) : null}

            {strategy.action_plan_30_day ? (
              <Card>
                <CardHeader>
                  <div>
                    <CardTitle>{strategy.action_plan_30_day.title}</CardTitle>
                    <CardDescription>{strategy.action_plan_30_day.summary}</CardDescription>
                  </div>
                  <Badge tone="neutral">30-Day Roadmap</Badge>
                </CardHeader>

                <div className="space-y-3">
                  {strategy.action_plan_30_day.roadmap_phases.map((phase) => (
                    <div
                      key={phase.week_number}
                      className="rounded-xl border border-borderSubtle bg-surface p-3.5"
                    >
                      <div className="mb-1.5 flex items-center gap-2">
                        <Target className="h-3.5 w-3.5 text-brand-pink" aria-hidden="true" />
                        <h3 className="font-sans text-sm font-semibold text-ink-primary">
                          Week {phase.week_number}: {phase.theme}
                        </h3>
                      </div>
                      <ul className="list-disc space-y-1 pl-4 text-xs text-ink-secondary">
                        {phase.deliverables.map((d, idx) => (
                          <li key={idx}>{d}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>

                {strategy.narrative.measurable_kpis.length > 0 ? (
                  <div className="mt-4 space-y-2 border-t border-borderSubtle pt-3">
                    <h4 className="font-sans text-xs font-semibold uppercase tracking-wide text-ink-muted">
                      Measurable KPI Baselines
                    </h4>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {strategy.narrative.measurable_kpis.map((kpi, idx) => (
                        <div
                          key={idx}
                          className="rounded-lg border border-borderSubtle bg-canvas p-2.5 text-xs"
                        >
                          <p className="font-semibold text-ink-primary">{kpi.kpi_name}</p>
                          <p className="tabular-nums text-brand-blue">{kpi.current_value}</p>
                          <p className="mt-0.5 text-ink-muted">{kpi.target_direction}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null}
              </Card>
            ) : null}
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
