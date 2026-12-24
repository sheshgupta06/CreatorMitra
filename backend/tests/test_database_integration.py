"""PostgreSQL integration tests against an isolated test database (never dev/prod)."""

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.exceptions import AppException
from app.database.session import check_database_health, create_engine_from_settings
from app.models.core import (
    DataDeletionRequest,
    DataImportJob,
    DataSource,
    OAuthToken,
    SocialAccount,
    User,
    UserRole,
    UserSession,
    UserVerificationToken,
)
from app.modules.auth.session_service import SessionService
from tests.conftest import build_isolated_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]


def get_isolated_test_db_url() -> str:
    """Resolve TEST_DATABASE_URL and enforce safety guard preventing dev/prod mutation."""
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("TEST_DATABASE_URL not set; skipping PostgreSQL integration tests.")
    db_name = url.rsplit("/", 1)[-1].split("?", 1)[0].lower()
    if "test" not in db_name:
        raise RuntimeError(
            f"Refusing to run destructive integration tests against non-test DB '{db_name}'."
        )
    return url


def build_isolated_alembic_env(test_db_url: str) -> dict[str, str]:
    """Pin DATABASE_URL and DIRECT_DATABASE_URL to TEST_DATABASE_URL in subprocesses."""
    return {
        **os.environ,
        "APP_ENV": "test",
        "DATABASE_URL": test_db_url,
        "DIRECT_DATABASE_URL": test_db_url,
        "DATABASE_SSL_MODE": os.environ.get("TEST_DATABASE_SSL_MODE", "disable"),
    }


async def ensure_test_migration_role(admin_url: str) -> None:
    """Create the least-privileged migration target role without changing its credentials."""
    settings = build_isolated_settings(
        app_env="test",
        database_url=admin_url,
        database_ssl_mode="require"
        if os.environ.get("TEST_DATABASE_SSL_MODE", "disable") == "require"
        else "disable",
    )
    engine = create_engine_from_settings(settings)
    try:
        async with engine.begin() as conn:
            role = (
                await conn.execute(
                    text(
                        "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, "
                        "rolbypassrls "
                        "FROM pg_roles WHERE rolname = 'creatormitra_app'"
                    )
                )
            ).one_or_none()
            if role is None:
                await conn.execute(
                    text(
                        "CREATE ROLE creatormitra_app NOLOGIN NOSUPERUSER NOCREATEDB "
                        "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                    )
                )
            elif any(role):
                raise RuntimeError(
                    "Refusing to run migrations with an overprivileged creatormitra_app role."
                )
    finally:
        await engine.dispose()


@pytest.fixture
async def pg_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Run Alembic migrations cleanly on isolated test DB and yield engine."""
    url = get_isolated_test_db_url()
    await ensure_test_migration_role(url)
    env = build_isolated_alembic_env(url)

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    engine = create_engine_from_settings(
        build_isolated_settings(
            app_env="test",
            database_url=url,
            database_ssl_mode="require"
            if os.environ.get("TEST_DATABASE_SSL_MODE", "disable") == "require"
            else "disable",
        )
    )
    try:
        yield engine
    finally:
        await engine.dispose()


async def test_postgres_connectivity_and_migrations_up_down_roundtrip(
    pg_engine: AsyncEngine,
) -> None:
    """Verify real PostgreSQL connectivity, table creation, downgrade, and re-upgrade."""
    assert await check_database_health(pg_engine) is True

    async with pg_engine.connect() as conn:
        tables = await conn.run_sync(lambda sync_conn: set(inspect(sync_conn).get_table_names()))

    expected = {
        "alembic_version",
        "users",
        "user_roles",
        "user_sessions",
        "data_sources",
        "data_import_jobs",
        "social_accounts",
        "instagram_business_connections",
        "oauth_tokens",
        "data_deletion_requests",
        "user_verification_tokens",
        "growth_strategies",
        "growth_strategy_versions",
        "growth_recommendations",
        "generated_content_ideas",
        "action_plans",
        "action_plan_tasks",
        "recommendation_feedback",
        "creator_brand_voice",
        "reel_projects",
        "reel_content_versions",
        "generated_content_assets",
        "content_generation_jobs",
    }
    assert expected.issubset(tables)
    async with pg_engine.connect() as conn:
        social_columns = await conn.run_sync(
            lambda sync_conn: {
                column["name"] for column in inspect(sync_conn).get_columns("social_accounts")
            }
        )
    assert "business_connection_id" in social_columns
    async with pg_engine.connect() as conn:
        rls_enabled = await conn.scalar(
            text(
                "SELECT relrowsecurity FROM pg_class "
                "WHERE oid = 'public.instagram_business_connections'::regclass"
            )
        )
        policy = await conn.scalar(
            text(
                "SELECT count(*) FROM pg_policies "
                "WHERE schemaname = 'public' "
                "AND tablename = 'instagram_business_connections' "
                "AND policyname = 'instagram_business_connections_owner_all' "
                "AND 'creatormitra_app' = ANY(roles)"
            )
        )
        grants = (
            await conn.execute(
                text(
                    "SELECT "
                    "has_table_privilege('creatormitra_app', "
                    "'public.instagram_business_connections', 'SELECT'), "
                    "has_table_privilege('creatormitra_app', "
                    "'public.instagram_business_connections', 'INSERT'), "
                    "has_table_privilege('creatormitra_app', "
                    "'public.instagram_business_connections', 'UPDATE'), "
                    "has_table_privilege('creatormitra_app', "
                    "'public.instagram_business_connections', 'DELETE')"
                )
            )
        ).one()
    assert rls_enabled is True
    assert policy == 1
    assert all(grants)

    url = get_isolated_test_db_url()
    env = build_isolated_alembic_env(url)

    # First verify 0004 -> 0003 -> 0004 rollback/upgrade roundtrip
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "0003_instagram_auth_foundation"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    # Next verify full 0004 -> 0001 -> 0004 roundtrip
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "0001_foundation_baseline"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    check_res = subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    assert check_res.returncode == 0

    # Verify fail-closed downgrade guard refuses to destroy populated email/google rows
    session_factory = async_sessionmaker(pg_engine, class_=AsyncSession, expire_on_commit=False)
    guard_uid = uuid.uuid4()
    async with session_factory() as db:
        db.add(
            User(
                id=guard_uid,
                email=f"guard-{guard_uid.hex[:8]}@example.com",
                auth_provider="email",
                password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            )
        )
        await db.commit()

    try:
        failed_downgrade = subprocess.run(
            [sys.executable, "-m", "alembic", "downgrade", "0003_instagram_auth_foundation"],
            cwd=BACKEND_DIR,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert failed_downgrade.returncode != 0
        assert "ROLLBACK_BLOCKED" in (failed_downgrade.stderr + failed_downgrade.stdout)
    finally:
        async with session_factory() as db:
            usr = await db.get(User, guard_uid)
            if usr is not None:
                await db.delete(usr)
                await db.commit()


async def test_transaction_rollback_does_not_persist(pg_engine: AsyncEngine) -> None:
    """Verify explicit rollback leaves zero persisted rows."""
    session_factory = async_sessionmaker(pg_engine, class_=AsyncSession, expire_on_commit=False)
    user_id = uuid.uuid4()

    async with session_factory() as db:
        db.add(
            User(
                id=user_id,
                email=f"rollback-{user_id.hex[:8]}@example.com",
                auth_provider="email",
                password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            )
        )
        await db.flush()
        await db.rollback()

    async with session_factory() as db:
        found = await db.execute(select(User).where(User.id == user_id))
        assert found.scalar_one_or_none() is None


async def test_model_constraints_and_foreign_key_behaviors(pg_engine: AsyncEngine) -> None:
    """Verify 0004 platform auth constraints, single Super Admin index, CASCADE & RESTRICT FKs."""
    session_factory = async_sessionmaker(pg_engine, class_=AsyncSession, expire_on_commit=False)
    suffix = uuid.uuid4().hex[:8]
    owner_email = f"owner-{suffix}@example.com"
    google_email = f"creator-{suffix}@gmail.com"
    brand_email = f"brand-{suffix}@example.com"
    ig_id = f"178414{suffix}"

    async with session_factory() as db:
        user_1 = User(
            email=owner_email,
            auth_provider="email",
            password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            is_email_verified=True,
        )
        user_2 = User(
            email=google_email,
            auth_provider="google",
            google_sub=f"google-sub-{suffix}",
            is_email_verified=True,
        )
        user_3 = User(
            email=brand_email,
            auth_provider="email",
            password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            is_email_verified=False,
        )
        source = DataSource(
            name="Test Upload Source",
            source_type="user_upload",
            license_reference="user_authorized_export",
            audit_status="verified",
        )
        db.add_all([user_1, user_2, user_3, source])
        await db.flush()

        role_creator = UserRole(user_id=user_2.id, role="creator")
        role_admin = UserRole(user_id=user_1.id, role="admin")
        role_brand = UserRole(user_id=user_3.id, role="brand")
        ver_tok = UserVerificationToken(
            user_id=user_3.id,
            token_type="email_verification",
            token_hash=f"{suffix}{'a' * 56}",
            expires_at=datetime.now(UTC) + timedelta(hours=24),
        )
        social = SocialAccount(
            owner_user_id=user_1.id,
            platform="instagram",
            ig_user_id=ig_id,
            username=f"creator_{suffix}",
            account_type="creator",
            connection_status="connected",
            granted_scopes=["instagram_business_basic"],
        )
        job = DataImportJob(
            owner_user_id=user_1.id,
            data_source_id=source.id,
            file_format="csv",
            status="queued",
        )
        deletion_req = DataDeletionRequest(
            confirmation_code=f"del_{suffix}",
            ig_user_id_hash="a" * 64,
            status="pending",
        )
        db.add_all([role_creator, role_admin, role_brand, ver_tok, social, job, deletion_req])
        await db.flush()

        token = OAuthToken(
            social_account_id=social.id,
            encrypted_access_token="gAAAAAB_ciphertext_only",
            encryption_key_version="v1",
            token_type="bearer",
        )
        db.add(token)
        await db.commit()
        (
            user_1_id,
            user_2_id,
            user_3_id,
            source_id,
            job_id,
            social_id,
            token_id,
            del_id,
            ver_tok_id,
        ) = (
            user_1.id,
            user_2.id,
            user_3.id,
            source.id,
            job.id,
            social.id,
            token.id,
            deletion_req.id,
            ver_tok.id,
        )

    # Case-insensitive duplicate email fails IntegrityError
    async with session_factory() as db:
        db.add(
            User(
                email=owner_email.upper(),
                auth_provider="email",
                password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            )
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    # Instagram-only auth_provider and missing credential anchor must fail check constraints
    async with session_factory() as db:
        db.add(
            User(
                email=f"ig-{suffix}@example.com",
                auth_provider="instagram",
                password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            )
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    async with session_factory() as db:
        db.add(User(email=f"noanchor-{suffix}@example.com", auth_provider="email"))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    # Legacy 'user' role and second Super Admin fail IntegrityError
    async with session_factory() as db:
        db.add(UserRole(user_id=user_3_id, role="user"))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    async with session_factory() as db:
        db.add(UserRole(user_id=user_2_id, role="admin"))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    # Duplicate (platform, ig_user_id) must fail IntegrityError
    async with session_factory() as db:
        db.add(
            SocialAccount(
                owner_user_id=user_2_id,
                platform="instagram",
                ig_user_id=ig_id,
                username="dup_user",
            )
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    # ON DELETE RESTRICT prevents deleting referenced DataSource
    async with session_factory() as db:
        src = await db.get(DataSource, source_id)
        assert src is not None
        await db.delete(src)
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    # ON DELETE CASCADE removes roles, verification tokens, social_accounts, oauth_tokens & jobs
    async with session_factory() as db:
        for uid in (user_1_id, user_2_id, user_3_id):
            usr = await db.get(User, uid)
            if usr is not None:
                await db.delete(usr)
        await db.commit()

    async with session_factory() as db:
        assert await db.get(DataImportJob, job_id) is None
        assert await db.get(SocialAccount, social_id) is None
        assert await db.get(OAuthToken, token_id) is None
        assert await db.get(UserVerificationToken, ver_tok_id) is None
        for row_obj in (
            await db.get(DataSource, source_id),
            await db.get(DataDeletionRequest, del_id),
        ):
            if row_obj is not None:
                await db.delete(row_obj)
        await db.commit()


async def test_session_persistence_rotation_reuse_detection_and_revocation(
    pg_engine: AsyncEngine,
) -> None:
    """Verify hashed refresh tokens, rotation, family reuse revocation, bulk logout & active UX."""
    session_factory = async_sessionmaker(pg_engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as db:
        user = User(
            email=f"sess-{uuid.uuid4().hex[:8]}@example.com",
            auth_provider="email",
            password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
            is_email_verified=True,
        )
        db.add(user)
        await db.flush()

        svc = SessionService(db)
        issued_1 = await svc.create_session(user.id)

        row_1 = await db.get(UserSession, issued_1.session_id)
        assert row_1 is not None
        # Plaintext token must never be stored
        assert row_1.refresh_token_hash != issued_1.raw_refresh_token
        assert len(row_1.refresh_token_hash) == 64

        # Rotate session 1 -> session 2
        rotated_uid, issued_2 = await svc.rotate_session(issued_1.raw_refresh_token)
        assert rotated_uid == user.id
        assert issued_2.token_family_id == issued_1.token_family_id
        assert issued_2.raw_refresh_token != issued_1.raw_refresh_token

        await db.refresh(row_1)
        assert row_1.revoked_reason == "rotated"
        assert row_1.replaced_by_session_id == issued_2.session_id

        # Reuse attack: re-presenting issued_1 must revoke issued_2 too!
        with pytest.raises(AppException) as exc_info:
            await svc.rotate_session(issued_1.raw_refresh_token)
        assert exc_info.value.code == "SESSION_REUSE_DETECTED"
        assert exc_info.value.status_code == 401

        row_2 = await db.get(UserSession, issued_2.session_id)
        assert row_2 is not None
        assert row_2.revoked_at is not None
        assert row_2.revoked_reason == "reuse_detected"

        # Fresh sessions + single revoke + bulk logout_all
        issued_3 = await svc.create_session(user.id)
        issued_4 = await svc.create_session(user.id)
        assert await svc.revoke_session(issued_3.raw_refresh_token, reason="logout") is True
        assert await svc.revoke_all_user_sessions(user.id, reason="logout_all") == 1

        # Disabled user cannot mint or rotate sessions
        issued_5 = await svc.create_session(user.id)
        user.is_active = False
        await db.flush()
        with pytest.raises(AppException) as dis_create:
            await svc.create_session(user.id)
        assert dis_create.value.code == "ACCOUNT_UNAVAILABLE"

        with pytest.raises(AppException) as dis_rot:
            await svc.rotate_session(issued_5.raw_refresh_token)
        assert dis_rot.value.code == "ACCOUNT_UNAVAILABLE"
        await db.commit()

        assert issued_4.session_id != issued_5.session_id
        row_3 = await db.get(UserSession, issued_3.session_id)
        assert row_3 is not None and row_3.revoked_reason == "logout"

        # Clean up test user
        await db.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": user.id})
        await db.commit()
