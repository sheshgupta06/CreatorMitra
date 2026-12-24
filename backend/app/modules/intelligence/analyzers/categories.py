"""Component D: Deterministic Content Category & Niche Consistency Analyzer."""

import re
from collections import defaultdict

from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    ProfileAnalysisInput,
    build_explainability,
    compute_item_follower_engagement,
    paginate_list,
    safe_mean,
)
from app.modules.intelligence.schemas import CategoryPerformanceBucket, ContentCategoriesResponse
from app.schemas.common import ProvenanceMetadata, build_pagination_meta

CATEGORY_RULES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "tech",
        "Tech & AI",
        (
            "ai",
            "artificialintelligence",
            "tech",
            "software",
            "coding",
            "python",
            "developer",
            "creatortools",
            "workflow",
            "automation",
            "app",
        ),
    ),
    (
        "education",
        "Education & Tutorials",
        (
            "tutorial",
            "howto",
            "learn",
            "education",
            "explainer",
            "guide",
            "tips",
            "checklist",
            "creatorstrategy",
            "instagramgrowth",
            "analytics",
            "growth",
            "storytelling",
            "study",
        ),
    ),
    (
        "fitness",
        "Fitness & Wellness",
        ("fitness", "workout", "gym", "nutrition", "health", "wellness", "yoga", "running"),
    ),
    (
        "fashion",
        "Fashion & Style",
        ("fashion", "style", "outfit", "ootd", "wardrobe", "apparel", "lookbook"),
    ),
    (
        "beauty",
        "Beauty & Skincare",
        ("beauty", "skincare", "makeup", "cosmetics", "serum", "routine"),
    ),
    (
        "food",
        "Food & Cooking",
        ("food", "recipe", "cooking", "chef", "baking", "kitchen", "meal"),
    ),
    (
        "travel",
        "Travel & Outdoors",
        ("travel", "trip", "vacation", "explore", "outdoors", "destination", "hotel"),
    ),
    (
        "finance",
        "Personal Finance",
        ("finance", "investing", "money", "budget", "tax", "wealth", "stocks"),
    ),
    (
        "entertainment",
        "Comedy & Entertainment",
        ("comedy", "funny", "meme", "skit", "music", "entertainment", "popculture"),
    ),
    (
        "lifestyle",
        "Lifestyle & Productivity",
        ("lifestyle", "workspace", "productivity", "minimal", "vlog", "habits", "morning"),
    ),
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _extract_tokens(item: MediaAnalysisInput) -> set[str]:
    tokens: set[str] = set()
    for tag in item.hashtags:
        cleaned = tag.lstrip("#").lower().strip()
        if cleaned:
            tokens.add(cleaned)
            tokens.update(_TOKEN_RE.findall(cleaned))
    if item.caption:
        tokens.update(_TOKEN_RE.findall(item.caption.lower()))
    return tokens


def classify_media_category(
    item: MediaAnalysisInput,
    profile: ProfileAnalysisInput,
) -> tuple[str, str]:
    """Deterministically assign category slug/name using keyword/hashtag rules then profile hint."""
    tokens = _extract_tokens(item)
    best_slug: str | None = None
    best_name: str | None = None
    best_hits = 0

    for slug, name, keywords in CATEGORY_RULES:
        hits = sum(1 for kw in keywords if kw in tokens)
        if hits > best_hits:
            best_hits = hits
            best_slug = slug
            best_name = name

    if best_slug is not None and best_name is not None:
        return best_slug, best_name

    # Fallback cleanly to primary CreatorCategory or profile detected_category if declared.
    primary_assigned = next((c for c in profile.assigned_categories if c[2]), None)
    if primary_assigned is not None:
        return primary_assigned[0], primary_assigned[1]
    if profile.detected_category:
        slug = re.sub(r"[^a-z0-9]+", "-", profile.detected_category.lower()).strip("-") or "niche"
        return slug, profile.detected_category

    return "uncategorized", "Uncategorized"


def build_category_buckets(
    profile: ProfileAnalysisInput,
    media: list[MediaAnalysisInput],
    performance_scores: dict[object, float | None] | None = None,
) -> list[CategoryPerformanceBucket]:
    """Group media by deterministic category and aggregate strictly non-null metrics."""
    if not media:
        return []

    grouped: dict[tuple[str, str], list[MediaAnalysisInput]] = defaultdict(list)
    for item in media:
        slug, name = classify_media_category(item, profile)
        grouped[(slug, name)].append(item)

    total_items = len(media)
    buckets: list[CategoryPerformanceBucket] = []
    for (slug, name), items in grouped.items():
        er_vals = [compute_item_follower_engagement(m, profile.followers_count) for m in items]
        perf_vals = (
            [performance_scores.get(m.id) for m in items] if performance_scores is not None else []
        )
        buckets.append(
            CategoryPerformanceBucket(
                category_slug=slug,
                category_name=name,
                item_count=len(items),
                share_ratio=round(len(items) / total_items, 4),
                avg_likes=safe_mean([m.likes for m in items]),
                avg_comments=safe_mean([m.comments for m in items]),
                avg_views=safe_mean([m.views for m in items]),
                avg_performance_index=safe_mean(perf_vals) if perf_vals else None,
                avg_engagement_rate_by_followers=safe_mean(er_vals),
            )
        )

    buckets.sort(
        key=lambda b: (
            b.category_slug == "uncategorized",
            -b.item_count,
            -(b.avg_engagement_rate_by_followers or -1.0),
            b.category_slug,
        )
    )
    return buckets


def analyze_content_categories(
    profile: ProfileAnalysisInput,
    media: list[MediaAnalysisInput],
    *,
    provenance: ProvenanceMetadata,
    page: int = 1,
    page_size: int = 20,
) -> ContentCategoriesResponse:
    """Analyze dominant niches, category-wise engagement, and concentration."""
    is_public = profile.source_type == "public_research"
    buckets = build_category_buckets(profile, media)
    categorized_buckets = [b for b in buckets if b.category_slug != "uncategorized"]
    categorized_count = sum(b.item_count for b in categorized_buckets)
    uncategorized_count = sum(
        b.item_count for b in buckets if b.category_slug == "uncategorized"
    )

    niche_consistency: float | None = None
    herfindahl: float | None = None
    if categorized_count > 0:
        cat_shares = [b.item_count / categorized_count for b in categorized_buckets]
        niche_consistency = round(max(cat_shares), 4)
        herfindahl = round(sum(s * s for s in cat_shares), 4)

    paged_buckets, total_buckets = paginate_list(buckets, page=page, page_size=page_size)
    extra_limitations: list[str] = [
        "Deterministic keyword, hashtag, and CreatorCategory rules used (no LLM classification)."
    ]
    if categorized_count == 0:
        extra_limitations.append(
            "No captions or hashtags matched canonical category rules; niche consistency omitted."
        )

    explainability = build_explainability(
        media=media,
        sample_size_evaluated=categorized_count,
        include_private_insights=not is_public,
        followers_count=profile.followers_count,
        calculation_methods={
            "category_classification": (
                "Deterministic hashtag/caption keyword rules + profile taxonomy fallback"
            ),
            "niche_consistency_score": "max(category_count) / total_categorized_items",
            "herfindahl_concentration": "sum((category_share)^2) across categorized content",
        },
        extra_limitations=extra_limitations,
    )

    return ContentCategoriesResponse(
        creator_profile_id=profile.id,
        declared_niche=profile.detected_niche,
        declared_category=profile.detected_category,
        dominant_categories=paged_buckets,
        category_engagement=buckets,
        niche_consistency_score=niche_consistency,
        herfindahl_concentration=herfindahl,
        categorized_media_count=categorized_count,
        uncategorized_media_count=uncategorized_count,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_buckets),
        provenance=provenance,
        explainability=explainability,
    )
