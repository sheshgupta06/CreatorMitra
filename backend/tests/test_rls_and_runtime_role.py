"""PostgreSQL RLS tenant isolation, runtime role boundaries, and pre-auth helper tests."""

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.exceptions import AppException
from app.core.security import hash_refresh_token, verify_active_user_in_db
from app.database.session import (
    create_engine_from_settings,
    open_tenant_transaction,
    set_deletion_code_context,
)
from app.models.core import (
    DataDeletionRequest,
    DataImportJob,
    DataSource,
    InstagramBusinessConnection,
    OAuthToken,
    SocialAccount,
    User,
    UserRole,
    UserSession,
)
from app.modules.auth.session_service import SessionService
from tests.conftest import build_isolated_settings
from tests.test_database_integration import build_isolated_alembic_env, get_isolated_test_db_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
LOCAL_APP_ROLE_PW = "local_test_app_pw"


def build_local_runtime_url(admin_test_url: str) -> str:
    """Derive `creatormitra_app` DSN on the same isolated local test database."""
    parts = urlsplit(admin_test_url)
    host = parts.hostname or "localhost"
    port = parts.port or 5432
    netloc = f"creatormitra_app:{LOCAL_APP_ROLE_PW}@{host}:{port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


@pytest.fixture
async def rls_engines() -> AsyncGenerator[tuple[AsyncEngine, AsyncEngine], None]:
    """Ensure local `creatormitra_app` role exists, run `0003`, yield (admin, runtime) engines."""
    admin_url = get_isolated_test_db_url()
    ssl_mode = (
        "require"
        if os.environ.get("TEST_DATABASE_SSL_MODE", "disable") == "require"
        else "disable"
    )
    admin_eng = create_engine_from_settings(
        build_isolated_settings(app_env="test", database_url=admin_url, database_ssl_mode=ssl_mode)
    )

    async with admin_eng.connect() as conn:
        async with conn.begin():
            await conn.execute(
                text(
                    f"""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app'
                        ) THEN
                            CREATE ROLE creatormitra_app WITH
                                LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
                                PASSWORD '{LOCAL_APP_ROLE_PW}';
                        ELSE
                            ALTER ROLE creatormitra_app WITH
                                LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
                                PASSWORD '{LOCAL_APP_ROLE_PW}';
                        END IF;
                    END $$;
                    """
                )
            )

    env = build_isolated_alembic_env(admin_url)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    runtime_url = build_local_runtime_url(admin_url)
    runtime_eng = create_engine_from_settings(
        build_isolated_settings(
            app_env="test",
            database_url=runtime_url,
            database_ssl_mode=ssl_mode,
        )
    )
    try:
        yield admin_eng, runtime_eng
    finally:
        await runtime_eng.dispose()
        await admin_eng.dispose()


async def test_runtime_role_attributes_and_ddl_alembic_denial(
    rls_engines: tuple[AsyncEngine, AsyncEngine],
) -> None:
    """Verify `creatormitra_app` has NOBYPASSRLS, zero DDL, and zero `alembic_version` access."""
    _admin_eng, runtime_eng = rls_engines

    async with runtime_eng.connect() as conn:
        attrs = (
            await conn.execute(
                text(
                    "SELECT current_user, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls "
                    "FROM pg_roles WHERE rolname = current_user"
                )
            )
        ).one()
        assert attrs[0] == "creatormitra_app"
        assert attrs[1] is False  # NOSUPERUSER
        assert attrs[2] is False  # NOCREATEDB
        assert attrs[3] is False  # NOCREATEROLE
        assert attrs[4] is False  # NOBYPASSRLS
        await conn.rollback()

        with pytest.raises(ProgrammingError):
            await conn.execute(text("SELECT version_num FROM public.alembic_version"))
        await conn.rollback()

        with pytest.raises(ProgrammingError):
            await conn.execute(text("CREATE TABLE public.should_fail_ddl (id INT)"))
        await conn.rollback()

        with pytest.raises(ProgrammingError):
            await conn.execute(
                text(
                    "INSERT INTO public.user_roles (id, user_id, role, assigned_at) "
                    "VALUES (gen_random_uuid(), gen_random_uuid(), 'admin', now())"
                )
            )
        await conn.rollback()


async def test_rls_two_user_isolation_and_pool_reset(
    rls_engines: tuple[AsyncEngine, AsyncEngine],
) -> None:
    """Verify unauthenticated deny, strict two-user RLS isolation, and zero pool leakage."""
    admin_eng, runtime_eng = rls_engines
    admin_sf = async_sessionmaker(admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_sf = async_sessionmaker(runtime_eng, class_=AsyncSession, expire_on_commit=False)

    suffix = uuid.uuid4().hex[:8]
    email_a = f"rls_email_{suffix}@example.com"
    google_email_b = f"rls_google_{suffix}@gmail.com"
    google_sub_b = f"google-sub-{suffix}"
    ig_a = f"178414a{suffix}"

    # Provision two verified platform users via SECURITY DEFINER helpers as creatormitra_app
    async with runtime_sf() as rt_db:
        async with rt_db.begin():
            res_a = (
                await rt_db.execute(
                    text(
                        "SELECT out_user_id, out_email, out_role FROM "
                        "public.register_email_user(:email, :pw_hash, :display_name)"
                    ),
                    {
                        "email": email_a,
                        "pw_hash": "$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        "display_name": f"Creator A {suffix}",
                    },
                )
            ).one()
            res_b = (
                await rt_db.execute(
                    text(
                        "SELECT out_status, out_user_id, out_role FROM "
                        "public.authenticate_or_provision_google_user("
                        ":sub, :email, TRUE, :display_name)"
                    ),
                    {
                        "sub": google_sub_b,
                        "email": google_email_b,
                        "display_name": f"Creator B {suffix}",
                    },
                )
            ).one()
            user_a_id, _email_out_a, role_a = res_a
            status_b, user_b_id, role_b = res_b
            assert role_a == "creator"
            assert role_b == "creator"
            assert status_b == "provisioned"

    # Connect Instagram post-login for User A under tenant RLS context
    async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
        connection_a = InstagramBusinessConnection(
            owner_user_id=user_a_id,
            client_business_id=f"business-a-{suffix}",
            config_id="test-config",
            encrypted_access_token="test-ciphertext-a",
            encryption_key_version="v1",
            token_type="bearer",
            connection_status="connected",
        )
        db_a.add(connection_a)
        await db_a.flush()
        sa_a = SocialAccount(
            owner_user_id=user_a_id,
            business_connection_id=connection_a.id,
            platform="instagram",
            ig_user_id=ig_a,
            username=f"user_a_{suffix}",
            account_type="creator",
            connection_status="connected",
            granted_scopes=["instagram_business_basic"],
        )
        db_a.add(sa_a)
        await db_a.flush()
        db_a.add(
            OAuthToken(
                social_account_id=sa_a.id,
                encrypted_access_token="gAAAAAB_token_a",
                encryption_key_version="v1",
                token_type="bearer",
                expires_at=datetime.now(UTC) + timedelta(days=60),
            )
        )

    # Connect Instagram post-login for User B under tenant RLS context
    ig_b = f"178414b{suffix}"
    async with open_tenant_transaction(runtime_sf, user_b_id) as db_b:
        connection_b = InstagramBusinessConnection(
            owner_user_id=user_b_id,
            client_business_id=f"business-b-{suffix}",
            config_id="test-config",
            encrypted_access_token="test-ciphertext-b",
            encryption_key_version="v1",
            token_type="bearer",
            connection_status="connected",
        )
        db_b.add(connection_b)
        await db_b.flush()
        sa_b = SocialAccount(
            owner_user_id=user_b_id,
            business_connection_id=connection_b.id,
            platform="instagram",
            ig_user_id=ig_b,
            username=f"user_b_{suffix}",
            account_type="business",
            connection_status="connected",
            granted_scopes=["instagram_business_basic"],
        )
        db_b.add(sa_b)
        await db_b.flush()
        db_b.add(
            OAuthToken(
                social_account_id=sa_b.id,
                encrypted_access_token="gAAAAAB_token_b",
                encryption_key_version="v1",
                token_type="bearer",
                expires_at=datetime.now(UTC) + timedelta(days=60),
            )
        )

    async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
        visible_businesses_a = (
            await db_a.execute(select(InstagramBusinessConnection.client_business_id))
        ).scalars().all()
        assert visible_businesses_a == [f"business-a-{suffix}"]
    async with open_tenant_transaction(runtime_sf, user_b_id) as db_b:
        visible_businesses_b = (
            await db_b.execute(select(InstagramBusinessConnection.client_business_id))
        ).scalars().all()
        assert visible_businesses_b == [f"business-b-{suffix}"]

    # Seed verified DataSource + User A DataImportJob + DataDeletionRequest
    src_id = uuid.uuid4()
    job_a_id = uuid.uuid4()
    del_code_a = f"del_a_{suffix}"
    del_code_b = f"del_b_{suffix}"

    async with admin_sf() as ad_db:
        async with ad_db.begin():
            ad_db.add(
                DataSource(
                    id=src_id,
                    name="Verified RLS Test Source",
                    source_type="user_upload",
                    license_reference="user_authorized_export",
                    audit_status="verified",
                )
            )
            ad_db.add(
                DataImportJob(
                    id=job_a_id,
                    owner_user_id=user_a_id,
                    data_source_id=src_id,
                    file_format="csv",
                    status="queued",
                )
            )
            ad_db.add_all(
                [
                    DataDeletionRequest(
                        confirmation_code=del_code_a,
                        ig_user_id_hash="a" * 64,
                        status="completed",
                    ),
                    DataDeletionRequest(
                        confirmation_code=del_code_b,
                        ig_user_id_hash="b" * 64,
                        status="pending",
                    ),
                ]
            )

    try:
        # 1. Unauthenticated runtime context (no app.current_user_id) sees 0 protected rows
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                assert (await rt_db.execute(select(func.count(User.id)))).scalar() == 0
                assert (await rt_db.execute(select(func.count(SocialAccount.id)))).scalar() == 0
                assert (await rt_db.execute(select(func.count(OAuthToken.id)))).scalar() == 0
                assert (await rt_db.execute(select(func.count(DataImportJob.id)))).scalar() == 0

        # 2. User A sees ONLY User A's records
        async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
            users_a = (await db_a.execute(select(User.id))).scalars().all()
            assert users_a == [user_a_id]
            jobs_a = (await db_a.execute(select(DataImportJob.id))).scalars().all()
            assert jobs_a == [job_a_id]
            tokens_a = (
                await db_a.execute(select(OAuthToken.encrypted_access_token))
            ).scalars().all()
            assert tokens_a == ["gAAAAAB_token_a"]

        # 3. User B sees 0 of User A's records and cannot forge owner_user_id on INSERT
        async with open_tenant_transaction(runtime_sf, user_b_id) as db_b:
            users_b = (await db_b.execute(select(User.id))).scalars().all()
            assert users_b == [user_b_id]
            assert (await db_b.execute(select(DataImportJob.id))).scalars().all() == []
            assert await db_b.get(DataImportJob, job_a_id) is None

            tokens_b = (
                await db_b.execute(select(OAuthToken.encrypted_access_token))
            ).scalars().all()
            assert tokens_b == ["gAAAAAB_token_b"]

            db_b.add(
                DataImportJob(
                    owner_user_id=user_a_id,
                    data_source_id=src_id,
                    file_format="csv",
                    status="queued",
                )
            )
            with pytest.raises(ProgrammingError):
                await db_b.flush()

        # 4. Pool reset guarantee: TX1 sets User A, rolls back; TX2 on same conn sees 0 rows
        async with runtime_eng.connect() as conn:
            async with conn.begin() as tx1:
                await conn.execute(
                    text("SELECT set_config('app.current_user_id', :uid, true)"),
                    {"uid": str(user_a_id)},
                )
                assert (await conn.execute(text("SELECT COUNT(*) FROM public.users"))).scalar() == 1
                await tx1.rollback()

            async with conn.begin():
                setting_after = (
                    await conn.execute(text("SELECT current_setting('app.current_user_id', true)"))
                ).scalar()
                assert setting_after == ""
                assert (await conn.execute(text("SELECT COUNT(*) FROM public.users"))).scalar() == 0

        # 5. Pre-auth rotate_refresh_session_by_hash + handle_meta_deauthorize as creatormitra_app
        async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
            svc = SessionService(db_a)
            sess_1 = await svc.create_session(user_a_id)
            raw_1 = sess_1.raw_refresh_token

        # Rotation without app.current_user_id set
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                svc_pre = SessionService(rt_db)
                uid_rot, role_rot, sess_2 = await svc_pre.rotate_session_preauth(raw_1)
                assert uid_rot == user_a_id
                assert role_rot == "creator"
                assert sess_2.token_family_id == sess_1.token_family_id

                # Replay triggers reuse_detected without leaking user_id
                with pytest.raises(AppException) as exc_reuse:
                    await svc_pre.rotate_session_preauth(raw_1)
                assert exc_reuse.value.code == "SESSION_REUSE_DETECTED"

        # SEC-04: Deauthorize webhook revokes ONLY social_accounts & oauth_tokens;
        # CreatorMitra platform user_sessions MUST stay active!
        async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
            sess_3 = await SessionService(db_a).create_session(user_a_id)
            assert hash_refresh_token(sess_3.raw_refresh_token)

        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                deauth_ok = (
                    await rt_db.execute(
                        text("SELECT public.handle_meta_deauthorize(:ig)"),
                        {"ig": ig_a},
                    )
                ).scalar()
                assert deauth_ok is True

        async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
            sa = (
                await db_a.execute(select(SocialAccount).where(SocialAccount.ig_user_id == ig_a))
            ).scalar_one()
            assert sa.connection_status == "revoked"
            tok = (
                await db_a.execute(select(OAuthToken).where(OAuthToken.social_account_id == sa.id))
            ).scalar_one()
            assert tok.revoked_at is not None
            sess_row = await db_a.get(UserSession, sess_3.session_id)
            assert sess_row is not None
            assert sess_row.revoked_at is None
            assert sess_row.revoked_reason is None

        # 6. SECURITY INVOKER RLS on data_deletion_requests + DELETE denial
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                await set_deletion_code_context(rt_db, del_code_a)
                codes = (
                    await rt_db.execute(select(DataDeletionRequest.confirmation_code))
                ).scalars().all()
                assert codes == [del_code_a]

                with pytest.raises(ProgrammingError):
                    await rt_db.execute(text("DELETE FROM public.data_deletion_requests"))

        # 6b. creatormitra_app has zero direct table privileges on user_verification_tokens
        async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
            with pytest.raises(ProgrammingError):
                async with db_a.begin_nested():
                    await db_a.execute(
                        text("SELECT COUNT(*) FROM public.user_verification_tokens")
                    )

        # 7. Returning Google login cannot elevate User B & single-admin index blocks duplicates
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                ret_b = (
                    await rt_db.execute(
                        text(
                            "SELECT out_status, out_user_id, out_role FROM "
                            "public.authenticate_or_provision_google_user("
                            ":sub, :email, TRUE, :display_name)"
                        ),
                        {
                            "sub": google_sub_b,
                            "email": google_email_b,
                            "display_name": f"Updated B {suffix}",
                        },
                    )
                ).one()
                assert ret_b.out_status == "authenticated"
                assert ret_b.out_user_id == user_b_id
                assert ret_b.out_role == "creator"

        # Verify single Super Admin uniqueness at DB level via owner connection
        admin_1_id = uuid.uuid4()
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                ad_db.add(
                    User(
                        id=admin_1_id,
                        email=f"owner_admin_{suffix}@example.com",
                        auth_provider="email",
                        password_hash="$argon2id$v=19$m=65536,t=3,p=1$c2FsdA$aGFzaA",
                        is_email_verified=True,
                    )
                )
                await ad_db.flush()
                ad_db.add(UserRole(user_id=admin_1_id, role="admin"))

        async with admin_sf() as ad_db:
            async with ad_db.begin():
                with pytest.raises(IntegrityError):
                    ad_db.add(UserRole(user_id=user_b_id, role="admin"))
                    await ad_db.flush()
    finally:
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                cleanup_ids = [user_a_id, user_b_id]
                if "admin_1_id" in locals():
                    cleanup_ids.append(admin_1_id)
                for uid in cleanup_ids:
                    usr = await ad_db.get(User, uid)
                    if usr is not None:
                        await ad_db.delete(usr)
                await ad_db.flush()
                src = await ad_db.get(DataSource, src_id)
                if src is not None:
                    await ad_db.delete(src)
                for code in (del_code_a, del_code_b):
                    dr = (
                        await ad_db.execute(
                            select(DataDeletionRequest).where(
                                DataDeletionRequest.confirmation_code == code
                            )
                        )
                    ).scalar_one_or_none()
                    if dr is not None:
                        await ad_db.delete(dr)


async def test_rls_cross_tenant_writes_datasource_and_disabled_provisioning(
    rls_engines: tuple[AsyncEngine, AsyncEngine],
) -> None:
    """Verify cross-tenant write denial, DataSource ACLs, and disabled provisioning."""
    admin_eng, runtime_eng = rls_engines
    admin_sf = async_sessionmaker(admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_sf = async_sessionmaker(runtime_eng, class_=AsyncSession, expire_on_commit=False)

    suffix = uuid.uuid4().hex[:8]
    sub_a = f"google-rls-a-{suffix}"
    sub_b = f"google-rls-b-{suffix}"
    email_a = f"rls_a_{suffix}@gmail.com"
    email_b = f"rls_b_{suffix}@gmail.com"
    ig_a = f"178415a{suffix}"
    exp = datetime.now(UTC) + timedelta(days=60)

    async with runtime_sf() as rt_db:
        async with rt_db.begin():
            user_a_id = (
                await rt_db.execute(
                    text(
                        "SELECT out_user_id FROM public.authenticate_or_provision_google_user("
                        ":sub, :email, TRUE, :dn)"
                    ),
                    {"sub": sub_a, "email": email_a, "dn": f"RLS A {suffix}"},
                )
            ).scalar_one()
            user_b_id = (
                await rt_db.execute(
                    text(
                        "SELECT out_user_id FROM public.authenticate_or_provision_google_user("
                        ":sub, :email, TRUE, :dn)"
                    ),
                    {"sub": sub_b, "email": email_b, "dn": f"RLS B {suffix}"},
                )
            ).scalar_one()

    async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
        sa_a = SocialAccount(
            owner_user_id=user_a_id,
            platform="instagram",
            ig_user_id=ig_a,
            username=f"rls_a_{suffix}",
            account_type="creator",
            connection_status="connected",
            granted_scopes=["instagram_business_basic"],
        )
        db_a.add(sa_a)
        await db_a.flush()
        db_a.add(
            OAuthToken(
                social_account_id=sa_a.id,
                encrypted_access_token="gAAAA_a",
                encryption_key_version="v1",
                token_type="bearer",
                expires_at=exp,
            )
        )

    verified_src_id = uuid.uuid4()
    pending_src_id = uuid.uuid4()
    job_a_id = uuid.uuid4()

    async with admin_sf() as ad_db:
        async with ad_db.begin():
            ad_db.add_all(
                [
                    DataSource(
                        id=verified_src_id,
                        name=f"Verified Source {suffix}",
                        source_type="user_upload",
                        license_reference="user_authorized_export",
                        audit_status="verified",
                    ),
                    DataSource(
                        id=pending_src_id,
                        name=f"Pending Source {suffix}",
                        source_type="user_upload",
                        license_reference="pending_review",
                        audit_status="pending",
                    ),
                ]
            )
            await ad_db.flush()
            ad_db.add(
                DataImportJob(
                    id=job_a_id,
                    owner_user_id=user_a_id,
                    data_source_id=verified_src_id,
                    file_format="csv",
                    status="queued",
                )
            )

    try:
        async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
            sess_a = await SessionService(db_a).create_session(user_a_id)
            sa_a_id = (
                await db_a.execute(
                    select(SocialAccount.id).where(SocialAccount.owner_user_id == user_a_id)
                )
            ).scalar_one()

        # User B attempts cross-tenant UPDATE and DELETE across all tenant-scoped tables
        async with open_tenant_transaction(runtime_sf, user_b_id) as db_b:
            _, db_role_b = await verify_active_user_in_db(db_b, user_b_id)
            assert db_role_b == "creator"

            upd_user = await db_b.execute(
                update(User).where(User.id == user_a_id).values(is_active=False)
            )
            upd_sess = await db_b.execute(
                update(UserSession)
                .where(UserSession.id == sess_a.session_id)
                .values(revoked_reason="hijacked")
            )
            upd_sa = await db_b.execute(
                update(SocialAccount)
                .where(SocialAccount.id == sa_a_id)
                .values(username="hijacked")
            )
            upd_tok = await db_b.execute(
                update(OAuthToken)
                .where(OAuthToken.social_account_id == sa_a_id)
                .values(encrypted_access_token="hijacked")
            )
            upd_job = await db_b.execute(
                update(DataImportJob)
                .where(DataImportJob.id == job_a_id)
                .values(status="failed")
            )
            assert (
                upd_user.rowcount,  # type: ignore[attr-defined]
                upd_sess.rowcount,  # type: ignore[attr-defined]
                upd_sa.rowcount,  # type: ignore[attr-defined]
                upd_tok.rowcount,  # type: ignore[attr-defined]
                upd_job.rowcount,  # type: ignore[attr-defined]
            ) == (0, 0, 0, 0, 0)

            del_sess = await db_b.execute(
                delete(UserSession).where(UserSession.id == sess_a.session_id)
            )
            del_user = await db_b.execute(delete(User).where(User.id == user_a_id))
            del_sa = await db_b.execute(delete(SocialAccount).where(SocialAccount.id == sa_a_id))
            del_tok = await db_b.execute(
                delete(OAuthToken).where(OAuthToken.social_account_id == sa_a_id)
            )
            del_job = await db_b.execute(
                delete(DataImportJob).where(DataImportJob.id == job_a_id)
            )
            assert (
                del_sess.rowcount,  # type: ignore[attr-defined]
                del_user.rowcount,  # type: ignore[attr-defined]
                del_sa.rowcount,  # type: ignore[attr-defined]
                del_tok.rowcount,  # type: ignore[attr-defined]
                del_job.rowcount,  # type: ignore[attr-defined]
            ) == (0, 0, 0, 0, 0)

        # User A records remain intact, and DataSource allows verified SELECT only
        async with open_tenant_transaction(runtime_sf, user_a_id) as db_a:
            usr_a_row = await db_a.get(User, user_a_id)
            assert usr_a_row is not None and usr_a_row.is_active is True
            sa_row = await db_a.get(SocialAccount, sa_a_id)
            assert sa_row is not None and sa_row.username == f"rls_a_{suffix}"
            sess_row = await db_a.get(UserSession, sess_a.session_id)
            assert sess_row is not None and sess_row.revoked_reason is None
            job_row = await db_a.get(DataImportJob, job_a_id)
            assert job_row is not None and job_row.status == "queued"

            visible_sources = (
                await db_a.execute(
                    select(DataSource.id).where(
                        DataSource.id.in_([verified_src_id, pending_src_id])
                    )
                )
            ).scalars().all()
            assert visible_sources == [verified_src_id]

            for stmt in (
                text(
                    "INSERT INTO public.data_sources "
                    "(id, name, source_type, license_reference, audit_status, "
                    "created_at, updated_at) "
                    "VALUES (gen_random_uuid(), 'x', 'user_upload', "
                    "'commercial', 'verified', now(), now())"
                ),
                text("UPDATE public.data_sources SET name = 'x' WHERE id = :id").bindparams(
                    id=verified_src_id
                ),
                text("DELETE FROM public.data_sources WHERE id = :id").bindparams(
                    id=verified_src_id
                ),
            ):
                with pytest.raises(ProgrammingError):
                    async with db_a.begin_nested():
                        await db_a.execute(stmt)

        # Disabled user cannot authenticate via authenticate_or_provision_google_user
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                usr_a = await ad_db.get(User, user_a_id)
                assert usr_a is not None
                usr_a.is_active = False

        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                res_disabled = (
                    await rt_db.execute(
                        text(
                            "SELECT out_status FROM public.authenticate_or_provision_google_user("
                            ":sub, :email, TRUE, :dn)"
                        ),
                        {"sub": sub_a, "email": email_a, "dn": f"RLS A {suffix}"},
                    )
                ).scalar_one()
                assert res_disabled == "account_unavailable"

        # Soft-deleted user cannot authenticate via authenticate_or_provision_google_user
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                usr_a = await ad_db.get(User, user_a_id)
                assert usr_a is not None
                usr_a.is_active = True
                usr_a.deleted_at = datetime.now(UTC)

        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                res_deleted = (
                    await rt_db.execute(
                        text(
                            "SELECT out_status FROM public.authenticate_or_provision_google_user("
                            ":sub, :email, TRUE, :dn)"
                        ),
                        {"sub": sub_a, "email": email_a, "dn": f"RLS A {suffix}"},
                    )
                ).scalar_one()
                assert res_deleted == "account_unavailable"
    finally:
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                for uid in (user_a_id, user_b_id):
                    usr = await ad_db.get(User, uid)
                    if usr is not None:
                        await ad_db.delete(usr)
                await ad_db.flush()
                for sid in (verified_src_id, pending_src_id):
                    src = await ad_db.get(DataSource, sid)
                    if src is not None:
                        await ad_db.delete(src)
