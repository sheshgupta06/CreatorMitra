"""User isolation & server-side authorization foundation tests against PostgreSQL."""

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import pytest
from fastapi import APIRouter, Depends, status
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.security import (
    AuthenticatedPrincipal,
    create_access_token,
    enforce_resource_owner,
    get_active_principal_and_db,
    get_current_principal,
    require_role,
)
from app.database.session import create_engine_from_settings, get_db
from app.main import create_app
from app.models.core import DataImportJob, DataSource, User, UserRole
from app.modules.ingestion.repository import ImportJobRepository
from tests.conftest import build_isolated_settings
from tests.test_database_integration import (
    build_isolated_alembic_env,
    ensure_test_migration_role,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


class ScopedJobCreateRequest(BaseModel):
    """Strict input schema rejecting client-supplied owner_user_id overrides."""

    model_config = ConfigDict(extra="forbid")

    data_source_id: uuid.UUID
    file_format: Literal["csv", "json"]


@pytest.fixture
async def isolated_app_and_db() -> AsyncGenerator[tuple[AsyncClient, AsyncEngine, Settings], None]:
    """Mount scoped test routes against isolated PostgreSQL test DB."""
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("TEST_DATABASE_URL not set; skipping user isolation DB tests.")
    if "test" not in url.rsplit("/", 1)[-1].lower():
        raise RuntimeError("TEST_DATABASE_URL must point to an isolated test database.")

    await ensure_test_migration_role(url)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=build_isolated_alembic_env(url),
        check=True,
        capture_output=True,
        text=True,
    )

    settings = build_isolated_settings(
        app_env="test",
        database_url=url,
        database_ssl_mode="require"
        if os.environ.get("TEST_DATABASE_SSL_MODE", "disable") == "require"
        else "disable",
        jwt_signing_key="test-isolation-signing-key-at-least-32-chars",
        cors_origins="http://localhost:3000",
    )
    engine = create_engine_from_settings(settings)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    app = create_app(settings_override=settings)
    # Override settings dependency so get_current_principal uses the test signing key
    from app.core.config import get_settings

    async def override_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as db:
            yield db

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = override_db

    scoped_router = APIRouter(prefix="/test-isolation")

    @scoped_router.post("/jobs", status_code=status.HTTP_201_CREATED)
    async def create_job(
        payload: ScopedJobCreateRequest,
        principal: AuthenticatedPrincipal = Depends(get_current_principal),  # noqa: B008
    ) -> dict[str, str]:
        async with session_factory() as db:
            repo = ImportJobRepository(db)
            job = await repo.create_for_owner(
                owner_user_id=principal.user_id,
                data_source_id=payload.data_source_id,
                file_format=payload.file_format,
            )
            await db.commit()
            return {"id": str(job.id), "owner_user_id": str(job.owner_user_id)}

    @scoped_router.get("/jobs")
    async def list_jobs(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),  # noqa: B008
    ) -> dict[str, list[dict[str, str]]]:
        async with session_factory() as db:
            repo = ImportJobRepository(db)
            jobs = await repo.list_for_owner(principal.user_id)
            return {
                "items": [{"id": str(j.id), "owner_user_id": str(j.owner_user_id)} for j in jobs]
            }

    @scoped_router.get("/jobs/{job_id}")
    async def get_job(
        job_id: uuid.UUID,
        principal: AuthenticatedPrincipal = Depends(get_current_principal),  # noqa: B008
    ) -> dict[str, str]:
        async with session_factory() as db:
            raw_job = await db.get(DataImportJob, job_id)
            if raw_job is None:
                raise AppException("NOT_FOUND", "Job not found.", status.HTTP_404_NOT_FOUND)
            enforce_resource_owner(raw_job.owner_user_id, principal)
            return {"id": str(raw_job.id), "owner_user_id": str(raw_job.owner_user_id)}

    @scoped_router.get("/admin-only")
    async def admin_only(
        principal: AuthenticatedPrincipal = Depends(require_role("admin")),  # noqa: B008
    ) -> dict[str, str]:
        return {"user_id": str(principal.user_id), "role": principal.role}

    @scoped_router.get("/active-profile")
    async def active_profile(
        auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
            get_active_principal_and_db
        ),  # noqa: B008
    ) -> dict[str, str]:
        principal, _db = auth_ctx
        return {"user_id": str(principal.user_id), "role": principal.role}

    app.include_router(scoped_router)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, engine, settings
    finally:
        await engine.dispose()


async def test_user_isolation_and_server_side_ownership_enforcement(
    isolated_app_and_db: tuple[AsyncClient, AsyncEngine, Settings],
) -> None:
    """Prove own-only access, cross-user rejection, payload non-override, and 401 enforcement."""
    client, engine, settings = isolated_app_and_db
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as db:
        suffix = uuid.uuid4().hex[:8]
        user_a = User(
            email=f"iso_a_{suffix}@example.com",
            auth_provider="email",
            password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            is_email_verified=True,
        )
        user_b = User(
            email=f"iso_b_{suffix}@example.com",
            auth_provider="email",
            password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            is_email_verified=True,
        )
        source = DataSource(
            name="Isolation Test Upload",
            source_type="user_upload",
            license_reference="user_authorized_export",
            audit_status="verified",
        )
        db.add_all([user_a, user_b, source])
        await db.flush()
        db.add_all(
            [
                UserRole(user_id=user_a.id, role="creator"),
                UserRole(user_id=user_b.id, role="creator"),
            ]
        )
        await db.commit()
        user_a_id, user_b_id, source_id = user_a.id, user_b.id, source.id

    token_a = create_access_token(user_a_id, "creator", settings=settings)
    token_b = create_access_token(user_b_id, "creator", settings=settings)

    try:
        # 1. Unauthenticated / forged token rejected server-side with 401
        unauth = await client.get("/test-isolation/jobs")
        assert unauth.status_code == 401

        forged = await client.get(
            "/test-isolation/jobs",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        assert forged.status_code == 401

        # 2. User A creates a job; ownership assigned from server principal A
        created = await client.post(
            "/test-isolation/jobs",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"data_source_id": str(source_id), "file_format": "csv"},
        )
        assert created.status_code == 201
        job_a_id = created.json()["id"]
        assert created.json()["owner_user_id"] == str(user_a_id)

        # 3. User B cannot spoof ownership via request payload
        spoof = await client.post(
            "/test-isolation/jobs",
            headers={"Authorization": f"Bearer {token_b}"},
            json={
                "data_source_id": str(source_id),
                "file_format": "csv",
                "owner_user_id": str(user_a_id),
            },
        )
        assert spoof.status_code == 422

        # 4. User A lists only their own job; User B list does not contain User A's job
        list_a = await client.get(
            "/test-isolation/jobs",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert list_a.status_code == 200
        assert [item["id"] for item in list_a.json()["items"]] == [job_a_id]

        list_b = await client.get(
            "/test-isolation/jobs",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert list_b.status_code == 200
        assert list_b.json()["items"] == []

        # 5. Direct cross-user access by User B to User A's job ID is rejected (403)
        cross_read = await client.get(
            f"/test-isolation/jobs/{job_a_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert cross_read.status_code == 403
        assert cross_read.json()["error"]["code"] == "FORBIDDEN"

        # 6. Owner A can access their own job
        own_read = await client.get(
            f"/test-isolation/jobs/{job_a_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert own_read.status_code == 200
        assert own_read.json()["id"] == job_a_id

        # 7. Normal user cannot access admin-only route (403 FORBIDDEN)
        admin_denied = await client.get(
            "/test-isolation/admin-only",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert admin_denied.status_code == 403

        # 8. Active user passes get_active_principal_and_db; disabled user is rejected (401)
        active_ok = await client.get(
            "/test-isolation/active-profile",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert active_ok.status_code == 200
        assert active_ok.json()["role"] == "creator"

        async with session_factory() as db:
            usr_b = await db.get(User, user_b_id)
            assert usr_b is not None
            usr_b.is_active = False
            await db.commit()

        disabled_denied = await client.get(
            "/test-isolation/active-profile",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert disabled_denied.status_code == 401
        assert disabled_denied.json()["error"]["code"] == "ACCOUNT_UNAVAILABLE"
    finally:
        async with session_factory() as db:
            for uid in (user_a_id, user_b_id):
                usr = await db.get(User, uid)
                if usr is not None:
                    await db.delete(usr)
            await db.flush()
            src = await db.get(DataSource, source_id)
            if src is not None:
                await db.delete(src)
            await db.commit()


async def test_admin_rbac_active_db_and_cookie_auth(
    isolated_app_and_db: tuple[AsyncClient, AsyncEngine, Settings],
) -> None:
    """Verify active DB checks in require_role(), HttpOnly cookie auth, and delete deny."""
    client, engine, settings = isolated_app_and_db
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as db:
        admin_user = User(
            email=f"admin_{uuid.uuid4().hex[:8]}@example.com",
            auth_provider="email",
            password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            is_email_verified=True,
        )
        db.add(admin_user)
        await db.flush()
        db.add(UserRole(user_id=admin_user.id, role="admin"))
        await db.commit()
        admin_id = admin_user.id

    admin_token = create_access_token(admin_id, "admin", settings=settings)

    try:
        # 1. Active admin succeeds with Bearer header
        admin_ok = await client.get(
            "/test-isolation/admin-only",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert admin_ok.status_code == 200
        assert admin_ok.json() == {"user_id": str(admin_id), "role": "admin"}

        # 2. Active admin succeeds via configured HttpOnly access cookie (without Bearer header)
        client.cookies.set(settings.access_cookie_name, admin_token)
        cookie_ok = await client.get("/test-isolation/admin-only")
        assert cookie_ok.status_code == 200
        assert cookie_ok.json() == {"user_id": str(admin_id), "role": "admin"}

        # 3. Forged access cookie is rejected with 401
        client.cookies.set(settings.access_cookie_name, "tampered.cookie.jwt")
        cookie_forged = await client.get("/test-isolation/admin-only")
        assert cookie_forged.status_code == 401
        client.cookies.clear()

        # 4. Disabled admin with valid JWT is rejected by require_role() (401 ACCOUNT_UNAVAILABLE)
        async with session_factory() as db:
            usr = await db.get(User, admin_id)
            assert usr is not None
            usr.is_active = False
            await db.commit()

        disabled_admin = await client.get(
            "/test-isolation/admin-only",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert disabled_admin.status_code == 401
        assert disabled_admin.json()["error"]["code"] == "ACCOUNT_UNAVAILABLE"

        # 5. Soft-deleted admin with valid JWT is rejected by require_role() and active profile
        async with session_factory() as db:
            usr = await db.get(User, admin_id)
            assert usr is not None
            usr.is_active = True
            usr.deleted_at = datetime.now(UTC)
            await db.commit()

        deleted_admin = await client.get(
            "/test-isolation/admin-only",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert deleted_admin.status_code == 401
        assert deleted_admin.json()["error"]["code"] == "ACCOUNT_UNAVAILABLE"

        deleted_profile = await client.get(
            "/test-isolation/active-profile",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert deleted_profile.status_code == 401
        assert deleted_profile.json()["error"]["code"] == "ACCOUNT_UNAVAILABLE"

        # 6. Authoritative DB demotion overrides stale 'admin' JWT role with 403 FORBIDDEN
        async with session_factory() as db:
            usr = await db.get(User, admin_id)
            assert usr is not None
            usr.deleted_at = None
            role_row = (
                await db.execute(select(UserRole).where(UserRole.user_id == admin_id))
            ).scalar_one()
            role_row.role = "creator"
            await db.commit()

        demoted_admin = await client.get(
            "/test-isolation/admin-only",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert demoted_admin.status_code == 403
        assert demoted_admin.json()["error"]["code"] == "FORBIDDEN"
    finally:
        client.cookies.clear()
        async with session_factory() as db:
            usr = await db.get(User, admin_id)
            if usr is not None:
                await db.delete(usr)
            await db.commit()
