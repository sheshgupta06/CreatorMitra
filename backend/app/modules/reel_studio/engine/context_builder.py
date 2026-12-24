"""Zero-PII, provenance-locked Creator Context builder for AI Reel Studio."""

import json
from dataclasses import dataclass
from typing import Any

from app.modules.audience.schemas import AudienceInsightItem
from app.modules.creators.schemas import CreatorProfileDetailResponse
from app.modules.growth_strategy.schemas import GrowthStrategyResponse
from app.modules.intelligence.schemas import IntelligenceOverviewResponse
from app.modules.reel_studio.engine.brand_voice import format_brand_voice_instructions
from app.modules.reel_studio.engine.validation import sanitize_untrusted_text
from app.modules.reel_studio.schemas import BrandVoiceResponse, ReelContentBrief


@dataclass(frozen=True)
class ReelStudioContext:
    """Assembled creator context combining intelligence, growth strategy, brand voice & brief."""

    profile: CreatorProfileDetailResponse
    brand_voice: BrandVoiceResponse
    overview: IntelligenceOverviewResponse | None
    strategy: GrowthStrategyResponse | None
    audience_insights: list[AudienceInsightItem]

    def top_category_label(self, fallback: str = "Creator Education") -> str:
        """Select highest-signal category from intelligence or profile metadata."""
        if (
            self.overview is not None
            and self.overview.categories.dominant_categories
        ):
            return self.overview.categories.dominant_categories[0].category_name
        if self.profile.categories:
            return self.profile.categories[0].name
        return self.profile.detected_niche or fallback

    def evidence_summary(self) -> str:
        """Return grounded non-fabricated metric evidence for idea & strategy framing."""
        if self.overview is None:
            return f"Aligned with @{self.profile.username}'s profile niche and brief."
        reels = self.overview.engagement.reels
        n_total = self.overview.explainability.sample_size_total
        if reels.avg_views is not None:
            return (
                f"Reels average {reels.avg_views:.0f} views across {reels.item_count} Reel(s) "
                f"(sample n={n_total})."
            )
        return f"Grounded in {n_total} analyzed item(s) inside '{self.top_category_label()}'."

    def build_prompt_payload(self, brief: ReelContentBrief) -> str:
        """Build JSON prompt context containing ONLY sanitized non-secret metadata."""
        voice_guide = format_brand_voice_instructions(
            self.brand_voice,
            requested_language=brief.language,
            requested_tone=brief.tone,
        )
        intel_summary: dict[str, Any] = {}
        if self.overview is not None:
            intel_summary = {
                "sample_size": self.overview.explainability.sample_size_total,
                "confidence": self.overview.explainability.confidence_level,
                "reels_avg_views": self.overview.engagement.reels.avg_views,
                "reels_avg_likes": self.overview.engagement.reels.avg_likes,
                "dominant_categories": [
                    c.category_name
                    for c in self.overview.categories.dominant_categories[:4]
                ],
                "top_reel_topics": [
                    sanitize_untrusted_text(r.caption_preview, max_len=80)
                    for r in self.overview.content_performance.best_reels[:3]
                ],
            }

        strategy_priorities: list[str] = []
        if self.strategy is not None:
            strategy_priorities = [r.title for r in self.strategy.recommendations[:4]]

        payload: dict[str, Any] = {
            "profile": {
                "handle_ref": sanitize_untrusted_text(self.profile.username, max_len=64),
                "niche": sanitize_untrusted_text(self.profile.detected_niche, max_len=100),
                "assigned_categories": [c.name for c in self.profile.categories],
                "source_type": self.profile.provenance.source_type,
            },
            "brand_voice_guide": voice_guide,
            "brief": {
                "topic": sanitize_untrusted_text(brief.topic, max_len=180),
                "category": sanitize_untrusted_text(brief.content_category, max_len=100),
                "target_audience": sanitize_untrusted_text(brief.target_audience, max_len=180),
                "content_objective": sanitize_untrusted_text(brief.content_objective, max_len=180),
                "duration_seconds": brief.duration_seconds,
                "language": brief.language,
                "tone": sanitize_untrusted_text(brief.tone, max_len=64),
                "content_format": sanitize_untrusted_text(brief.content_format, max_len=64),
                "cta_preference": sanitize_untrusted_text(brief.cta_preference, max_len=180),
            },
            "intelligence_signals": intel_summary,
            "strategy_priorities": strategy_priorities,
            "audience_availability": [
                {"breakdown_type": a.breakdown_type, "status": a.availability_status}
                for a in self.audience_insights[:3]
            ],
        }
        return json.dumps(payload, ensure_ascii=False)

