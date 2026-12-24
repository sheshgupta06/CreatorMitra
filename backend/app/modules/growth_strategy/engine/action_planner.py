"""Realistic 7-day Action Plan and 30-day Roadmap generator grounded in creator metrics."""

from dataclasses import dataclass

from app.modules.growth_strategy.engine.context_builder import StrategyAnalysisContext
from app.modules.growth_strategy.engine.recommendation_engine import RecommendationDraft
from app.modules.growth_strategy.schemas import (
    KPIBenchmarkItem,
    PriorityLevel,
    RoadmapPhaseItem,
)


@dataclass(frozen=True)
class ActionTaskDraft:
    """Normalized daily/weekly action task prior to persistence."""

    day_number: int
    week_number: int
    title: str
    description: str
    priority: PriorityLevel
    estimated_effort_minutes: int
    expected_outcome: str


@dataclass(frozen=True)
class ActionPlanDraft:
    """Normalized 7-day or 30-day plan ready for persistence."""

    plan_horizon: str  # "7_day" | "30_day"
    title: str
    summary: str
    target_kpis: list[KPIBenchmarkItem]
    roadmap_phases: list[RoadmapPhaseItem]
    tasks: list[ActionTaskDraft]


def build_measurable_kpis(ctx: StrategyAnalysisContext) -> list[KPIBenchmarkItem]:
    """Construct honest KPI baselines from observed metrics without growth guarantees."""
    eng = ctx.overview.engagement
    pat = ctx.overview.posting_patterns
    perf = ctx.overview.content_performance
    growth = ctx.overview.growth

    er_str = (
        f"{eng.overall.avg_engagement_rate_by_followers * 100:.2f}%"
        if eng.overall.avg_engagement_rate_by_followers is not None
        else "Unavailable (NULL)"
    )
    views_str = (
        f"{eng.reels.avg_views:.0f}"
        if eng.reels.avg_views is not None
        else "Unavailable (NULL)"
    )
    cadence_str = (
        f"{pat.posts_per_week:.2f} posts/wk (consistency={pat.cadence_consistency_score})"
        if pat.posts_per_week is not None
        else "Insufficient history"
    )
    median_str = (
        f"{perf.distribution.median_score:.1f}/100"
        if perf.distribution.median_score is not None
        else "Unavailable (NULL)"
    )

    kpis = [
        KPIBenchmarkItem(
            kpi_name="Average Engagement Rate by Followers",
            current_value=er_str,
            target_direction="Improve steadily via stronger save/comment CTAs over 30 days",
            measurement_window="30 days",
            measurement_method="GET /api/v1/intelligence/engagement",
        ),
        KPIBenchmarkItem(
            kpi_name="Reel Average Views",
            current_value=views_str,
            target_direction="Maintain or lift above median Reel baseline through structured hooks",
            measurement_window="Next 4 Reels",
            measurement_method="GET /api/v1/intelligence/engagement (reels.avg_views)",
        ),
        KPIBenchmarkItem(
            kpi_name="Publishing Cadence & Consistency",
            current_value=cadence_str,
            target_direction="Sustain 2-3 scheduled pieces/week (consistency >= 0.70)",
            measurement_window="30 days",
            measurement_method="GET /api/v1/intelligence/posting-patterns",
        ),
        KPIBenchmarkItem(
            kpi_name="Median Content Performance Index",
            current_value=median_str,
            target_direction="Reduce bottom-quartile outlier share",
            measurement_window="30 days",
            measurement_method="GET /api/v1/intelligence/content-performance",
        ),
    ]
    if growth.follower_history_available and growth.net_follower_change is not None:
        kpis.append(
            KPIBenchmarkItem(
                kpi_name="Observed Follower Delta",
                current_value=(
                    f"{growth.net_follower_change:+d} ({growth.follower_growth_rate_pct}%)"
                ),
                target_direction="Track net retention across consistent publishing weeks",
                measurement_window="30 days",
                measurement_method="GET /api/v1/intelligence/growth",
            )
        )
    return kpis


def build_action_plans(
    ctx: StrategyAnalysisContext,
    recommendations: list[RecommendationDraft],
) -> tuple[ActionPlanDraft, ActionPlanDraft]:
    """Generate realistic 7-day execution tasks and a structured 30-day roadmap."""
    top_cat = (
        ctx.overview.categories.dominant_categories[0].category_name
        if ctx.overview.categories.dominant_categories
        else (ctx.profile.detected_niche or "Core Creator Niche")
    )
    top_rec_title = recommendations[0].title if recommendations else "Baseline Performance Review"
    kpis = build_measurable_kpis(ctx)

    # Realistic 7-day schedule: 2 publishing slots + prep/engagement/review tasks (no spam cadence)
    seven_day_tasks = [
        ActionTaskDraft(
            day_number=1,
            week_number=1,
            title="Review Top & Bottom Content Drivers",
            description=(
                f"Inspect your top-performing items and bottom-quartile outliers in '{top_cat}' "
                f"focused on priority: {top_rec_title}."
            ),
            priority="high",
            estimated_effort_minutes=25,
            expected_outcome="2 concrete hook/format lessons documented for this week's drafts.",
        ),
        ActionTaskDraft(
            day_number=2,
            week_number=1,
            title="Script Reel #1 with 3-Second Problem Hook",
            description=(
                f"Draft a concise 25-40s Reel outline for '{top_cat}' opening directly with the "
                "viewer's concrete question and a single CTA."
            ),
            priority="high",
            estimated_effort_minutes=35,
            expected_outcome="Production-ready Reel script + caption ready ahead of publish day.",
        ),
        ActionTaskDraft(
            day_number=3,
            week_number=1,
            title="Publish Reel #1 & Reply to Early Comments",
            description=(
                "Publish Reel #1 and spend 15 minutes responding to comments with follow-up "
                "context to encourage conversation."
            ),
            priority="critical",
            estimated_effort_minutes=30,
            expected_outcome="Reel live with pinned engagement prompt and initial comment thread.",
        ),
        ActionTaskDraft(
            day_number=4,
            week_number=1,
            title="Build Saveable Carousel Breakdown Draft",
            description=(
                f"Turn a repeatable '{top_cat}' workflow into a 5-7 slide Carousel with one "
                "clear actionable takeaway per slide."
            ),
            priority="medium",
            estimated_effort_minutes=45,
            expected_outcome="Carousel slides & save-focused caption completed.",
        ),
        ActionTaskDraft(
            day_number=5,
            week_number=1,
            title="Publish Carousel & Pin Audience Topic Poll",
            description=(
                "Publish the Carousel and pin a simple question comment asking followers what "
                "sub-topic to cover next week."
            ),
            priority="high",
            estimated_effort_minutes=25,
            expected_outcome=(
                "Save-focused Carousel published and qualitative audience input collected."
            ),
        ),
        ActionTaskDraft(
            day_number=6,
            week_number=1,
            title="Capture Metrics Snapshot & Update Import/Sync",
            description=(
                "Record views, reach (when available), likes, comments, and saves 48h after "
                "publishing."
            ),
            priority="medium",
            estimated_effort_minutes=20,
            expected_outcome="Clean non-fabricated baseline snapshot stored in CreatorMitra.",
        ),
        ActionTaskDraft(
            day_number=7,
            week_number=1,
            title="Weekly Review & Batch Outline Next 2 Posts",
            description=(
                "Review Week 1 metrics inside Creator Intelligence and outline next week's "
                "2 core posts."
            ),
            priority="medium",
            estimated_effort_minutes=30,
            expected_outcome="Repeatable weekly publishing rhythm locked in without burnout.",
        ),
    ]

    phases = [
        RoadmapPhaseItem(
            week_number=1,
            theme="Baseline Calibration & Hook Discipline",
            objectives=[
                "Audit strongest and weakest existing posts",
                "Establish realistic 2-post/week publishing cadence",
            ],
            deliverables=[
                "1 structured short-form Reel (25-40s)",
                "1 save-focused educational Carousel",
            ],
        ),
        RoadmapPhaseItem(
            week_number=2,
            theme="Format Refinement & Comment/Save CTAs",
            objectives=[
                "Test two distinct opening hook styles within primary niche",
                "Prompt qualitative audience feedback in comments",
            ],
            deliverables=[
                "2 niche-focused pieces with tracked CTA prompts",
                "Updated metrics snapshot in CreatorMitra",
            ],
        ),
        RoadmapPhaseItem(
            week_number=3,
            theme="Series Consistency & Repeatable Packaging",
            objectives=[
                f"Launch a recurring 2-part series inside '{top_cat}'",
                "Eliminate low-performing generic caption formats",
            ],
            deliverables=[
                "2-3 consistent posts aligned to recurring series",
                "Mid-month engagement trend comparison",
            ],
        ),
        RoadmapPhaseItem(
            week_number=4,
            theme="30-Day Evidence Review & Iteration",
            objectives=[
                "Compare Week 4 engagement & performance medians vs Week 1 baseline",
                "Double down on top format & retire weakest pillar",
            ],
            deliverables=[
                "Full 30-day Intelligence overview comparison",
                "Next-month refined content brief",
            ],
        ),
    ]

    thirty_day_tasks = [
        ActionTaskDraft(
            day_number=7,
            week_number=1,
            title="Week 1: Baseline Audit & First 2 Structured Pieces",
            description="Complete Week 1 hook test and verify metrics capture.",
            priority="high",
            estimated_effort_minutes=60,
            expected_outcome="2 benchmarked posts published on schedule.",
        ),
        ActionTaskDraft(
            day_number=14,
            week_number=2,
            title="Week 2: Hook A/B Iteration & Comment Engagement Loop",
            description="Publish 2-3 pieces testing explicit problem hooks and reply to comments.",
            priority="high",
            estimated_effort_minutes=60,
            expected_outcome="Clear comparison between hook styles.",
        ),
        ActionTaskDraft(
            day_number=21,
            week_number=3,
            title="Week 3: Recurring Niche Series Execution",
            description=f"Publish recurring '{top_cat}' series parts 1 & 2 on fixed weekly days.",
            priority="medium",
            estimated_effort_minutes=60,
            expected_outcome="Cadence consistency >= 0.70 across consecutive weeks.",
        ),
        ActionTaskDraft(
            day_number=30,
            week_number=4,
            title="Week 4: 30-Day Intelligence Review & Strategy Refresh",
            description=(
                "Re-run Creator Intelligence and regenerate Strategy v2 with updated metrics."
            ),
            priority="critical",
            estimated_effort_minutes=45,
            expected_outcome="Evidence-based month-over-month decision report.",
        ),
    ]

    plan_7 = ActionPlanDraft(
        plan_horizon="7_day",
        title="7-Day Realistic Execution Sprint",
        summary=(
            f"Balanced 2-3 post/week execution sprint for '{top_cat}' focused on hook quality, "
            "comment/save prompts, and clean metric tracking."
        ),
        target_kpis=kpis,
        roadmap_phases=[phases[0]],
        tasks=seven_day_tasks,
    )
    plan_30 = ActionPlanDraft(
        plan_horizon="30_day",
        title="30-Day Evidence-Led Growth Roadmap",
        summary=(
            "Four-week progressive plan aligning sustainable posting rhythm, niche clarity, "
            "and monthly metric re-evaluation."
        ),
        target_kpis=kpis,
        roadmap_phases=phases,
        tasks=thirty_day_tasks,
    )
    return plan_7, plan_30
