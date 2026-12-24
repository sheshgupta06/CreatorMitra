"""PostgreSQL RLS, provenance, CRUD, and HTTP API tests for Milestone 3 Creator Data Foundation."""

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.database.session import get_db, open_tenant_transaction
from app.main import create_app
from app.models.core import DataSource, SocialAccount, User, UserRole
from app.modules.audience.models import AudienceInsights
from app.modules.creators.models import ContentCategory, CreatorCategory, CreatorProfile
from app.modules.media.models import CreatorMedia, MediaMetrics
from tests.conftest import build_isolated_settings
from tests.test_rls_and_runtime_role import (
    build_local_runtime_url,
    rls_engines,  # noqa: F401
)


@pytest.fixture
async def creator_data_env(
    rls_engines: tuple[AsyncEngine, AsyncEngine],  # noqa: F811
) -> AsyncGenerator[dict[str, object], None]:
    """Prepare isolated `creatormitra_test` DB with two users, sources, and FastAPI app."""
    admin_eng, runtime_eng = rls_engines
    admin_maker = async_sessionmaker(bind=admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_maker = async_sessionmaker(
        bind=runtime_eng, class_=AsyncSession, expire_on_commit=False
    )

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    upload_src_id = uuid.uuid4()
    ig_src_id = uuid.uuid4()
    demo_src_id = uuid.uuid4()
    public_src_id = uuid.uuid4()
    social_a_id = uuid.uuid4()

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
                        email="creator_alpha@example.com",
                        auth_provider="email",
                        password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        is_email_verified=True,
                        display_name="Alpha Creator",
                    ),
                    User(
                        id=user_b_id,
                        email="creator_beta@example.com",
                        auth_provider="email",
                        password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        is_email_verified=True,
                        display_name="Beta Creator",
                    ),
                    UserRole(user_id=user_a_id, role="creator"),
                    UserRole(user_id=user_b_id, role="creator"),
                    SocialAccount(
                        id=social_a_id,
                        owner_user_id=user_a_id,
                        platform="instagram",
                        ig_user_id="17841400999888",
                        username="alpha_ig",
                        account_type="creator",
                        connection_status="connected",
                        granted_scopes=["instagram_basic", "instagram_manage_insights"],
                    ),
                    DataSource(
                        id=upload_src_id,
                        name="User CSV/JSON Upload",
                        source_type="user_upload",
                        license_reference="user_authorized_export",
                        audit_status="verified",
                    ),
                    DataSource(
                        id=ig_src_id,
                        name="Official Meta Instagram Graph API",
                        source_type="meta_api",
                        license_reference="meta_platform_terms",
                        audit_status="verified",
                    ),
                    DataSource(
                        id=demo_src_id,
                        name="CreatorMitra Synthetic Demo",
                        source_type="synthetic_demo",
                        license_reference="internal_synthetic_demo",
                        audit_status="verified",
                    ),
                    DataSource(
                        id=public_src_id,
                        name="Public Creator Benchmark Research",
                        source_type="public_dataset",
                        license_reference="public_academic_cc_by",
                        audit_status="verified",
                    ),
                ]
            )

    runtime_url = build_local_runtime_url(str(admin_eng.url))
    settings = build_isolated_settings(
        app_env="test",
        database_url=runtime_url,
        database_ssl_mode="disable",
        jwt_signing_key="test-creator-data-jwt-key-min-32-chars",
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
                "admin_eng": admin_eng,
                "runtime_eng": runtime_eng,
                "settings": settings,
                "user_a_id": user_a_id,
                "user_b_id": user_b_id,
                "social_a_id": social_a_id,
                "upload_src_id": upload_src_id,
                "ig_src_id": ig_src_id,
                "demo_src_id": demo_src_id,
                "public_src_id": public_src_id,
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


def _auth_headers(
    user_id: uuid.UUID,
    settings: Settings,
    csrf_token: str = "csrf_creator_tok",
) -> dict[str, str]:
    token = create_access_token(user_id=user_id, role="creator", settings=settings)
    return {
        "Authorization": f"Bearer {token}",
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": csrf_token,
    }


async def test_schema_rls_and_provenance_db_constraints(
    creator_data_env: dict[str, object],
) -> None:
    """Verify all 7 new tables, RLS, single-primary category, and public_research DB guards."""
    admin_eng = creator_data_env["admin_eng"]
    runtime_eng = creator_data_env["runtime_eng"]
    user_a_id = creator_data_env["user_a_id"]
    public_src_id = creator_data_env["public_src_id"]
    upload_src_id = creator_data_env["upload_src_id"]
    assert isinstance(admin_eng, AsyncEngine)
    assert isinstance(runtime_eng, AsyncEngine)
    assert isinstance(user_a_id, uuid.UUID)
    assert isinstance(public_src_id, uuid.UUID)
    assert isinstance(upload_src_id, uuid.UUID)

    expected_tables = {
        "content_categories",
        "creator_profiles",
        "creator_categories",
        "creator_media",
        "media_metrics",
        "performance_history",
        "audience_insights",
    }
    async with admin_eng.connect() as conn:
        tables = await conn.run_sync(lambda sc: set(inspect(sc).get_table_names()))
        assert expected_tables.issubset(tables)

        rls_rows = (
            await conn.execute(
                text(
                    "SELECT relname, relrowsecurity FROM pg_class "
                    "WHERE relnamespace = 'public'::regnamespace "
                    "AND relname = ANY(:names)"
                ),
                {"names": list(expected_tables)},
            )
        ).all()
        assert {name for name, enabled in rls_rows if enabled} == expected_tables

    admin_maker = async_sessionmaker(bind=admin_eng, class_=AsyncSession, expire_on_commit=False)
    now = datetime.now(UTC)

    # DB constraint 1: public_research CANNOT persist private reach/saves/total_interactions
    async with admin_maker() as db:
        async with db.begin():
            prof = CreatorProfile(
                owner_user_id=user_a_id,
                username="public_bench_user",
                source_type="public_research",
                source_id=public_src_id,
                collected_at=now,
                license_reference="public_academic_cc_by",
                data_freshness="static_research_snapshot",
            )
            db.add(prof)
            await db.flush()
            media = CreatorMedia(
                owner_user_id=user_a_id,
                creator_profile_id=prof.id,
                dedup_key="pub-1",
                media_type="VIDEO",
                media_product_type="REELS",
                published_at=now,
                source_type="public_research",
                source_id=public_src_id,
                collected_at=now,
                license_reference="public_academic_cc_by",
                data_freshness="static_research_snapshot",
            )
            db.add(media)
            await db.flush()
            pub_prof_id = prof.id
            pub_media_id = media.id

    with pytest.raises(IntegrityError):
        async with admin_maker() as db:
            async with db.begin():
                db.add(
                    MediaMetrics(
                        owner_user_id=user_a_id,
                        media_id=pub_media_id,
                        views=1000,
                        reach=800,
                        source_type="public_research",
                        source_id=public_src_id,
                        collected_at=now,
                        license_reference="public_academic_cc_by",
                        data_freshness="static_research_snapshot",
                    )
                )

    # DB constraint 2: public_research CANNOT persist AudienceInsights
    with pytest.raises(IntegrityError):
        async with admin_maker() as db:
            async with db.begin():
                db.add(
                    AudienceInsights(
                        owner_user_id=user_a_id,
                        creator_profile_id=pub_prof_id,
                        metric_name="follower_demographics",
                        breakdown_type="age_gender",
                        breakdown_json={"18-24": 0.4},
                        availability_status="available",
                        period="lifetime",
                        source_type="public_research",
                        source_id=public_src_id,
                        collected_at=now,
                        license_reference="public_academic_cc_by",
                        data_freshness="static_research_snapshot",
                    )
                )

    # DB constraint 3: Single primary CreatorCategory per profile + non-negative CheckConstraint
    async with admin_maker() as db:
        cats = (
            await db.execute(select(ContentCategory).order_by(ContentCategory.slug.asc()).limit(2))
        ).scalars().all()
        assert len(cats) == 2
        cat1_id, cat2_id = cats[0].id, cats[1].id

    with pytest.raises(IntegrityError):
        async with admin_maker() as db:
            async with db.begin():
                db.add(
                    CreatorCategory(
                        owner_user_id=user_a_id,
                        creator_profile_id=pub_prof_id,
                        category_id=cat1_id,
                        is_primary=True,
                        source_type="user_upload",
                        source_id=upload_src_id,
                        collected_at=now,
                        license_reference="user_authorized_export",
                        data_freshness="snapshot",
                    )
                )
                db.add(
                    CreatorCategory(
                        owner_user_id=user_a_id,
                        creator_profile_id=pub_prof_id,
                        category_id=cat2_id,
                        is_primary=True,
                        source_type="user_upload",
                        source_id=upload_src_id,
                        collected_at=now,
                        license_reference="user_authorized_export",
                        data_freshness="snapshot",
                    )
                )

    # Runtime role `creatormitra_app` cannot INSERT into shared `content_categories`
    runtime_maker = async_sessionmaker(
        bind=runtime_eng, class_=AsyncSession, expire_on_commit=False
    )
    with pytest.raises(ProgrammingError):
        async with open_tenant_transaction(runtime_maker, user_a_id) as rdb:
            rdb.add(ContentCategory(slug="illegal", name="Illegal Insert"))
            await rdb.flush()


async def test_ingestion_to_creator_data_crud_pagination_null_and_rls_isolation(
    creator_data_env: dict[str, object],
) -> None:
    """Verify upload persistence, NULL metrics, CRUD, pagination, and cross-tenant denial."""
    client = creator_data_env["client"]
    admin_eng = creator_data_env["admin_eng"]
    settings = creator_data_env["settings"]
    user_a_id = creator_data_env["user_a_id"]
    user_b_id = creator_data_env["user_b_id"]
    social_a_id = creator_data_env["social_a_id"]
    ig_src_id = creator_data_env["ig_src_id"]
    demo_src_id = creator_data_env["demo_src_id"]
    public_src_id = creator_data_env["public_src_id"]
    assert isinstance(client, AsyncClient)
    assert isinstance(admin_eng, AsyncEngine)
    assert isinstance(settings, Settings)
    assert isinstance(user_a_id, uuid.UUID)
    assert isinstance(user_b_id, uuid.UUID)
    assert isinstance(social_a_id, uuid.UUID)
    assert isinstance(ig_src_id, uuid.UUID)
    assert isinstance(demo_src_id, uuid.UUID)
    assert isinstance(public_src_id, uuid.UUID)

    # 1. Unauthenticated access rejected across all new endpoints
    rand_id = uuid.uuid4()
    for path in (
        "/api/v1/creators/me",
        "/api/v1/creators",
        f"/api/v1/creators/{rand_id}",
        f"/api/v1/creators/{rand_id}/media",
        f"/api/v1/media/{rand_id}/metrics",
        f"/api/v1/creators/{rand_id}/performance",
        f"/api/v1/creators/{rand_id}/audience-insights",
        "/api/v1/categories",
    ):
        assert (await client.get(path)).status_code == 401

    csrf_a = "csrf_alpha_tok"
    csrf_b = "csrf_beta_tok"
    client.cookies.set(settings.csrf_cookie_name, csrf_a)

    # PATCH without CSRF rejected 403
    no_csrf_token = create_access_token(user_id=user_a_id, role="creator", settings=settings)
    res_no_csrf = await client.patch(
        "/api/v1/creators/me",
        headers={"Authorization": f"Bearer {no_csrf_token}", "Origin": "http://localhost:3000"},
        json={"display_name": "Should Fail"},
    )
    assert res_no_csrf.status_code == 403

    # 2. Upload JSON batch for User A -> persists profile, media, NULL metrics & history
    upload_res = await client.post(
        "/api/v1/uploads/import",
        headers=_auth_headers(user_a_id, settings, csrf_a),
        json={
            "filename": "alpha_export.json",
            "file_format": "json",
            "content": {
                "profile": {
                    "username": "alpha_creator",
                    "display_name": "Alpha Original",
                    "followers_count": 15400,
                },
                "media": [
                    {
                        "external_media_id": "m_vid_1",
                        "media_type": "VIDEO",
                        "media_product_type": "REELS",
                        "caption": "Hook tips #ai #growth",
                        "published_at": "2026-12-01T10:00:00Z",
                        "views": 2400,
                        "reach": 1800,
                        "likes": 180,
                        "comments": 20,
                        "shares": 12,
                        "saves": 45,
                    },
                    {
                        "external_media_id": "m_img_2",
                        "media_type": "IMAGE",
                        "media_product_type": "FEED",
                        "caption": "Carousel without private insights #design",
                        "published_at": "2026-12-03T10:00:00Z",
                        "likes": 75,
                        "comments": 6,
                    },
                    {
                        "external_media_id": "m_vid_3",
                        "media_type": "VIDEO",
                        "media_product_type": "REELS",
                        "caption": "Third post for pagination",
                        "published_at": "2026-12-05T10:00:00Z",
                        "views": 900,
                        "likes": 60,
                    },
                ],
            },
        },
    )
    assert upload_res.status_code == 201, upload_res.text

    # 3. GET /creators/me and GET /categories and PATCH /creators/me
    me_res = await client.get(
        "/api/v1/creators/me",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert me_res.status_code == 200
    me_body = me_res.json()
    creator_a_id = me_body["id"]
    assert me_body["username"] == "alpha_creator"
    assert me_body["followers_count"] == 15400
    assert me_body["following_count"] is None  # NULL preserved, not 0
    assert me_body["provenance"]["source_type"] == "user_upload"
    assert me_body["provenance"]["is_synthetic"] is False

    cats_res = await client.get(
        "/api/v1/categories",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert cats_res.status_code == 200
    tech_cat = next(c for c in cats_res.json()["items"] if c["slug"] == "tech")
    edu_cat = next(c for c in cats_res.json()["items"] if c["slug"] == "education")

    patch_res = await client.patch(
        "/api/v1/creators/me",
        headers=_auth_headers(user_a_id, settings, csrf_a),
        json={
            "display_name": "Alpha Updated",
            "bio": "Educating creators on AI tools.",
            "detected_niche": "AI Education",
            "category_assignments": [
                {"category_id": tech_cat["id"], "is_primary": True, "confidence_score": 0.92},
                {"category_id": edu_cat["id"], "is_primary": False, "confidence_score": 0.81},
            ],
        },
    )
    assert patch_res.status_code == 200, patch_res.text
    patched = patch_res.json()
    assert patched["display_name"] == "Alpha Updated"
    assert len(patched["categories"]) == 2
    assert any(c["is_primary"] and c["slug"] == "tech" for c in patched["categories"])

    # 4. Media listing, pagination, filtering & NULL metric verification
    media_page1 = await client.get(
        f"/api/v1/creators/{creator_a_id}/media?page=1&page_size=2",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert media_page1.status_code == 200
    mp1 = media_page1.json()
    assert mp1["pagination"]["total_items"] == 3
    assert mp1["pagination"]["total_pages"] == 2
    assert len(mp1["items"]) == 2

    filtered_img = await client.get(
        f"/api/v1/creators/{creator_a_id}/media?media_type=IMAGE",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert filtered_img.status_code == 200
    img_items = filtered_img.json()["items"]
    assert len(img_items) == 1
    img_media_id = img_items[0]["id"]
    # Unavailable metrics MUST be JSON null, never 0
    assert img_items[0]["metrics"]["reach"] is None
    assert img_items[0]["metrics"]["views"] is None
    assert img_items[0]["metrics"]["saves"] is None
    assert img_items[0]["metrics"]["likes"] == 75

    metrics_res = await client.get(
        f"/api/v1/media/{img_media_id}/metrics",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert metrics_res.status_code == 200
    assert metrics_res.json()["metrics"]["reach"] is None
    assert metrics_res.json()["metrics"]["provenance"]["source_type"] == "user_upload"

    # 5. Performance history date-range filtering & non-fabricated summary
    perf_res = await client.get(
        f"/api/v1/creators/{creator_a_id}/performance?start_date=2026-12-01&end_date=2026-12-04",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert perf_res.status_code == 200
    perf_body = perf_res.json()
    assert perf_body["summary"]["snapshots_count"] == 2
    assert perf_body["summary"]["total_views"] == 2400
    assert perf_body["summary"]["total_likes"] == 255

    # Filtering to only Dec 3 row (where views/reach/saves are NULL) keeps summary aggregates NULL!
    perf_null_res = await client.get(
        f"/api/v1/creators/{creator_a_id}/performance?start_date=2026-12-03&end_date=2026-12-03",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert perf_null_res.status_code == 200
    null_summary = perf_null_res.json()["summary"]
    assert null_summary["total_views"] is None
    assert null_summary["total_reach"] is None
    assert null_summary["total_saves"] is None
    assert null_summary["total_likes"] == 75

    # 6. Provenance isolation: seed synthetic_demo, public_research, and instagram_api rows
    admin_maker = async_sessionmaker(bind=admin_eng, class_=AsyncSession, expire_on_commit=False)
    now = datetime.now(UTC)
    async with admin_maker() as db:
        async with db.begin():
            demo_prof = CreatorProfile(
                owner_user_id=user_a_id,
                username="alpha_demo",
                source_type="synthetic_demo",
                source_id=demo_src_id,
                collected_at=now,
                license_reference="internal_synthetic_demo",
                data_freshness="synthetic_fixture",
            )
            pub_prof = CreatorProfile(
                owner_user_id=user_a_id,
                username="public_ref_creator",
                source_type="public_research",
                source_id=public_src_id,
                collected_at=now,
                license_reference="public_academic_cc_by",
                data_freshness="static_research_snapshot",
            )
            ig_prof = CreatorProfile(
                owner_user_id=user_a_id,
                social_account_id=social_a_id,
                username="alpha_ig",
                source_type="instagram_api",
                source_id=ig_src_id,
                collected_at=now,
                license_reference="meta_platform_terms",
                data_freshness="live_graph_api",
            )
            db.add_all([demo_prof, pub_prof, ig_prof])
            await db.flush()
            db.add(
                AudienceInsights(
                    owner_user_id=user_a_id,
                    creator_profile_id=ig_prof.id,
                    social_account_id=social_a_id,
                    metric_name="follower_demographics",
                    breakdown_type="age_gender",
                    breakdown_json={"18-24_F": 0.42, "25-34_M": 0.31},
                    availability_status="available",
                    period="lifetime",
                    source_type="instagram_api",
                    source_id=ig_src_id,
                    collected_at=now,
                    license_reference="meta_platform_terms",
                    data_freshness="live_graph_api",
                )
            )
            ig_prof_id = ig_prof.id
            pub_prof_id = pub_prof.id

    # Default GET /creators excludes synthetic_demo and public_research!
    list_default = await client.get(
        "/api/v1/creators",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert list_default.status_code == 200
    source_types_default = {
        item["provenance"]["source_type"] for item in list_default.json()["items"]
    }
    assert source_types_default == {"user_upload", "instagram_api"}

    # Audience insights work for instagram_api, and reject public_research cleanly (422)
    aud_res = await client.get(
        f"/api/v1/creators/{ig_prof_id}/audience-insights?breakdown_type=age_gender",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert aud_res.status_code == 200
    assert aud_res.json()["items"][0]["availability_status"] == "available"

    aud_pub_res = await client.get(
        f"/api/v1/creators/{pub_prof_id}/audience-insights",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert aud_pub_res.status_code == 422
    assert aud_pub_res.json()["error"]["code"] == "PROVENANCE_ISOLATION_VIOLATION"

    # Cross-source mixing fails closed (422)
    mix_res = await client.get(
        f"/api/v1/creators/{creator_a_id}/media?source_type=instagram_api",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert mix_res.status_code == 422
    assert mix_res.json()["error"]["code"] == "PROVENANCE_ISOLATION_VIOLATION"

    # 7. Cross-tenant isolation: User B under creatormitra_app RLS cannot read or update User A
    client.cookies.set(settings.csrf_cookie_name, csrf_b)
    b_headers = _auth_headers(user_b_id, settings, csrf_b)
    assert (await client.get("/api/v1/creators", headers=b_headers)).json()["pagination"][
        "total_items"
    ] == 0
    assert (await client.get("/api/v1/creators/me", headers=b_headers)).status_code == 404
    assert (
        await client.get(f"/api/v1/creators/{creator_a_id}", headers=b_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/creators/{creator_a_id}/media", headers=b_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/media/{img_media_id}/metrics", headers=b_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/creators/{creator_a_id}/performance", headers=b_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/creators/{ig_prof_id}/audience-insights", headers=b_headers)
    ).status_code == 404
    assert (
        await client.patch(
            "/api/v1/creators/me",
            headers=b_headers,
            json={"creator_id": creator_a_id, "display_name": "Hijack Attempt"},
        )
    ).status_code == 404
