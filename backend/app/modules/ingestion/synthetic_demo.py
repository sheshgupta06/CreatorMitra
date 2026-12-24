"""Deterministic explicitly labeled synthetic demo dataset for unblocked development."""

from typing import Any

from app.modules.ingestion.schemas import SyntheticDemoDatasetResponse
from app.modules.ingestion.validation import normalize_and_validate_dataset

SYNTHETIC_DEMO_PROFILE: dict[str, Any] = {
    "username": "demo_creator_mitra",
    "display_name": "Demo Creator Studio (Synthetic Sample)",
    "bio": "Synthetic sample creator profile for CreatorMitra analytics preview (not real data).",
    "followers_count": 14800,
    "following_count": 410,
    "media_count": 64,
}

SYNTHETIC_DEMO_MEDIA: list[dict[str, Any]] = [
    {
        "external_media_id": "demo_reel_001",
        "shortcode": "CM_DEMO_001",
        "media_type": "VIDEO",
        "media_product_type": "REELS",
        "caption": "3 AI workflow habits that cut editing time in half #ai #creatortools #reels",
        "permalink": "https://example.invalid/demo/CM_DEMO_001",
        "video_duration_seconds": 38.0,
        "published_at": "2026-11-28T14:30:00Z",
        "views": 18420,
        "reach": 14200,
        "likes": 1120,
        "comments": 74,
        "shares": 165,
        "saves": 410,
    },
    {
        "external_media_id": "demo_reel_002",
        "shortcode": "CM_DEMO_002",
        "media_type": "VIDEO",
        "media_product_type": "REELS",
        "caption": "Watch this hook structure for technical explainers #storytelling #growth",
        "permalink": "https://example.invalid/demo/CM_DEMO_002",
        "video_duration_seconds": 29.5,
        "published_at": "2026-12-01T16:00:00Z",
        "views": 12650,
        "reach": 9800,
        "likes": 780,
        "comments": 49,
        "shares": 92,
        "saves": 295,
    },
    {
        "external_media_id": "demo_carousel_003",
        "shortcode": "CM_DEMO_003",
        "media_type": "CAROUSEL_ALBUM",
        "media_product_type": "FEED",
        "caption": "Weekly content audit checklist for creators #creatorstrategy #checklist",
        "permalink": "https://example.invalid/demo/CM_DEMO_003",
        "published_at": "2026-12-04T12:15:00Z",
        "views": 6400,
        "reach": 5120,
        "likes": 430,
        "comments": 31,
        "shares": 58,
        "saves": 340,
    },
    {
        "external_media_id": "demo_image_004",
        "shortcode": "CM_DEMO_004",
        "media_type": "IMAGE",
        "media_product_type": "FEED",
        "caption": "Minimal desk setup update #workspace #productivity",
        "permalink": "https://example.invalid/demo/CM_DEMO_004",
        "published_at": "2026-12-07T09:45:00Z",
        "views": 3210,
        "reach": 2890,
        "likes": 215,
        "comments": 18,
        "shares": 12,
        "saves": 44,
    },
    {
        "external_media_id": "demo_reel_005",
        "shortcode": "CM_DEMO_005",
        "media_type": "VIDEO",
        "media_product_type": "REELS",
        "caption": "How to review Reel retention metrics weekly #analytics #instagramgrowth",
        "permalink": "https://example.invalid/demo/CM_DEMO_005",
        "video_duration_seconds": 44.0,
        "published_at": "2026-12-10T17:20:00Z",
        "views": 21900,
        "reach": 16850,
        "likes": 1490,
        "comments": 103,
        "shares": 212,
        "saves": 580,
    },
]


def build_synthetic_demo_dataset() -> SyntheticDemoDatasetResponse:
    """Return normalized, strictly labeled synthetic demo records for onboarding/preview."""
    batch = normalize_and_validate_dataset(
        SYNTHETIC_DEMO_MEDIA,
        source_type="synthetic_demo",
        raw_profile=SYNTHETIC_DEMO_PROFILE,
    )
    assert batch.profile is not None
    return SyntheticDemoDatasetResponse(
        source_type="synthetic_demo",
        is_synthetic=True,
        license_reference="internal_synthetic_demo",
        notice=(
            "Synthetic demonstration dataset only. Never mix with connected Instagram API "
            "or user-uploaded creator analytics."
        ),
        profile=batch.profile,
        media=batch.records,
        quality=batch.quality,
    )
