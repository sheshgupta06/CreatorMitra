"""Real-signal content analyzer for synced media or user-submitted captions/URLs."""

from __future__ import annotations

import re
import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppException
from app.modules.creators.models import CreatorProfile
from app.modules.intelligence.schemas import (
    ContentAnalyzeRequest,
    ContentAnalyzeResponse,
    ContentOptimizationItem,
)
from app.modules.media.models import CreatorMedia

_HASHTAG_RE = re.compile(r"#([A-Za-z0-9_]+)")
_CTA_PATTERNS = (
    "save this",
    "share this",
    "comment",
    "follow",
    "link in bio",
    "dm me",
    "check out",
    "bookmark",
    "let me know",
    "what do you think",
)


async def analyze_content_item(
    db: AsyncSession,
    *,
    owner_user_id: uuid.UUID,
    payload: ContentAnalyzeRequest,
) -> ContentAnalyzeResponse:
    """Analyze a synced CreatorMedia record or submitted caption/URL without fabricating metrics."""
    media_row: CreatorMedia | None = None
    if payload.media_id is not None:
        stmt = (
            select(CreatorMedia)
            .join(CreatorProfile, CreatorMedia.creator_profile_id == CreatorProfile.id)
            .options(selectinload(CreatorMedia.metrics))
            .where(
                CreatorMedia.id == payload.media_id,
                CreatorProfile.owner_user_id == owner_user_id,
            )
        )
        media_row = (await db.execute(stmt)).scalar_one_or_none()
        if media_row is None:
            raise AppException(
                code="MEDIA_NOT_FOUND",
                message="Synced media item not found for this account.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    caption = (
        (payload.caption if payload.caption is not None else None)
        or (media_row.caption if media_row is not None else None)
        or ""
    ).strip()

    content_url = (
        payload.content_url
        or (media_row.permalink if media_row is not None else None)
    )

    if not caption and not content_url:
        raise AppException(
            code="CONTENT_INPUT_REQUIRED",
            message=(
                "Select a synced post/Reel or provide a caption or Instagram URL "
                "to analyze."
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    extracted_tags = [f"#{tag}" for tag in _HASHTAG_RE.findall(caption)]
    stored_tags = (
        [t if t.startswith("#") else f"#{t}" for t in (media_row.hashtags or [])]
        if media_row is not None
        else []
    )
    hashtags = list(dict.fromkeys([*stored_tags, *extracted_tags]))

    lines = [line.strip() for line in caption.splitlines() if line.strip()]
    first_line = lines[0] if lines else ""
    words = [w for w in re.split(r"\s+", caption) if w]
    word_count = len(words)
    lower_caption = caption.lower()
    has_cta = any(pattern in lower_caption for pattern in _CTA_PATTERNS)
    has_question = "?" in caption
    has_hook_line = len(first_line) >= 12 and len(first_line) <= 110

    metrics_obj = media_row.metrics if media_row is not None else None
    metrics: dict[str, int | float | None] = {
        "views": metrics_obj.views if metrics_obj else None,
        "reach": metrics_obj.reach if metrics_obj else None,
        "likes": metrics_obj.likes if metrics_obj else None,
        "comments": metrics_obj.comments if metrics_obj else None,
        "shares": metrics_obj.shares if metrics_obj else None,
        "saves": metrics_obj.saves if metrics_obj else None,
        "engagement_rate_by_reach": (
            float(metrics_obj.engagement_rate_by_reach)
            if metrics_obj and metrics_obj.engagement_rate_by_reach is not None
            else None
        ),
    }

    strengths: list[str] = []
    weaknesses: list[str] = []

    if has_hook_line:
        strengths.append(
            f"Clear opening line ({len(first_line)} chars) suitable for fast feed scanning."
        )
    elif caption:
        weaknesses.append(
            "Opening line is either too short or too long; tighten the first 10 words "
            "into a stronger hook."
        )
    else:
        weaknesses.append("No caption text was available to evaluate hook structure.")

    if has_cta:
        strengths.append(
            "Includes an explicit call-to-action encouraging audience interaction."
        )
    else:
        weaknesses.append(
            "No clear call-to-action (save, comment, or share prompt) detected in caption."
        )

    if 3 <= len(hashtags) <= 12:
        strengths.append(
            f"Balanced hashtag count ({len(hashtags)} tags) without keyword stuffing."
        )
    elif len(hashtags) == 0:
        weaknesses.append(
            "No hashtags detected; adding 4-8 niche tags can improve topic categorization."
        )
    elif len(hashtags) > 15:
        weaknesses.append(
            f"High hashtag density ({len(hashtags)} tags); consider trimming to "
            "the most relevant 5-10 tags."
        )

    if word_count >= 25:
        strengths.append(
            f"Substantial caption context ({word_count} words) supports retention and saves."
        )
    elif word_count > 0:
        weaknesses.append(
            f"Brief caption ({word_count} words); adding 2-3 takeaway bullets can boost "
            "save intent."
        )

    if has_question:
        strengths.append("Uses a question prompt to invite comments.")

    ai_optimizations = [
        ContentOptimizationItem(
            category="hook",
            title="Improve the Hook",
            suggestion=(
                f'Test a curiosity-led opener: "Most creators miss this about {first_line[:45]}..."'
                if first_line
                else "Lead with a concrete outcome or number in the first 3 seconds / first line."
            ),
        ),
        ContentOptimizationItem(
            category="hashtags",
            title="Refine Hashtags",
            suggestion=(
                f"Keep your strongest observed tags ({', '.join(hashtags[:4])}) "
                "and pair them with 2 specific niche tags."
                if hashtags
                else "Add 5-8 topic-specific hashtags matching your core niche and audience."
            ),
        ),
        ContentOptimizationItem(
            category="cta",
            title="Add a Clear CTA",
            suggestion=(
                "Your caption already includes a CTA — test placing it right above "
                "the hashtags for higher visibility."
                if has_cta
                else 'End with a focused CTA like "Save this checklist for your next post."'
            ),
        ),
        ContentOptimizationItem(
            category="follow_up",
            title="Follow-up Content Idea",
            suggestion=(
                f"Create a Part 2 breakdown or carousel expanding on: {first_line[:60]}"
                if first_line
                else "Turn this topic into a step-by-step carousel or 30-second Reel tutorial."
            ),
        ),
    ]

    resolved_type = (
        media_row.media_product_type or media_row.media_type
        if media_row is not None
        else payload.content_type
    )

    return ContentAnalyzeResponse(
        media_id=media_row.id if media_row is not None else None,
        content_type=resolved_type,
        content_url=content_url,
        caption=caption,
        published_at=media_row.published_at.isoformat() if media_row is not None else None,
        metrics=metrics,
        caption_analysis={
            "word_count": word_count,
            "line_count": len(lines),
            "opening_line": first_line,
            "has_cta": has_cta,
            "has_question": has_question,
            "readability_note": (
                "Multi-line scannable structure"
                if len(lines) >= 2
                else "Single-block caption; line breaks can improve readability"
            ),
        },
        hashtag_analysis={
            "count": len(hashtags),
            "hashtags": hashtags,
            "assessment": (
                "Balanced range (3–12 tags)"
                if 3 <= len(hashtags) <= 12
                else "Needs optimization"
            ),
        },
        strengths=strengths,
        weaknesses=weaknesses,
        ai_optimizations=ai_optimizations,
    )
