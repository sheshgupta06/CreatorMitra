"""Instagram-exclusive auth schema, single Super Admin guard, RLS policies & runtime grants.

Revision ID: 0003_instagram_auth_foundation
Revises: 0002_core_auth_and_ingestion
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_instagram_auth_foundation"
down_revision: str | Sequence[str] | None = "0002_core_auth_and_ingestion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Align users/user_roles for Instagram-only auth, create OAuth tables, enable RLS & grants."""
    # 1. Align public.users for Instagram-exclusive auth (AD-011; Stage A verified 0 existing rows)
    op.drop_constraint(op.f("ck_users_valid_auth_provider"), "users", type_="check")
    op.drop_constraint(op.f("uq_users_email"), "users", type_="unique")
    op.drop_constraint(op.f("uq_users_google_sub"), "users", type_="unique")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "google_sub")
    op.drop_column("users", "is_email_verified")
    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=True)
    op.create_check_constraint(
        op.f("ck_users_valid_auth_provider"),
        "users",
        "auth_provider = 'instagram'",
    )
    op.create_index(
        "ix_users_email_non_null",
        "users",
        ["email"],
        unique=True,
        postgresql_where=sa.text("email IS NOT NULL"),
    )

    # 2. Align public.user_roles to ('user', 'admin') and enforce single Super Admin (AD-015)
    op.drop_constraint(op.f("ck_user_roles_valid_role"), "user_roles", type_="check")
    op.execute(sa.text("UPDATE public.user_roles SET role = 'user' WHERE role = 'creator'"))
    op.create_check_constraint(
        op.f("ck_user_roles_valid_role"),
        "user_roles",
        "role IN ('user', 'admin')",
    )
    op.create_index(
        "uq_user_roles_single_admin",
        "user_roles",
        ["role"],
        unique=True,
        postgresql_where=sa.text("role = 'admin'"),
    )

    # 3. Create social_accounts
    op.create_table(
        "social_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("ig_user_id", sa.String(length=128), nullable=False),
        sa.Column("username", sa.String(length=128), nullable=False),
        sa.Column("account_type", sa.String(length=32), nullable=True),
        sa.Column("connection_status", sa.String(length=32), nullable=False),
        sa.Column("granted_scopes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "platform = 'instagram'",
            name=op.f("ck_social_accounts_valid_platform"),
        ),
        sa.CheckConstraint(
            "connection_status IN ('connected', 'expired', 'revoked', 'disconnected')",
            name=op.f("ck_social_accounts_valid_connection_status"),
        ),
        sa.CheckConstraint(
            "account_type IS NULL OR account_type IN "
            "('creator', 'business', 'MEDIA_CREATOR', 'BUSINESS')",
            name=op.f("ck_social_accounts_valid_account_type"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_social_accounts_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_social_accounts")),
        sa.UniqueConstraint(
            "platform",
            "ig_user_id",
            name="uq_social_accounts_platform_ig_user_id",
        ),
    )
    op.create_index(
        op.f("ix_social_accounts_owner_user_id"),
        "social_accounts",
        ["owner_user_id"],
        unique=False,
    )

    # 4. Create oauth_tokens (encrypted ciphertext vault only)
    op.create_table(
        "oauth_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("social_account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("encrypted_access_token", sa.Text(), nullable=False),
        sa.Column("encryption_key_version", sa.String(length=32), nullable=False),
        sa.Column("token_type", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["social_account_id"],
            ["social_accounts.id"],
            name=op.f("fk_oauth_tokens_social_account_id_social_accounts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_oauth_tokens")),
        sa.UniqueConstraint(
            "social_account_id",
            name=op.f("uq_oauth_tokens_social_account_id"),
        ),
    )

    # 5. Create data_deletion_requests (non-PII audit tracking; zero FK to users)
    op.create_table(
        "data_deletion_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("confirmation_code", sa.String(length=64), nullable=False),
        sa.Column("ig_user_id_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'completed', 'already_deleted')",
            name=op.f("ck_data_deletion_requests_valid_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_deletion_requests")),
        sa.UniqueConstraint(
            "confirmation_code",
            name=op.f("uq_data_deletion_requests_confirmation_code"),
        ),
    )

    # 6. Mandatory Stage 3B / REV-04 inline RLS enablement on all public application tables
    for tbl in (
        "alembic_version",
        "users",
        "user_roles",
        "user_sessions",
        "data_sources",
        "data_import_jobs",
        "social_accounts",
        "oauth_tokens",
        "data_deletion_requests",
    ):
        op.execute(sa.text(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY"))

    # Keep PUBLIC and Supabase Data API roles locked down (defensive revocations)
    for role_name in ("PUBLIC", "anon", "authenticated", "service_role", "authenticator"):
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF '{role_name}' = 'PUBLIC' OR EXISTS (
                        SELECT 1 FROM pg_roles WHERE rolname = '{role_name}'
                    ) THEN
                        REVOKE ALL ON TABLE
                            public.social_accounts,
                            public.oauth_tokens,
                            public.data_deletion_requests
                        FROM {role_name};
                    END IF;
                END $$;
                """
            )
        )

    # 7. Narrow pre-auth SECURITY DEFINER functions (only 3 approved helpers; NO deletion helper)
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.resolve_or_provision_instagram_user(
                p_ig_user_id TEXT,
                p_username TEXT,
                p_account_type TEXT,
                p_granted_scopes JSONB,
                p_encrypted_token TEXT,
                p_key_version TEXT,
                p_expires_at TIMESTAMPTZ,
                p_assign_admin_on_create BOOLEAN DEFAULT FALSE
            )
            RETURNS TABLE(out_user_id UUID, out_role VARCHAR(32), out_is_new_user BOOLEAN)
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_user_id UUID;
                v_social_id UUID;
                v_is_active BOOLEAN;
                v_deleted_at TIMESTAMPTZ;
                v_role VARCHAR(32);
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_ig_user_id IS NULL OR length(btrim(p_ig_user_id)) = 0 THEN
                    RAISE EXCEPTION 'INVALID_IG_USER_ID';
                END IF;
                IF p_username IS NULL OR length(btrim(p_username)) = 0 THEN
                    RAISE EXCEPTION 'INVALID_IG_USERNAME';
                END IF;
                IF p_account_type NOT IN ('creator', 'business', 'MEDIA_CREATOR', 'BUSINESS') THEN
                    RAISE EXCEPTION 'UNSUPPORTED_ACCOUNT_TYPE';
                END IF;
                IF p_encrypted_token IS NULL OR length(btrim(p_encrypted_token)) = 0 THEN
                    RAISE EXCEPTION 'INVALID_TOKEN_CIPHERTEXT';
                END IF;
                IF p_key_version IS NULL OR length(btrim(p_key_version)) = 0 THEN
                    RAISE EXCEPTION 'INVALID_KEY_VERSION';
                END IF;

                SELECT sa.id, sa.owner_user_id
                INTO v_social_id, v_user_id
                FROM public.social_accounts sa
                WHERE sa.platform = 'instagram'
                  AND sa.ig_user_id = p_ig_user_id
                FOR UPDATE;

                IF v_user_id IS NOT NULL THEN
                    SELECT u.is_active, u.deleted_at
                    INTO v_is_active, v_deleted_at
                    FROM public.users u
                    WHERE u.id = v_user_id
                    FOR UPDATE;

                    IF NOT COALESCE(v_is_active, FALSE) OR v_deleted_at IS NOT NULL THEN
                        RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE';
                    END IF;

                    SELECT ur.role INTO v_role
                    FROM public.user_roles ur
                    WHERE ur.user_id = v_user_id
                    ORDER BY CASE WHEN ur.role = 'admin' THEN 0 ELSE 1 END
                    LIMIT 1;

                    UPDATE public.social_accounts
                    SET username = p_username,
                        account_type = p_account_type,
                        connection_status = 'connected',
                        granted_scopes = COALESCE(p_granted_scopes, '[]'::jsonb),
                        updated_at = v_now
                    WHERE id = v_social_id;

                    INSERT INTO public.oauth_tokens (
                        id, social_account_id, encrypted_access_token, encryption_key_version,
                        token_type, expires_at, revoked_at, created_at, updated_at
                    )
                    VALUES (
                        gen_random_uuid(), v_social_id, p_encrypted_token, p_key_version,
                        'bearer', p_expires_at, NULL, v_now, v_now
                    )
                    ON CONFLICT (social_account_id) DO UPDATE SET
                        encrypted_access_token = EXCLUDED.encrypted_access_token,
                        encryption_key_version = EXCLUDED.encryption_key_version,
                        expires_at = EXCLUDED.expires_at,
                        revoked_at = NULL,
                        updated_at = v_now;

                    RETURN QUERY SELECT v_user_id, COALESCE(v_role, 'user'::VARCHAR(32)), FALSE;
                    RETURN;
                END IF;

                v_user_id := gen_random_uuid();
                v_social_id := gen_random_uuid();
                v_role := CASE WHEN p_assign_admin_on_create THEN 'admin' ELSE 'user' END;

                INSERT INTO public.users (
                    id, email, auth_provider, is_active, deleted_at, created_at, updated_at
                )
                VALUES (v_user_id, NULL, 'instagram', TRUE, NULL, v_now, v_now);

                INSERT INTO public.user_roles (id, user_id, role, assigned_at)
                VALUES (gen_random_uuid(), v_user_id, v_role, v_now);

                INSERT INTO public.social_accounts (
                    id, owner_user_id, platform, ig_user_id, username, account_type,
                    connection_status, granted_scopes, last_synced_at, created_at, updated_at
                )
                VALUES (
                    v_social_id, v_user_id, 'instagram', p_ig_user_id, p_username, p_account_type,
                    'connected', COALESCE(p_granted_scopes, '[]'::jsonb), NULL, v_now, v_now
                );

                INSERT INTO public.oauth_tokens (
                    id, social_account_id, encrypted_access_token, encryption_key_version,
                    token_type, expires_at, revoked_at, created_at, updated_at
                )
                VALUES (
                    gen_random_uuid(), v_social_id, p_encrypted_token, p_key_version,
                    'bearer', p_expires_at, NULL, v_now, v_now
                );

                RETURN QUERY SELECT v_user_id, v_role, TRUE;
            END;
            $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.rotate_refresh_session_by_hash(
                p_token_hash TEXT,
                p_new_token_hash TEXT,
                p_new_expires_at TIMESTAMPTZ
            )
            RETURNS TABLE(
                out_status VARCHAR(32),
                out_user_id UUID,
                out_role VARCHAR(32),
                out_session_id UUID,
                out_token_family_id UUID,
                out_expires_at TIMESTAMPTZ
            )
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_sess public.user_sessions%ROWTYPE;
                v_is_active BOOLEAN;
                v_deleted_at TIMESTAMPTZ;
                v_role VARCHAR(32);
                v_new_id UUID;
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' THEN
                    RAISE EXCEPTION 'INVALID_TOKEN_HASH';
                END IF;
                IF p_new_token_hash IS NULL OR p_new_token_hash !~ '^[0-9a-f]{64}$' THEN
                    RAISE EXCEPTION 'INVALID_NEW_TOKEN_HASH';
                END IF;

                SELECT * INTO v_sess
                FROM public.user_sessions us
                WHERE us.refresh_token_hash = p_token_hash
                FOR UPDATE;

                IF NOT FOUND THEN
                    RETURN QUERY SELECT
                        'invalid_session'::VARCHAR(32),
                        NULL::UUID, NULL::VARCHAR(32), NULL::UUID, NULL::UUID, NULL::TIMESTAMPTZ;
                    RETURN;
                END IF;

                IF v_sess.revoked_at IS NOT NULL THEN
                    UPDATE public.user_sessions
                    SET revoked_at = v_now,
                        revoked_reason = 'reuse_detected',
                        updated_at = v_now
                    WHERE token_family_id = v_sess.token_family_id
                      AND revoked_at IS NULL;

                    RETURN QUERY SELECT
                        'reuse_detected'::VARCHAR(32),
                        NULL::UUID, NULL::VARCHAR(32), NULL::UUID, NULL::UUID, NULL::TIMESTAMPTZ;
                    RETURN;
                END IF;

                IF v_sess.expires_at <= v_now THEN
                    UPDATE public.user_sessions
                    SET revoked_at = v_now,
                        revoked_reason = 'expired',
                        updated_at = v_now
                    WHERE id = v_sess.id;

                    RETURN QUERY SELECT
                        'session_expired'::VARCHAR(32),
                        NULL::UUID, NULL::VARCHAR(32), NULL::UUID, NULL::UUID, NULL::TIMESTAMPTZ;
                    RETURN;
                END IF;

                SELECT u.is_active, u.deleted_at
                INTO v_is_active, v_deleted_at
                FROM public.users u
                WHERE u.id = v_sess.user_id;

                IF NOT COALESCE(v_is_active, FALSE) OR v_deleted_at IS NOT NULL THEN
                    UPDATE public.user_sessions
                    SET revoked_at = v_now,
                        revoked_reason = 'account_unavailable',
                        updated_at = v_now
                    WHERE token_family_id = v_sess.token_family_id
                      AND revoked_at IS NULL;

                    RETURN QUERY SELECT
                        'account_unavailable'::VARCHAR(32),
                        NULL::UUID, NULL::VARCHAR(32), NULL::UUID, NULL::UUID, NULL::TIMESTAMPTZ;
                    RETURN;
                END IF;

                SELECT ur.role INTO v_role
                FROM public.user_roles ur
                WHERE ur.user_id = v_sess.user_id
                ORDER BY CASE WHEN ur.role = 'admin' THEN 0 ELSE 1 END
                LIMIT 1;

                v_new_id := gen_random_uuid();
                INSERT INTO public.user_sessions (
                    id, user_id, token_family_id, refresh_token_hash, replaced_by_session_id,
                    expires_at, revoked_at, revoked_reason, created_at, updated_at
                )
                VALUES (
                    v_new_id, v_sess.user_id, v_sess.token_family_id, p_new_token_hash, NULL,
                    p_new_expires_at, NULL, NULL, v_now, v_now
                );

                UPDATE public.user_sessions
                SET revoked_at = v_now,
                    revoked_reason = 'rotated',
                    replaced_by_session_id = v_new_id,
                    updated_at = v_now
                WHERE id = v_sess.id;

                RETURN QUERY SELECT
                    'rotated'::VARCHAR(32),
                    v_sess.user_id,
                    COALESCE(v_role, 'user'::VARCHAR(32)),
                    v_new_id,
                    v_sess.token_family_id,
                    p_new_expires_at;
            END;
            $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.handle_meta_deauthorize(p_ig_user_id TEXT)
            RETURNS BOOLEAN
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_social_id UUID;
                v_user_id UUID;
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_ig_user_id IS NULL OR length(btrim(p_ig_user_id)) = 0 THEN
                    RAISE EXCEPTION 'INVALID_IG_USER_ID';
                END IF;

                SELECT sa.id, sa.owner_user_id
                INTO v_social_id, v_user_id
                FROM public.social_accounts sa
                WHERE sa.platform = 'instagram'
                  AND sa.ig_user_id = p_ig_user_id
                FOR UPDATE;

                IF v_social_id IS NULL THEN
                    RETURN FALSE;
                END IF;

                UPDATE public.social_accounts
                SET connection_status = 'revoked',
                    updated_at = v_now
                WHERE id = v_social_id;

                UPDATE public.oauth_tokens
                SET revoked_at = v_now,
                    updated_at = v_now
                WHERE social_account_id = v_social_id
                  AND revoked_at IS NULL;

                UPDATE public.user_sessions
                SET revoked_at = v_now,
                    revoked_reason = 'meta_deauthorize',
                    updated_at = v_now
                WHERE user_id = v_user_id
                  AND revoked_at IS NULL;

                RETURN TRUE;
            END;
            $$;
            """
        )
    )

    # Lockdown function ownership & execution strictly to creatormitra_app
    resolve_sig = (
        "public.resolve_or_provision_instagram_user"
        "(TEXT, TEXT, TEXT, JSONB, TEXT, TEXT, TIMESTAMPTZ, BOOLEAN)"
    )
    for sig in (
        resolve_sig,
        "public.rotate_refresh_session_by_hash(TEXT, TEXT, TIMESTAMPTZ)",
        "public.handle_meta_deauthorize(TEXT)",
    ):
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'postgres') THEN
                        ALTER FUNCTION {sig} OWNER TO postgres;
                    END IF;
                END $$;
                """
            )
        )
        op.execute(sa.text(f"REVOKE ALL ON FUNCTION {sig} FROM PUBLIC"))
        for r in ("anon", "authenticated", "service_role", "authenticator"):
            op.execute(
                sa.text(
                    f"""
                    DO $$
                    BEGIN
                        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{r}') THEN
                            REVOKE ALL ON FUNCTION {sig} FROM {r};
                        END IF;
                    END $$;
                    """
                )
            )

    # 8. Stage D & E: RLS Policies and Least-Privilege Grants for creatormitra_app
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                    REVOKE ALL ON SCHEMA public FROM creatormitra_app;
                    GRANT USAGE ON SCHEMA public TO creatormitra_app;

                    REVOKE ALL ON ALL TABLES IN SCHEMA public FROM creatormitra_app;
                    REVOKE ALL ON TABLE public.alembic_version FROM creatormitra_app;

                    GRANT SELECT, UPDATE, DELETE ON TABLE public.users TO creatormitra_app;
                    GRANT SELECT ON TABLE public.user_roles TO creatormitra_app;
                    GRANT SELECT, INSERT, UPDATE, DELETE
                        ON TABLE public.user_sessions TO creatormitra_app;
                    GRANT SELECT ON TABLE public.data_sources TO creatormitra_app;
                    GRANT SELECT, INSERT, UPDATE, DELETE
                        ON TABLE public.data_import_jobs TO creatormitra_app;
                    GRANT SELECT, INSERT, UPDATE, DELETE
                        ON TABLE public.social_accounts TO creatormitra_app;
                    GRANT SELECT, INSERT, UPDATE, DELETE
                        ON TABLE public.oauth_tokens TO creatormitra_app;
                    GRANT SELECT, INSERT, UPDATE
                        ON TABLE public.data_deletion_requests TO creatormitra_app;

                    GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO creatormitra_app;

                    GRANT EXECUTE ON FUNCTION
                        public.resolve_or_provision_instagram_user(
                            TEXT, TEXT, TEXT, JSONB, TEXT, TEXT, TIMESTAMPTZ, BOOLEAN
                        ),
                        public.rotate_refresh_session_by_hash(TEXT, TEXT, TIMESTAMPTZ),
                        public.handle_meta_deauthorize(TEXT)
                    TO creatormitra_app;
                END IF;
            END $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                    DROP POLICY IF EXISTS users_owner_select ON public.users;
                    DROP POLICY IF EXISTS users_owner_update ON public.users;
                    DROP POLICY IF EXISTS users_owner_delete ON public.users;
                    CREATE POLICY users_owner_select ON public.users
                        FOR SELECT TO creatormitra_app
                        USING (
                            id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                        );
                    CREATE POLICY users_owner_update ON public.users
                        FOR UPDATE TO creatormitra_app
                        USING (
                            id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                        )
                        WITH CHECK (
                            id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                        );
                    CREATE POLICY users_owner_delete ON public.users
                        FOR DELETE TO creatormitra_app
                        USING (
                            id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                        );

                    DROP POLICY IF EXISTS user_roles_owner_select ON public.user_roles;
                    CREATE POLICY user_roles_owner_select ON public.user_roles
                        FOR SELECT TO creatormitra_app
                        USING (
                            user_id = NULLIF(
                                current_setting('app.current_user_id', true), ''
                            )::uuid
                        );

                    DROP POLICY IF EXISTS user_sessions_owner_all ON public.user_sessions;
                    CREATE POLICY user_sessions_owner_all ON public.user_sessions
                        FOR ALL TO creatormitra_app
                        USING (
                            user_id = NULLIF(
                                current_setting('app.current_user_id', true), ''
                            )::uuid
                        )
                        WITH CHECK (
                            user_id = NULLIF(
                                current_setting('app.current_user_id', true), ''
                            )::uuid
                        );

                    DROP POLICY IF EXISTS data_import_jobs_owner_all ON public.data_import_jobs;
                    CREATE POLICY data_import_jobs_owner_all ON public.data_import_jobs
                        FOR ALL TO creatormitra_app
                        USING (
                            owner_user_id = NULLIF(
                                current_setting('app.current_user_id', true), ''
                            )::uuid
                        )
                        WITH CHECK (
                            owner_user_id = NULLIF(
                                current_setting('app.current_user_id', true), ''
                            )::uuid
                        );

                    DROP POLICY IF EXISTS data_sources_verified_read ON public.data_sources;
                    CREATE POLICY data_sources_verified_read ON public.data_sources
                        FOR SELECT TO creatormitra_app
                        USING (audit_status = 'verified');

                    DROP POLICY IF EXISTS social_accounts_owner_all ON public.social_accounts;
                    CREATE POLICY social_accounts_owner_all ON public.social_accounts
                        FOR ALL TO creatormitra_app
                        USING (
                            owner_user_id = NULLIF(
                                current_setting('app.current_user_id', true), ''
                            )::uuid
                        )
                        WITH CHECK (
                            owner_user_id = NULLIF(
                                current_setting('app.current_user_id', true), ''
                            )::uuid
                        );

                    DROP POLICY IF EXISTS oauth_tokens_owner_all ON public.oauth_tokens;
                    CREATE POLICY oauth_tokens_owner_all ON public.oauth_tokens
                        FOR ALL TO creatormitra_app
                        USING (
                            EXISTS (
                                SELECT 1 FROM public.social_accounts sa
                                WHERE sa.id = oauth_tokens.social_account_id
                                  AND sa.owner_user_id = NULLIF(
                                      current_setting('app.current_user_id', true), ''
                                  )::uuid
                            )
                        )
                        WITH CHECK (
                            EXISTS (
                                SELECT 1 FROM public.social_accounts sa
                                WHERE sa.id = oauth_tokens.social_account_id
                                  AND sa.owner_user_id = NULLIF(
                                      current_setting('app.current_user_id', true), ''
                                  )::uuid
                            )
                        );

                    DROP POLICY IF EXISTS data_deletion_requests_code_select
                        ON public.data_deletion_requests;
                    DROP POLICY IF EXISTS data_deletion_requests_insert
                        ON public.data_deletion_requests;
                    DROP POLICY IF EXISTS data_deletion_requests_code_update
                        ON public.data_deletion_requests;
                    CREATE POLICY data_deletion_requests_code_select
                        ON public.data_deletion_requests
                        FOR SELECT TO creatormitra_app
                        USING (
                            confirmation_code = NULLIF(
                                current_setting('app.deletion_confirmation_code', true), ''
                            )
                        );
                    CREATE POLICY data_deletion_requests_insert
                        ON public.data_deletion_requests
                        FOR INSERT TO creatormitra_app
                        WITH CHECK (status IN ('pending', 'completed', 'already_deleted'));
                    CREATE POLICY data_deletion_requests_code_update
                        ON public.data_deletion_requests
                        FOR UPDATE TO creatormitra_app
                        USING (
                            confirmation_code = NULLIF(
                                current_setting('app.deletion_confirmation_code', true), ''
                            )
                        )
                        WITH CHECK (status IN ('pending', 'completed', 'already_deleted'));
                END IF;
            END $$;
            """
        )
    )


def downgrade() -> None:
    """Revert 0003 objects/policies cleanly while keeping Stage 3B lockdown on 0002."""
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                    DROP POLICY IF EXISTS data_deletion_requests_code_update
                        ON public.data_deletion_requests;
                    DROP POLICY IF EXISTS data_deletion_requests_insert
                        ON public.data_deletion_requests;
                    DROP POLICY IF EXISTS data_deletion_requests_code_select
                        ON public.data_deletion_requests;
                    DROP POLICY IF EXISTS oauth_tokens_owner_all ON public.oauth_tokens;
                    DROP POLICY IF EXISTS social_accounts_owner_all ON public.social_accounts;
                    DROP POLICY IF EXISTS data_sources_verified_read ON public.data_sources;
                    DROP POLICY IF EXISTS data_import_jobs_owner_all ON public.data_import_jobs;
                    DROP POLICY IF EXISTS user_sessions_owner_all ON public.user_sessions;
                    DROP POLICY IF EXISTS user_roles_owner_select ON public.user_roles;
                    DROP POLICY IF EXISTS users_owner_delete ON public.users;
                    DROP POLICY IF EXISTS users_owner_update ON public.users;
                    DROP POLICY IF EXISTS users_owner_select ON public.users;

                    REVOKE ALL ON ALL TABLES IN SCHEMA public FROM creatormitra_app;
                END IF;
            END $$;
            """
        )
    )

    op.execute(sa.text("DROP FUNCTION IF EXISTS public.handle_meta_deauthorize(TEXT)"))
    op.execute(
        sa.text(
            "DROP FUNCTION IF EXISTS "
            "public.rotate_refresh_session_by_hash(TEXT, TEXT, TIMESTAMPTZ)"
        )
    )
    op.execute(
        sa.text(
            "DROP FUNCTION IF EXISTS public.resolve_or_provision_instagram_user("
            "TEXT, TEXT, TEXT, JSONB, TEXT, TEXT, TIMESTAMPTZ, BOOLEAN)"
        )
    )

    op.drop_table("data_deletion_requests")
    op.drop_table("oauth_tokens")
    op.drop_index(op.f("ix_social_accounts_owner_user_id"), table_name="social_accounts")
    op.drop_table("social_accounts")

    op.drop_index("uq_user_roles_single_admin", table_name="user_roles")
    op.drop_constraint(op.f("ck_user_roles_valid_role"), "user_roles", type_="check")
    op.execute(sa.text("UPDATE public.user_roles SET role = 'creator' WHERE role = 'user'"))
    op.create_check_constraint(
        op.f("ck_user_roles_valid_role"),
        "user_roles",
        "role IN ('creator', 'admin')",
    )

    op.drop_index("ix_users_email_non_null", table_name="users")
    op.drop_constraint(op.f("ck_users_valid_auth_provider"), "users", type_="check")
    op.add_column("users", sa.Column("password_hash", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("google_sub", sa.String(length=255), nullable=True))
    op.add_column(
        "users",
        sa.Column("is_email_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column("users", "is_email_verified", server_default=None)
    op.execute(
        sa.text(
            "UPDATE public.users SET email = CONCAT('restored-', id::text, '@placeholder.invalid') "
            "WHERE email IS NULL"
        )
    )
    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=False)
    op.create_unique_constraint(op.f("uq_users_email"), "users", ["email"])
    op.create_unique_constraint(op.f("uq_users_google_sub"), "users", ["google_sub"])
    op.execute(
        sa.text(
            "UPDATE public.users SET auth_provider = 'email' "
            "WHERE auth_provider = 'instagram'"
        )
    )
    op.create_check_constraint(
        op.f("ck_users_valid_auth_provider"),
        "users",
        "auth_provider IN ('email', 'google')",
    )
