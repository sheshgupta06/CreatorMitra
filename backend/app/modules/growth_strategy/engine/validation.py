"""Output safety & anti-fabrication validation for AI Growth Strategy text."""

import re

from app.modules.growth_strategy.schemas import (
    AIContentIdeaDraft,
    AIStrategyRefinementSchema,
)

_UNSUPPORTED_GUARANTEE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\b(?:is\s+|are\s+)?guarantee[sd]?(?:\s+to)?\b", re.IGNORECASE),
        "is designed to help",
    ),
    (
        re.compile(r"\b\d+\s*[kKmM]\+?\s+followers?\b", re.IGNORECASE),
        "sustainable follower retention",
    ),
    (
        re.compile(r"\b(?:will\s+go\s+|100%\s+)?viral(?:ity)?\b", re.IGNORECASE),
        "higher organic resonance",
    ),
)


def sanitize_no_guarantees(text: str) -> str:
    """Replace unsupported virality or follower-growth guarantee phrasing cleanly."""
    cleaned = text.strip()
    for pat, replacement in _UNSUPPORTED_GUARANTEE_PATTERNS:
        cleaned = pat.sub(replacement, cleaned)
    return " ".join(cleaned.split())


def validate_and_sanitize_strategy_refinement(
    draft: AIStrategyRefinementSchema,
) -> AIStrategyRefinementSchema:
    """Sanitize AI-refined narrative strings against unsupported promises."""
    return AIStrategyRefinementSchema(
        creator_profile_summary=sanitize_no_guarantees(draft.creator_profile_summary),
        current_performance_assessment=sanitize_no_guarantees(
            draft.current_performance_assessment
        ),
        strengths=[sanitize_no_guarantees(s) for s in draft.strengths],
        weaknesses=[sanitize_no_guarantees(s) for s in draft.weaknesses],
        growth_opportunities=[sanitize_no_guarantees(s) for s in draft.growth_opportunities],
        content_strategy=[sanitize_no_guarantees(s) for s in draft.content_strategy],
        engagement_improvement_strategy=[
            sanitize_no_guarantees(s) for s in draft.engagement_improvement_strategy
        ],
        posting_consistency_recommendations=[
            sanitize_no_guarantees(s) for s in draft.posting_consistency_recommendations
        ],
        personalized_rationale_by_category={
            k: sanitize_no_guarantees(v)
            for k, v in draft.personalized_rationale_by_category.items()
        },
    )


def validate_and_sanitize_idea_draft(draft: AIContentIdeaDraft) -> AIContentIdeaDraft:
    """Sanitize AI-generated content idea draft text fields."""
    return AIContentIdeaDraft(
        title=sanitize_no_guarantees(draft.title),
        format_type=draft.format_type,
        opening_hook=sanitize_no_guarantees(draft.opening_hook),
        video_outline=[sanitize_no_guarantees(step) for step in draft.video_outline],
        caption_draft=sanitize_no_guarantees(draft.caption_draft),
        cta_suggestion=sanitize_no_guarantees(draft.cta_suggestion),
        content_category=sanitize_no_guarantees(draft.content_category),
        intended_audience=sanitize_no_guarantees(draft.intended_audience),
        content_objective=sanitize_no_guarantees(draft.content_objective),
        supporting_evidence=sanitize_no_guarantees(draft.supporting_evidence),
    )
