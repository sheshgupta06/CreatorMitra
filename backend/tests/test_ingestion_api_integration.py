"""HTTP + PostgreSQL RLS integration tests for Milestone 1 Data Collection Engine."""

import json
import uuid
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.database.session import get_db
from app.main import create_app
from app.models.core import DataSource, User, UserRole
from tests.conftest import build_isolated_settings
from tests.test_rls_and_runtime_role import (
    build_local_runtime_url,
    rls_engines,  # noqa: F401
)


@pytest.fixture
async def ingestion_test_env(
    rls_engines: tuple[AsyncEngine, AsyncEngine],  # noqa: F811
) -> AsyncGenerator[tuple[AsyncClient, AsyncEngine, Settings, uuid.UUID, uuid.UUID], None]:
    """Mount FastAPI app wired to `creatormitra_app` runtime DB on isolated `creatormitra_test`."""
    admin_eng, runtime_eng = rls_engines
    admin_maker = async_sessionmaker(bind=admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_maker = async_sessionmaker(
        bind=runtime_eng, class_=AsyncSession, expire_on_commit=False
    )

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    verified_upload_src_id = uuid.uuid4()
    pending_src_id = uuid.uuid4()

    async with admin_maker() as db:
        async with db.begin():
            await db.execute(
                text(
                    "TRUNCATE TABLE public.oauth_tokens, public.social_accounts, "
                    "public.data_import_jobs, public.data_sources, public.user_sessions, "
                    "public.user_roles, public.users RESTART IDENTITY CASCADE"
                )
            )
            db.add_all(
                [
                    User(
                        id=user_a_id,
                        email="creator_a@example.com",
                        auth_provider="email",
                        password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        is_email_verified=True,
                    ),
                    User(
                        id=user_b_id,
                        email="creator_b@example.com",
                        auth_provider="email",
                        password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        is_email_verified=True,
                    ),
                    UserRole(user_id=user_a_id, role="creator"),
                    UserRole(user_id=user_b_id, role="creator"),
                    DataSource(
                        id=verified_upload_src_id,
                        name="User CSV/JSON Upload",
                        source_type="user_upload",
                        license_reference="user_authorized_export",
                        audit_status="verified",
                    ),
                    DataSource(
                        id=pending_src_id,
                        name="Unverified Pending Source",
                        source_type="public_dataset",
                        license_reference="pending_review",
                        audit_status="pending",
                    ),
                ]
            )

    runtime_url = build_local_runtime_url(str(admin_eng.url))
    settings = build_isolated_settings(
        app_env="test",
        database_url=runtime_url,
        database_ssl_mode="disable",
        jwt_signing_key="test-ingestion-jwt-key-at-least-32-chars",
        cors_origins="http://localhost:3000",
    )
    app = create_app(settings_override=settings)

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with runtime_maker() as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client, admin_eng, settings, user_a_id, user_b_id


def _auth_headers(
    user_id: uuid.UUID,
    settings: Settings,
    csrf_token: str = "csrf_tok_123",
) -> dict[str, str]:
    token = create_access_token(user_id=user_id, role="creator", settings=settings)
    return {
        "Authorization": f"Bearer {token}",
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": csrf_token,
    }


async def test_ingestion_endpoints_require_auth_and_csrf(
    ingestion_test_env: tuple[AsyncClient, AsyncEngine, Settings, uuid.UUID, uuid.UUID],
) -> None:
    client, _admin_eng, settings, user_a_id, _ = ingestion_test_env

    assert (await client.get("/api/v1/uploads/jobs")).status_code == 401
    assert (await client.get("/api/v1/ingestion/demo-dataset")).status_code == 401
    assert (await client.get("/api/v1/ingestion/sources")).status_code == 401

    token = create_access_token(user_id=user_a_id, role="creator", settings=settings)
    res_no_csrf = await client.post(
        "/api/v1/uploads/import",
        headers={"Authorization": f"Bearer {token}", "Origin": "http://localhost:3000"},
        json={"filename": "a.csv", "file_format": "csv", "content": "x"},
    )
    assert res_no_csrf.status_code == 403
    assert res_no_csrf.json()["error"]["code"] == "CSRF_TOKEN_INVALID"


async def test_multipart_csv_and_json_upload_with_tenant_rls_isolation(
    ingestion_test_env: tuple[AsyncClient, AsyncEngine, Settings, uuid.UUID, uuid.UUID],
) -> None:
    client, _admin_eng, settings, user_a_id, user_b_id = ingestion_test_env
    csrf_a = "csrf_user_a_token"
    csrf_b = "csrf_user_b_token"
    client.cookies.set(settings.csrf_cookie_name, csrf_a)

    csv_bytes = (
        b"external_media_id,media_type,media_product_type,caption,published_at,"
        b"views,reach,likes,comments,shares,saves\n"
        b"reel_1,VIDEO,REELS,Test Reel #ai,2026-12-01T10:00:00Z,1200,900,90,10,5,25\n"
        b"reel_2,IMAGE,FEED,Missing reach,2026-12-02T10:00:00Z,,,30,2,,\n"
    )

    upload_res = await client.post(
        "/api/v1/uploads/import",
        headers=_auth_headers(user_a_id, settings, csrf_a),
        files={"file": ("creator_reels.csv", csv_bytes, "text/csv")},
    )
    assert upload_res.status_code == 201, upload_res.text
    payload = upload_res.json()
    assert payload["provenance"] == "user_upload"
    assert payload["db_source_type"] == "user_upload"
    assert payload["is_synthetic"] is False
    assert payload["job"]["status"] == "completed"
    assert payload["job"]["rows_total"] == 2
    assert payload["job"]["rows_accepted"] == 2
    assert payload["job"]["rows_rejected"] == 0
    assert len(payload["records_preview"]) == 2
    job_a_id = payload["job"]["id"]

    # JSON envelope upload including a duplicate and invalid row.
    json_env_res = await client.post(
        "/api/v1/uploads/import",
        headers=_auth_headers(user_a_id, settings, csrf_a),
        json={
            "filename": "batch.json",
            "file_format": "json",
            "content": {
                "profile": {"username": "creator_a"},
                "media": [
                    {
                        "external_media_id": "j1",
                        "media_type": "VIDEO",
                        "published_at": "2026-12-03T12:00:00Z",
                        "views": 400,
                    },
                    {
                        "external_media_id": "j1",
                        "media_type": "VIDEO",
                        "published_at": "2026-12-03T12:00:00Z",
                        "views": 400,
                    },
                    {
                        "external_media_id": "j_bad",
                        "media_type": "IMAGE",
                        "published_at": "2026-12-04T12:00:00Z",
                        "likes": -10,
                    },
                ],
            },
        },
    )
    assert json_env_res.status_code == 201, json_env_res.text
    j_payload = json_env_res.json()
    assert j_payload["job"]["file_format"] == "json"
    assert j_payload["job"]["rows_total"] == 3
    assert j_payload["job"]["rows_accepted"] == 1
    assert j_payload["job"]["rows_rejected"] == 1
    assert j_payload["quality"]["duplicate_rows_skipped"] == 1

    # User A lists own jobs and retrieves job_a_id.
    list_a = await client.get(
        "/api/v1/uploads/jobs",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert list_a.status_code == 200
    assert list_a.json()["pagination"]["total_items"] == 2

    get_a = await client.get(
        f"/api/v1/jobs/{job_a_id}",
        headers=_auth_headers(user_a_id, settings, csrf_a),
    )
    assert get_a.status_code == 200
    assert get_a.json()["id"] == job_a_id

    # Cross-tenant isolation: User B under creatormitra_app RLS cannot see or fetch User A's jobs.
    client.cookies.set(settings.csrf_cookie_name, csrf_b)
    list_b = await client.get(
        "/api/v1/uploads/jobs",
        headers=_auth_headers(user_b_id, settings, csrf_b),
    )
    assert list_b.status_code == 200
    assert list_b.json()["pagination"]["total_items"] == 0

    get_cross = await client.get(
        f"/api/v1/jobs/{job_a_id}",
        headers=_auth_headers(user_b_id, settings, csrf_b),
    )
    assert get_cross.status_code == 404
    assert get_cross.json()["error"]["code"] == "JOB_NOT_FOUND"

    # Synthetic demo dataset and verified-only source discovery.
    demo_res = await client.get(
        "/api/v1/ingestion/demo-dataset",
        headers=_auth_headers(user_b_id, settings, csrf_b),
    )
    assert demo_res.status_code == 200
    demo_body = demo_res.json()
    assert demo_body["source_type"] == "synthetic_demo"
    assert demo_body["is_synthetic"] is True
    assert len(demo_body["media"]) == 5

    src_res = await client.get(
        "/api/v1/ingestion/sources",
        headers=_auth_headers(user_b_id, settings, csrf_b),
    )
    assert src_res.status_code == 200
    src_body = src_res.json()
    assert len(src_body["verified_sources"]) == 1
    assert src_body["verified_sources"][0]["source_type"] == "user_upload"
    cap_map = {c["provenance"]: c for c in src_body["capabilities"]}
    assert cap_map["instagram_api"]["enabled"] is False

    # OpenAPI schema contains new ingestion routes without importing python-multipart.
    openapi = await client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/api/v1/uploads/import" in paths
    assert "/api/v1/uploads/jobs" in paths
    assert "/api/v1/jobs/{job_id}" in paths
    assert "/api/v1/ingestion/demo-dataset" in paths
    assert "/api/v1/ingestion/sources" in paths


async def test_upload_fails_closed_when_no_verified_source_or_bad_multipart(
    ingestion_test_env: tuple[AsyncClient, AsyncEngine, Settings, uuid.UUID, uuid.UUID],
) -> None:
    client, admin_eng, settings, user_a_id, _ = ingestion_test_env
    csrf_a = "csrf_user_a_token"
    client.cookies.set(settings.csrf_cookie_name, csrf_a)

    bad_file = await client.post(
        "/api/v1/uploads/import",
        headers=_auth_headers(user_a_id, settings, csrf_a),
        files={"file": ("payload.bin", b"\x00\x01\x02", "application/octet-stream")},
    )
    assert bad_file.status_code == 415

    # Remove verified user_upload source -> must fail closed 503 DATA_SOURCE_NOT_CONFIGURED.
    async with admin_eng.connect() as conn:
        async with conn.begin():
            await conn.execute(
                text("DELETE FROM public.data_sources WHERE source_type = 'user_upload'")
            )

    valid_csv = (
        b"external_media_id,media_type,published_at\n"
        b"r1,VIDEO,2026-12-01T10:00:00Z\n"
    )
    no_src_res = await client.post(
        "/api/v1/uploads/import",
        headers=_auth_headers(user_a_id, settings, csrf_a),
        files={"file": ("valid.csv", valid_csv, "text/csv")},
    )
    assert no_src_res.status_code == 503
    assert no_src_res.json()["error"]["code"] == "DATA_SOURCE_NOT_CONFIGURED"

    # Non-existent or pending source ID requested explicitly -> 404.
    raw_json = json.dumps(
        {
            "filename": "a.csv",
            "file_format": "csv",
            "content": valid_csv.decode("utf-8"),
            "data_source_id": str(uuid.uuid4()),
        }
    )
    not_found_src = await client.post(
        "/api/v1/uploads/import",
        headers={**_auth_headers(user_a_id, settings, csrf_a), "Content-Type": "application/json"},
        content=raw_json,
    )
    assert not_found_src.status_code == 404
    assert not_found_src.json()["error"]["code"] == "DATA_SOURCE_NOT_FOUND"
