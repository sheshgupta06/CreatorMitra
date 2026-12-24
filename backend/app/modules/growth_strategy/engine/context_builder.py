"""Prompt-injection-safe context builder transforming creator intelligence into AI context."""

import json
import re
from dataclasses import dataclass
from typing import Any

from app.modules.audience.schemas import AudienceInsightItem
from app.modules.creators.schemas import CreatorProfileDetailResponse
from app.modules.intelligence.schemas import IntelligenceOverviewResponse

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")


def sanitize_untrusted_text(raw: str | None, *, max_len: int = 200) -> str | None:
    """Strip control characters and bound length of untrusted captions/bios before AI prompts."""
    if raw is None:
        return None
    cleaned = _CONTROL_CHARS_RE.sub(" ", raw).strip()
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


@dataclass(frozen=True)
class StrategyAnalysisContext:
    """Sanitized, zero-PII, provenance-locked analytical context for strategy generation."""

    profile: CreatorProfileDetailResponse
    overview: IntelligenceOverviewResponse
    audience_insights: list[AudienceInsightItem]
    focus_goal: str | None

    @property
    def has_insufficient_data(self) -> bool:
        """Return True when sample size or metric coverage cannot support strong claims."""
        return (
            self.overview.explainability.sample_size_total < 3
            or self.overview.creator_score.insufficient_data
        )

    def to_prompt_payload(self) -> str:
        """Serialize strictly authorized, non-secret numeric evidence for external AI prompts."""
        ov = self.overview
        eng = ov.engagement
        perf = ov.content_performance
        growth = ov.growth
        cats = ov.categories
        pat = ov.posting_patterns
        score = ov.creator_score

        safe_top_posts = [
            {
                "format": p.media_product_type or p.media_type,
                "category": p.matched_category,
                "performance_index": p.performance_index,
                "likes": p.likes,
                "comments": p.comments,
                "views": p.views,
                "caption_excerpt": sanitize_untrusted_text(p.caption_preview, max_len=90),
            }
            for p in (perf.best_reels[:2] + perf.best_posts[:2])
        ]
        safe_categories = [
            {
                "slug": c.category_slug,
                "name": c.category_name,
                "item_count": c.item_count,
                "share_ratio": c.share_ratio,
                "avg_likes": c.avg_likes,
                "avg_views": c.avg_views,
            }
            for c in cats.dominant_categories[:5]
        ]
        safe_audience = [
            {
                "breakdown_type": a.breakdown_type,
                "availability_status": a.availability_status,
                "period": a.period,
            }
            for a in self.audience_insights[:4]
        ]

        payload: dict[str, Any] = {
            "provenance": {
                "source_type": ov.provenance.source_type,
                "is_synthetic": ov.provenance.is_synthetic,
                "is_public_research": ov.provenance.is_public_research,
            },
            "profile": {
                "handle_ref": sanitize_untrusted_text(self.profile.username, max_len=64),
                "account_type": self.profile.account_type,
                "followers_count": self.profile.followers_count,
                "detected_niche": sanitize_untrusted_text(self.profile.detected_niche, max_len=100),
                "assigned_categories": [c.name for c in self.profile.categories],
            },
            "focus_goal": sanitize_untrusted_text(self.focus_goal, max_len=180),
            "sample_size": ov.explainability.sample_size_total,
            "confidence_level": ov.explainability.confidence_level,
            "coverage_ratio": ov.explainability.coverage_ratio,
            "engagement": {
                "overall_avg_likes": eng.overall.avg_likes,
                "overall_avg_comments": eng.overall.avg_comments,
                "overall_avg_views": eng.overall.avg_views,
                "avg_er_followers": eng.overall.avg_engagement_rate_by_followers,
                "avg_er_reach": eng.overall.avg_engagement_rate_by_reach,
                "reels_avg_views": eng.reels.avg_views,
                "posts_avg_views": eng.posts.avg_views,
                "consistency_score": eng.engagement_consistency_score,
            },
            "growth": {
                "follower_history_available": growth.follower_history_available,
                "follower_growth_rate_pct": growth.follower_growth_rate_pct,
                "posting_frequency_trend": growth.posting_frequency_trend,
                "engagement_trend": growth.engagement_trend,
                "posts_per_week": growth.posts_per_week_overall,
            },
            "categories": safe_categories,
            "niche_consistency_score": cats.niche_consistency_score,
            "posting_patterns": {
                "posts_per_week": pat.posts_per_week,
                "cadence_consistency_score": pat.cadence_consistency_score,
                "recommendation_eligible": pat.recommendation_eligible,
                "recommended_window": (
                    {
                        "day": pat.recommended_posting_window.day_name,
                        "utc_bucket": pat.recommended_posting_window.utc_hour_bucket,
                    }
                    if pat.recommended_posting_window
                    else None
                ),
            },
            "creator_score": {
                "overall_score": score.overall_score,
                "score_band": score.score_band,
                "insufficient_data": score.insufficient_data,
            },
            "top_content_examples": safe_top_posts,
            "audience_availability": safe_audience,
            "limitations": ov.explainability.limitations[:6],
        }
        return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
