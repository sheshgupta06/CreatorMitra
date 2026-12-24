"""Unit & PostgreSQL RLS integration tests for Milestone 4 Creator Intelligence Engine."""

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.database.session import get_db
from app.main import create_app
from app.models.core import DataSource, User, UserRole
from app.modules.analytics.repository import AnalyticsRepository
from app.modules.creators.repository import CreatorRepository
from app.modules.ingestion.synthetic_demo import build_synthetic_demo_dataset
from app.modules.intelligence.analyzers.categories import analyze_content_categories
from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    PerformancePointInput,
    ProfileAnalysisInput,
)
from app.modules.intelligence.analyzers.content_performance import analyze_content_performance
from app.modules.intelligence.analyzers.creator_score import (
    OFFICIAL_DISCLAIMER,
    analyze_creator_score,
)
from app.modules.intelligence.analyzers.engagement import analyze_engagement
from app.modules.intelligence.analyzers.growth import analyze_creator_growth
from app.modules.intelligence.analyzers.posting_patterns import analyze_posting_patterns
from app.modules.media.repository import MediaRepository
from app.schemas.common import ProvenanceMetadata, build_provenance_metadata
from tests.conftest import build_isolated_settings
from tests.test_rls_and_runtime_role import (
    build_local_runtime_url,
    rls_engines,  # noqa: F401
)


def _demo_provenance(source_id: uuid.UUID | None = None) -> ProvenanceMetadata:
    return build_provenance_metadata(
        source_type="synthetic_demo",
        source_id=source_id or uuid.uuid4(),
        external_source_ref="demo_batch_1",
        collected_at=datetime(2026, 12, 11, 10, 0, tzinfo=UTC),
        license_reference="internal_synthetic_demo",
        data_freshness="synthetic_fixture",
    )


def _build_synthetic_inputs() -> tuple[
    ProfileAnalysisInput,
    list[MediaAnalysisInput],
    ProvenanceMetadata,
]:
    demo = build_synthetic_demo_dataset()
    profile = ProfileAnalysisInput(
        id=uuid.uuid4(),
        username=demo.profile.username,
        display_name=demo.profile.display_name,
        followers_count=demo.profile.followers_count,
        detected_niche="AI & Creator Tools",
        detected_category="Tech & AI",
        assigned_categories=(("tech", "Tech & AI", True),),
        source_type="synthetic_demo",
    )
    media = [
        MediaAnalysisInput(
            id=uuid.uuid4(),
            external_media_id=rec.external_media_id,
            media_type=rec.media_type,
            media_product_type=rec.media_product_type,
            caption=rec.caption,
            hashtags=tuple(rec.hashtags),
            published_at=rec.published_at,
            views=rec.metrics.views,
            reach=rec.metrics.reach,
            likes=rec.metrics.likes,
            comments=rec.metrics.comments,
            shares=rec.metrics.shares,
            saves=rec.metrics.saves,
            total_interactions=rec.metrics.total_interactions,
            engagement_rate_by_reach=rec.metrics.engagement_rate_by_reach,
        )
        for rec in demo.media
    ]
    return profile, media, _demo_provenance()


def test_engagement_and_zero_denominator_and_null_handling() -> None:
    """Verify exact engagement formulas, post/Reel splits, zero-denominator & NULL guards."""
    profile, media, prov = _build_synthetic_inputs()
    res = analyze_engagement(profile, media, provenance=prov)

    assert res.overall.item_count == 5
    assert res.reels.item_count == 3
    assert res.posts.item_count == 2
    assert res.overall.avg_likes == round((1120 + 780 + 430 + 215 + 1490) / 5, 4)
    assert res.reels.avg_likes == round((1120 + 780 + 1490) / 3, 4)
    assert res.posts.avg_likes == round((430 + 215) / 2, 4)
    assert res.engagement_consistency_score is not None
    assert 0.0 < res.engagement_consistency_score <= 1.0
    assert res.consistency_basis == "engagement_rate_by_followers"

    # Zero-denominator guard (followers_count == 0) + NULL metrics never turned into 0
    zero_profile = ProfileAnalysisInput(
        id=profile.id,
        username="zero_followers",
        display_name=None,
        followers_count=0,
        detected_niche=None,
        detected_category=None,
        assigned_categories=(),
        source_type="user_upload",
    )
    partial_media = [
        MediaAnalysisInput(
            id=uuid.uuid4(),
            external_media_id="p1",
            media_type="IMAGE",
            media_product_type="FEED",
            caption="Photo",
            hashtags=(),
            published_at=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
            views=None,
            reach=0,
            likes=50,
            comments=None,
            shares=None,
            saves=None,
            total_interactions=None,
            engagement_rate_by_reach=None,
        ),
        MediaAnalysisInput(
            id=uuid.uuid4(),
            external_media_id="p2",
            media_type="VIDEO",
            media_product_type="REELS",
            caption=None,
            hashtags=(),
            published_at=datetime(2026, 12, 2, 12, 0, tzinfo=UTC),
            views=None,
            reach=None,
            likes=None,
            comments=None,
            shares=None,
            saves=None,
            total_interactions=None,
            engagement_rate_by_reach=None,
        ),
    ]
    zero_res = analyze_engagement(zero_profile, partial_media, provenance=prov)
    assert zero_res.overall.avg_likes == 50.0
    assert zero_res.overall.avg_comments is None
    assert zero_res.overall.avg_views is None
    assert zero_res.overall.avg_reach == 0.0
    assert zero_res.overall.avg_engagement_rate_by_followers is None
    assert zero_res.overall.avg_engagement_rate_by_reach is None
    assert any("division-by-zero" in lim for lim in zero_res.explainability.limitations)


def test_content_performance_categories_growth_patterns_and_score_rules() -> None:
    """Verify deterministic ranking, growth without invention, pattern guards & score math."""
    profile, media, prov = _build_synthetic_inputs()

    perf = analyze_content_performance(profile, media, provenance=prov)
    assert perf.distribution.measurable_count == 5
    assert perf.distribution.unmeasurable_count == 0
    assert perf.best_reels[0].external_media_id == "demo_reel_005"
    assert perf.best_posts[0].external_media_id == "demo_carousel_003"
    assert len(perf.format_performance) == 3

    cats = analyze_content_categories(profile, media, provenance=prov)
    assert cats.categorized_media_count == 5
    assert cats.niche_consistency_score is not None
    assert cats.herfindahl_concentration is not None
    slugs = {b.category_slug for b in cats.dominant_categories}
    assert {"tech", "education", "lifestyle"}.issubset(slugs)

    # Small n=5 posting patterns must suppress best posting time recommendation (needs n >= 10)
    patterns_small = analyze_posting_patterns(profile, media, provenance=prov)
    assert patterns_small.recommendation_eligible is False
    assert patterns_small.recommended_posting_window is None
    assert patterns_small.timestamp_granularity == "timestamp"

    # Rich n=12 intra-day dataset unlocks recommended posting window; date-only suppresses it
    base_dt = datetime(2026, 11, 1, 14, 0, tzinfo=UTC)
    rich_media = [
        MediaAnalysisInput(
            id=uuid.uuid4(),
            external_media_id=f"r_{i}",
            media_type="VIDEO",
            media_product_type="REELS",
            caption="AI workflow #ai",
            hashtags=("#ai",),
            published_at=base_dt
            + timedelta(
                days=7 * (i // 2) + (0 if i % 2 == 0 else 2),
                hours=(i % 2) * 3,
            ),
            views=5000 + i * 200,
            reach=4000,
            likes=400 if i % 2 == 0 else 150,
            comments=20,
            shares=10,
            saves=30,
            total_interactions=None,
            engagement_rate_by_reach=None,
        )
        for i in range(12)
    ]
    rich_patterns = analyze_posting_patterns(profile, rich_media, provenance=prov)
    assert rich_patterns.recommendation_eligible is True
    assert rich_patterns.recommended_posting_window is not None
    assert rich_patterns.recommended_posting_window.day_name == "Sunday"

    date_only_media = [
        MediaAnalysisInput(
            id=m.id,
            external_media_id=m.external_media_id,
            media_type=m.media_type,
            media_product_type=m.media_product_type,
            caption=m.caption,
            hashtags=m.hashtags,
            published_at=datetime(
                m.published_at.year,
                m.published_at.month,
                m.published_at.day,
                0,
                0,
                tzinfo=UTC,
            ),
            views=m.views,
            reach=m.reach,
            likes=m.likes,
            comments=m.comments,
            shares=m.shares,
            saves=m.saves,
            total_interactions=m.total_interactions,
            engagement_rate_by_reach=m.engagement_rate_by_reach,
        )
        for m in rich_media
    ]
    date_only_patterns = analyze_posting_patterns(profile, date_only_media, provenance=prov)
    assert date_only_patterns.timestamp_granularity == "date_only"
    assert date_only_patterns.recommendation_eligible is False
    assert date_only_patterns.recommended_posting_window is None

    # Growth without follower snapshots MUST NOT invent followers
    growth_no_followers = analyze_creator_growth(profile, media, [], provenance=prov)
    assert growth_no_followers.follower_history_available is False
    assert growth_no_followers.net_follower_change is None
    assert growth_no_followers.follower_growth_rate_pct is None

    # Growth WITH real follower snapshots calculates exact deltas
    snaps = [
        PerformancePointInput(date(2026, 11, 28), 14000, 18420, 14200, 1120, 74, 165, 410, 0.1246),
        PerformancePointInput(date(2026, 12, 4), 14400, 6400, 5120, 430, 31, 58, 340, 0.1678),
        PerformancePointInput(date(2026, 12, 10), 14800, 21900, 16850, 1490, 103, 212, 580, 0.1415),
    ]
    growth_full = analyze_creator_growth(profile, media, snaps, provenance=prov)
    assert growth_full.follower_history_available is True
    assert growth_full.net_follower_change == 800
    assert growth_full.follower_growth_rate_pct == round((800 / 14000) * 100.0, 2)
    assert growth_full.growth_consistency_score == 1.0

    # Creator score on small sample (n=2) withholds score cleanly
    tiny_media = media[:2]
    tiny_eng = analyze_engagement(profile, tiny_media, provenance=prov)
    tiny_perf = analyze_content_performance(profile, tiny_media, provenance=prov)
    tiny_growth = analyze_creator_growth(profile, tiny_media, [], provenance=prov)
    tiny_cats = analyze_content_categories(profile, tiny_media, provenance=prov)
    tiny_pat = analyze_posting_patterns(profile, tiny_media, provenance=prov)
    tiny_score = analyze_creator_score(
        profile,
        tiny_media,
        engagement=tiny_eng,
        performance=tiny_perf,
        growth=tiny_growth,
        categories=tiny_cats,
        posting_patterns=tiny_pat,
        provenance=prov,
    )
    assert tiny_score.insufficient_data is True
    assert tiny_score.overall_score is None
    assert tiny_score.score_band == "insufficient_data"

    # Full synthetic_demo score produces explainable heuristic output
    full_eng = analyze_engagement(profile, media, provenance=prov)
    full_score = analyze_creator_score(
        profile,
        media,
        engagement=full_eng,
        performance=perf,
        growth=growth_full,
        categories=cats,
        posting_patterns=patterns_small,
        provenance=prov,
    )
    assert full_score.insufficient_data is False
    assert full_score.overall_score is not None
    assert 0.0 <= full_score.overall_score <= 100.0
    assert full_score.official_metric_disclaimer == OFFICIAL_DISCLAIMER
    assert round(sum(d.effective_weight for d in full_score.dimensions if d.available), 2) == 1.0


@pytest.fixture
async def intelligence_http_env(
    rls_engines: tuple[AsyncEngine, AsyncEngine],  # noqa: F811
) -> AsyncGenerator[dict[str, object], None]:
    """Mount FastAPI under creatormitra_app RLS with persisted synthetic_demo & public_research."""
    admin_eng, runtime_eng = rls_engines
    admin_maker = async_sessionmaker(bind=admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_maker = async_sessionmaker(
        bind=runtime_eng, class_=AsyncSession, expire_on_commit=False
    )

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    demo_src_id = uuid.uuid4()
    pub_src_id = uuid.uuid4()

    demo = build_synthetic_demo_dataset()
    now = datetime.now(UTC)

    async with admin_maker() as db:
        async with db.begin():
            await db.execute(
                text(
                    "TRUNCATE TABLE public.audience_insights, public.performance_history, "
                    "public.media_metrics, public.creator_media, public.creator_categories, "
                    "public.creator_profiles, public.oauth_tokens, public.social_accounts, "
                    "public.data_import_jobs, public.data_sources, public.user_sessions, "
                    "public.user_roles, public.users RESTART IDENTITY CASCADE"
                )
            )
            db.add_all(
                [
                    User(
                        id=user_a_id,
                        email="intel_a@example.com",
                        auth_provider="email",
                        password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        is_email_verified=True,
                    ),
                    User(
                        id=user_b_id,
                        email="intel_b@example.com",
                        auth_provider="email",
                        password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        is_email_verified=True,
                    ),
                    UserRole(user_id=user_a_id, role="creator"),
                    UserRole(user_id=user_b_id, role="creator"),
                    DataSource(
                        id=demo_src_id,
                        name="Synthetic Demo Intelligence",
                        source_type="synthetic_demo",
                        license_reference="internal_synthetic_demo",
                        audit_status="verified",
                    ),
                    DataSource(
                        id=pub_src_id,
                        name="Public Benchmark Research",
                        source_type="public_dataset",
                        license_reference="cc_by_research",
                        audit_status="verified",
                    ),
                ]
            )
            await db.flush()

            creator_repo = CreatorRepository(db)
            media_repo = MediaRepository(db)
            analytics_repo = AnalyticsRepository(db)

            demo_prof = await creator_repo.upsert_profile(
                owner_user_id=user_a_id,
                username=demo.profile.username,
                source_type="synthetic_demo",
                source_id=demo_src_id,
                license_reference="internal_synthetic_demo",
                data_freshness="synthetic_fixture",
                collected_at=now,
                display_name=demo.profile.display_name,
                followers_count=demo.profile.followers_count,
                following_count=demo.profile.following_count,
                media_count=demo.profile.media_count,
            )
            for idx, rec in enumerate(demo.media):
                m = await media_repo.upsert_media_with_metrics(
                    owner_user_id=user_a_id,
                    creator_profile_id=demo_prof.id,
                    import_job_id=None,
                    source_type="synthetic_demo",
                    source_id=demo_src_id,
                    license_reference="internal_synthetic_demo",
                    data_freshness="synthetic_fixture",
                    collected_at=now,
                    dedup_key=rec.dedup_key,
                    external_media_id=rec.external_media_id,
                    external_source_ref=rec.external_media_id,
                    shortcode=rec.shortcode,
                    media_type=rec.media_type,
                    media_product_type=rec.media_product_type,
                    caption=rec.caption,
                    hashtags=rec.hashtags,
                    permalink=rec.permalink,
                    video_duration_seconds=rec.video_duration_seconds,
                    published_at=rec.published_at,
                    views=rec.metrics.views,
                    reach=rec.metrics.reach,
                    likes=rec.metrics.likes,
                    comments=rec.metrics.comments,
                    shares=rec.metrics.shares,
                    saves=rec.metrics.saves,
                    total_interactions=rec.metrics.total_interactions,
                    engagement_rate_by_reach=rec.metrics.engagement_rate_by_reach,
                    save_rate=rec.metrics.save_rate,
                    availability_notes=rec.metrics.availability_notes,
                )
                snap = await analytics_repo.record_media_snapshot(
                    owner_user_id=user_a_id,
                    creator_profile_id=demo_prof.id,
                    media_id=m.id,
                    snapshot_date=rec.published_at.date(),
                    source_type="synthetic_demo",
                    source_id=demo_src_id,
                    license_reference="internal_synthetic_demo",
                    data_freshness="synthetic_fixture",
                    collected_at=now,
                    views=rec.metrics.views,
                    reach=rec.metrics.reach,
                    likes=rec.metrics.likes,
                    comments=rec.metrics.comments,
                    shares=rec.metrics.shares,
                    saves=rec.metrics.saves,
                    total_interactions=rec.metrics.total_interactions,
                    engagement_rate_by_reach=rec.metrics.engagement_rate_by_reach,
                )
                snap.followers_count = 14200 + idx * 150

            # Also seed public_research profile with NULL reach/saves
            pub_prof = await creator_repo.upsert_profile(
                owner_user_id=user_a_id,
                username="public_ref_a",
                source_type="public_research",
                source_id=pub_src_id,
                license_reference="cc_by_research",
                data_freshness="static_research_snapshot",
                collected_at=now,
                followers_count=20000,
            )
            await media_repo.upsert_media_with_metrics(
                owner_user_id=user_a_id,
                creator_profile_id=pub_prof.id,
                import_job_id=None,
                source_type="public_research",
                source_id=pub_src_id,
                license_reference="cc_by_research",
                data_freshness="static_research_snapshot",
                collected_at=now,
                dedup_key="pub:1",
                external_media_id="pub_1",
                external_source_ref="pub_1",
                shortcode=None,
                media_type="VIDEO",
                media_product_type="REELS",
                caption="Public research sample #tech",
                hashtags=["#tech"],
                permalink=None,
                video_duration_seconds=None,
                published_at=now,
                views=5000,
                reach=None,
                likes=300,
                comments=15,
                shares=None,
                saves=None,
                total_interactions=None,
                engagement_rate_by_reach=None,
                save_rate=None,
                availability_notes={},
            )
            demo_prof_id = demo_prof.id
            pub_prof_id = pub_prof.id

    runtime_url = build_local_runtime_url(str(admin_eng.url))
    settings = build_isolated_settings(
        app_env="test",
        database_url=runtime_url,
        database_ssl_mode="disable",
        jwt_signing_key="test-intelligence-jwt-key-min-32-chars",
        cors_origins="http://localhost:3000",
    )
    app = create_app(settings_override=settings)

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with runtime_maker() as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield {
                "client": client,
                "settings": settings,
                "user_a_id": user_a_id,
                "user_b_id": user_b_id,
                "demo_prof_id": demo_prof_id,
                "pub_prof_id": pub_prof_id,
            }
    finally:
        async with admin_maker() as db:
            async with db.begin():
                await db.execute(
                    text(
                        "TRUNCATE TABLE public.audience_insights, public.performance_history, "
                        "public.media_metrics, public.creator_media, public.creator_categories, "
                        "public.creator_profiles, public.oauth_tokens, public.social_accounts, "
                        "public.data_import_jobs, public.data_sources, public.user_sessions, "
                        "public.user_roles, public.users RESTART IDENTITY CASCADE"
                    )
                )


async def test_intelligence_http_endpoints_auth_provenance_and_rls_isolation(
    intelligence_http_env: dict[str, object],
) -> None:
    """Verify all 7 /api/v1/intelligence/* endpoints, auth, RLS isolation & provenance guards."""
    client = intelligence_http_env["client"]
    settings = intelligence_http_env["settings"]
    user_a_id = intelligence_http_env["user_a_id"]
    user_b_id = intelligence_http_env["user_b_id"]
    demo_prof_id = intelligence_http_env["demo_prof_id"]
    pub_prof_id = intelligence_http_env["pub_prof_id"]
    assert isinstance(client, AsyncClient)
    assert isinstance(settings, Settings)
    assert isinstance(user_a_id, uuid.UUID)
    assert isinstance(user_b_id, uuid.UUID)
    assert isinstance(demo_prof_id, uuid.UUID)
    assert isinstance(pub_prof_id, uuid.UUID)

    endpoints = (
        "/api/v1/intelligence/overview",
        "/api/v1/intelligence/engagement",
        "/api/v1/intelligence/content-performance",
        "/api/v1/intelligence/growth",
        "/api/v1/intelligence/content-categories",
        "/api/v1/intelligence/posting-patterns",
        "/api/v1/intelligence/creator-score",
    )

    # 1. Unauthenticated requests MUST fail 401 on every intelligence endpoint
    for ep in endpoints:
        assert (await client.get(ep)).status_code == 401

    tok_a = create_access_token(user_id=user_a_id, role="creator", settings=settings)
    tok_b = create_access_token(user_id=user_b_id, role="creator", settings=settings)
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    # 2. Default overview without source_type skips synthetic_demo/public_research -> 404
    default_ov = await client.get("/api/v1/intelligence/overview", headers=hdr_a)
    assert default_ov.status_code == 404

    # 3. Explicit synthetic_demo overview + all 6 component endpoints succeed for User A
    ov = await client.get(
        f"/api/v1/intelligence/overview?creator_id={demo_prof_id}&source_type=synthetic_demo",
        headers=hdr_a,
    )
    assert ov.status_code == 200, ov.text
    ov_json = ov.json()
    assert ov_json["provenance"]["is_synthetic"] is True
    assert ov_json["creator_score"]["insufficient_data"] is False
    assert ov_json["creator_score"]["overall_score"] is not None
    assert ov_json["growth"]["net_follower_change"] == 600

    for ep in endpoints[1:]:
        resp = await client.get(
            f"{ep}?creator_id={demo_prof_id}&source_type=synthetic_demo",
            headers=hdr_a,
        )
        assert resp.status_code == 200, f"{ep}: {resp.text}"
        assert resp.json()["provenance"]["source_type"] == "synthetic_demo"

    # Pagination on content-performance
    paged = await client.get(
        f"/api/v1/intelligence/content-performance?creator_id={demo_prof_id}&page=2&page_size=2",
        headers=hdr_a,
    )
    assert paged.status_code == 200
    assert paged.json()["pagination"]["total_items"] == 5
    assert len(paged.json()["ranked_items"]) == 2

    # 4. public_research NEVER exposes private reach/saves/total_interactions
    pub_eng = await client.get(
        f"/api/v1/intelligence/engagement?creator_id={pub_prof_id}",
        headers=hdr_a,
    )
    assert pub_eng.status_code == 200
    pub_data = pub_eng.json()
    assert pub_data["provenance"]["is_public_research"] is True
    assert pub_data["overall"]["avg_reach"] is None
    assert pub_data["overall"]["avg_saves"] is None
    assert pub_data["overall"]["avg_engagement_rate_by_reach"] is None

    # 5. Provenance mixing & invalid date range rejected 422
    mix_res = await client.get(
        f"/api/v1/intelligence/engagement?creator_id={demo_prof_id}&source_type=instagram_api",
        headers=hdr_a,
    )
    assert mix_res.status_code == 422
    assert mix_res.json()["error"]["code"] == "PROVENANCE_ISOLATION_VIOLATION"

    bad_dates = await client.get(
        f"/api/v1/intelligence/growth?creator_id={demo_prof_id}&start_date=2026-12-10&end_date=2026-12-01",
        headers=hdr_a,
    )
    assert bad_dates.status_code == 422
    assert bad_dates.json()["error"]["code"] == "INVALID_DATE_RANGE"

    # 6. Cross-tenant RLS isolation: User B receives 404 across ALL 7 intelligence endpoints
    for ep in endpoints:
        cross_res = await client.get(f"{ep}?creator_id={demo_prof_id}", headers=hdr_b)
        assert cross_res.status_code == 404
        assert cross_res.json()["error"]["code"] == "CREATOR_PROFILE_NOT_FOUND"
