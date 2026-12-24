"""Restore Blueprint platform auth, verification tokens, creator/brand/admin roles & RLS.

Revision ID: 0004_restore_platform_auth
Revises: 0003_instagram_auth_foundation
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_restore_platform_auth"
down_revision: str | Sequence[str] | None = "0003_instagram_auth_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Restore platform email/Google auth, verification tokens, and fixed Meta deauth."""
    # 0. Preflight guard: fail closed if legacy NULL-email or instagram-only user rows exist.
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM public.users
                    WHERE email IS NULL OR auth_provider = 'instagram'
                ) THEN
                    RAISE EXCEPTION
                        'PREFLIGHT_ABORT: NULL email or instagram-only user rows exist; '
                        'manual remediation required before Migration 0004.';
                END IF;
            END $$;
            """
        )
    )

    # 1. Alter public.users for separated CreatorMitra platform authentication (SEC-01..06)
    op.drop_index("ix_users_email_non_null", table_name="users")
    op.drop_constraint(op.f("ck_users_valid_auth_provider"), "users", type_="check")

    op.add_column("users", sa.Column("password_hash", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("google_sub", sa.String(length=255), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "is_email_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column("users", "is_email_verified", server_default=None)
    op.add_column(
        "users",
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("users", sa.Column("display_name", sa.String(length=255), nullable=True))

    op.execute(sa.text("UPDATE public.users SET email = lower(btrim(email))"))
    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=False)
    op.alter_column(
        "users",
        "auth_provider",
        existing_type=sa.String(length=32),
        server_default=sa.text("'email'"),
    )

    op.execute(
        sa.text("CREATE UNIQUE INDEX uq_users_email_lower ON public.users (lower(email))")
    )
    op.create_index(
        "uq_users_google_sub_non_null",
        "users",
        ["google_sub"],
        unique=True,
        postgresql_where=sa.text("google_sub IS NOT NULL"),
    )
    op.create_check_constraint(
        op.f("ck_users_valid_auth_provider"),
        "users",
        "auth_provider IN ('email', 'google')",
    )
    op.create_check_constraint(
        "ck_users_valid_credential_anchor",
        "users",
        "password_hash IS NOT NULL OR google_sub IS NOT NULL",
    )

    # 2. Align public.user_roles to ('creator', 'brand', 'admin') & keep single-admin index
    op.drop_constraint(op.f("ck_user_roles_valid_role"), "user_roles", type_="check")
    op.execute(sa.text("UPDATE public.user_roles SET role = 'creator' WHERE role = 'user'"))
    op.create_check_constraint(
        op.f("ck_user_roles_valid_role"),
        "user_roles",
        "role IN ('creator', 'brand', 'admin')",
    )

    # 3. Create RLS-locked user_verification_tokens for hashed single-use tokens
    op.create_table(
        "user_verification_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_type", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "token_type IN ('email_verification', 'password_reset')",
            name=op.f("ck_user_verification_tokens_valid_token_type"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_verification_tokens_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_verification_tokens")),
        sa.UniqueConstraint(
            "token_hash",
            name=op.f("uq_user_verification_tokens_token_hash"),
        ),
    )
    op.create_index(
        "ix_user_verification_tokens_user_id",
        "user_verification_tokens",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_user_verification_tokens_expires_at",
        "user_verification_tokens",
        ["expires_at"],
        unique=False,
    )

    op.execute(sa.text("ALTER TABLE public.user_verification_tokens ENABLE ROW LEVEL SECURITY"))
    for role_name in (
        "PUBLIC",
        "anon",
        "authenticated",
        "service_role",
        "authenticator",
        "creatormitra_app",
    ):
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF '{role_name}' = 'PUBLIC' OR EXISTS (
                        SELECT 1 FROM pg_roles WHERE rolname = '{role_name}'
                    ) THEN
                        REVOKE ALL ON TABLE public.user_verification_tokens FROM {role_name};
                    END IF;
                END $$;
                """
            )
        )

    # 4. Drop Instagram-exclusive user provisioning helper
    op.execute(
        sa.text(
            "DROP FUNCTION IF EXISTS public.resolve_or_provision_instagram_user("
            "TEXT, TEXT, TEXT, JSONB, TEXT, TEXT, TIMESTAMPTZ, BOOLEAN)"
        )
    )

    # 5. Update rotate_refresh_session_by_hash fallback role ('creator') & handle_meta_deauthorize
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
                    COALESCE(v_role, 'creator'::VARCHAR(32)),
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
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_ig_user_id IS NULL OR length(btrim(p_ig_user_id)) = 0 THEN
                    RAISE EXCEPTION 'INVALID_IG_USER_ID';
                END IF;

                SELECT sa.id
                INTO v_social_id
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

                -- SEC-04: Never revoke CreatorMitra platform user_sessions on Meta deauthorization.
                RETURN TRUE;
            END;
            $$;
            """
        )
    )

    # 6. Hardened platform authentication & token SECURITY DEFINER helpers (SEC-01..05)
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.register_email_user(
                p_email TEXT,
                p_password_hash TEXT,
                p_display_name TEXT DEFAULT NULL
            )
            RETURNS TABLE(out_user_id UUID, out_email VARCHAR(320), out_role VARCHAR(32))
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_email VARCHAR(320);
                v_user_id UUID;
                v_display VARCHAR(255);
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                v_email := lower(btrim(COALESCE(p_email, '')));
                IF length(v_email) = 0 OR length(v_email) > 320
                   OR v_email !~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$' THEN
                    RAISE EXCEPTION 'INVALID_EMAIL';
                END IF;
                IF p_password_hash IS NULL OR length(btrim(p_password_hash)) < 20 THEN
                    RAISE EXCEPTION 'INVALID_PASSWORD_HASH';
                END IF;

                v_display := NULLIF(btrim(COALESCE(p_display_name, '')), '');
                v_user_id := gen_random_uuid();

                INSERT INTO public.users (
                    id, email, password_hash, auth_provider, google_sub,
                    is_email_verified, email_verified_at, display_name,
                    is_active, deleted_at, created_at, updated_at
                )
                VALUES (
                    v_user_id, v_email, p_password_hash, 'email', NULL,
                    FALSE, NULL, v_display,
                    TRUE, NULL, v_now, v_now
                );

                -- SEC-01: Hardcoded 'creator' role; public registration can never assign admin.
                INSERT INTO public.user_roles (id, user_id, role, assigned_at)
                VALUES (gen_random_uuid(), v_user_id, 'creator', v_now);

                RETURN QUERY SELECT v_user_id, v_email, 'creator'::VARCHAR(32);
            END;
            $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.get_platform_user_for_login(p_email TEXT)
            RETURNS TABLE(
                out_user_id UUID,
                out_email VARCHAR(320),
                out_password_hash TEXT,
                out_auth_provider VARCHAR(32),
                out_is_email_verified BOOLEAN,
                out_is_active BOOLEAN,
                out_role VARCHAR(32)
            )
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_email VARCHAR(320);
            BEGIN
                v_email := lower(btrim(COALESCE(p_email, '')));
                IF length(v_email) = 0 OR length(v_email) > 320
                   OR v_email !~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$' THEN
                    RAISE EXCEPTION 'INVALID_EMAIL';
                END IF;

                RETURN QUERY
                SELECT
                    u.id,
                    u.email,
                    u.password_hash,
                    u.auth_provider,
                    u.is_email_verified,
                    u.is_active,
                    COALESCE(
                        (
                            SELECT ur.role
                            FROM public.user_roles ur
                            WHERE ur.user_id = u.id
                            ORDER BY CASE WHEN ur.role = 'admin' THEN 0 ELSE 1 END
                            LIMIT 1
                        ),
                        'creator'::VARCHAR(32)
                    ) AS resolved_role
                FROM public.users u
                WHERE lower(u.email) = v_email
                  AND u.deleted_at IS NULL
                LIMIT 1;
            END;
            $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.authenticate_or_provision_google_user(
                p_google_sub TEXT,
                p_email TEXT,
                p_email_verified BOOLEAN,
                p_display_name TEXT DEFAULT NULL
            )
            RETURNS TABLE(
                out_status VARCHAR(32),
                out_user_id UUID,
                out_role VARCHAR(32)
            )
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_sub VARCHAR(255);
                v_email VARCHAR(320);
                v_display VARCHAR(255);
                v_user public.users%ROWTYPE;
                v_new_id UUID;
                v_role VARCHAR(32);
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_email_verified IS NOT TRUE THEN
                    RAISE EXCEPTION 'GOOGLE_EMAIL_UNVERIFIED';
                END IF;

                v_sub := btrim(COALESCE(p_google_sub, ''));
                IF length(v_sub) = 0 OR length(v_sub) > 255 THEN
                    RAISE EXCEPTION 'INVALID_GOOGLE_SUB';
                END IF;

                v_email := lower(btrim(COALESCE(p_email, '')));
                IF length(v_email) = 0 OR length(v_email) > 320
                   OR v_email !~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$' THEN
                    RAISE EXCEPTION 'INVALID_EMAIL';
                END IF;

                v_display := NULLIF(btrim(COALESCE(p_display_name, '')), '');

                SELECT * INTO v_user
                FROM public.users u
                WHERE u.google_sub = v_sub
                FOR UPDATE;

                IF FOUND THEN
                    IF NOT v_user.is_active OR v_user.deleted_at IS NOT NULL THEN
                        RETURN QUERY SELECT
                            'account_unavailable'::VARCHAR(32),
                            NULL::UUID,
                            NULL::VARCHAR(32);
                        RETURN;
                    END IF;

                    SELECT ur.role INTO v_role
                    FROM public.user_roles ur
                    WHERE ur.user_id = v_user.id
                    ORDER BY CASE WHEN ur.role = 'admin' THEN 0 ELSE 1 END
                    LIMIT 1;

                    RETURN QUERY SELECT
                        'authenticated'::VARCHAR(32),
                        v_user.id,
                        COALESCE(v_role, 'creator'::VARCHAR(32));
                    RETURN;
                END IF;

                -- SEC-02: Never silently merge into an existing email account on Google login.
                SELECT * INTO v_user
                FROM public.users u
                WHERE lower(u.email) = v_email
                FOR UPDATE;

                IF FOUND THEN
                    IF v_user.is_email_verified IS NOT TRUE THEN
                        RETURN QUERY SELECT
                            'unverified_email_collision'::VARCHAR(32),
                            NULL::UUID,
                            NULL::VARCHAR(32);
                        RETURN;
                    END IF;

                    RETURN QUERY SELECT
                        'link_required'::VARCHAR(32),
                        NULL::UUID,
                        NULL::VARCHAR(32);
                    RETURN;
                END IF;

                v_new_id := gen_random_uuid();
                INSERT INTO public.users (
                    id, email, password_hash, auth_provider, google_sub,
                    is_email_verified, email_verified_at, display_name,
                    is_active, deleted_at, created_at, updated_at
                )
                VALUES (
                    v_new_id, v_email, NULL, 'google', v_sub,
                    TRUE, v_now, v_display,
                    TRUE, NULL, v_now, v_now
                );

                INSERT INTO public.user_roles (id, user_id, role, assigned_at)
                VALUES (gen_random_uuid(), v_new_id, 'creator', v_now);

                RETURN QUERY SELECT
                    'provisioned'::VARCHAR(32),
                    v_new_id,
                    'creator'::VARCHAR(32);
            END;
            $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.link_google_account_to_user(
                p_user_id UUID,
                p_google_sub TEXT,
                p_google_email TEXT,
                p_email_verified BOOLEAN
            )
            RETURNS BOOLEAN
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_sub VARCHAR(255);
                v_email VARCHAR(320);
                v_user public.users%ROWTYPE;
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_user_id IS NULL THEN
                    RAISE EXCEPTION 'INVALID_USER_ID';
                END IF;
                IF p_email_verified IS NOT TRUE THEN
                    RAISE EXCEPTION 'GOOGLE_EMAIL_UNVERIFIED';
                END IF;

                v_sub := btrim(COALESCE(p_google_sub, ''));
                IF length(v_sub) = 0 OR length(v_sub) > 255 THEN
                    RAISE EXCEPTION 'INVALID_GOOGLE_SUB';
                END IF;

                v_email := lower(btrim(COALESCE(p_google_email, '')));
                IF length(v_email) = 0 OR length(v_email) > 320
                   OR v_email !~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$' THEN
                    RAISE EXCEPTION 'INVALID_EMAIL';
                END IF;

                SELECT * INTO v_user
                FROM public.users u
                WHERE u.id = p_user_id
                FOR UPDATE;

                IF NOT FOUND OR NOT v_user.is_active OR v_user.deleted_at IS NOT NULL THEN
                    RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE';
                END IF;
                IF v_user.is_email_verified IS NOT TRUE THEN
                    RAISE EXCEPTION 'EMAIL_NOT_VERIFIED';
                END IF;
                IF lower(v_user.email) <> v_email THEN
                    RAISE EXCEPTION 'EMAIL_MISMATCH';
                END IF;
                IF v_user.google_sub IS NOT NULL AND v_user.google_sub <> v_sub THEN
                    RAISE EXCEPTION 'GOOGLE_ALREADY_LINKED';
                END IF;

                UPDATE public.users
                SET google_sub = v_sub,
                    updated_at = v_now
                WHERE id = p_user_id;

                RETURN TRUE;
            END;
            $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.issue_user_verification_token(
                p_user_id UUID,
                p_token_type TEXT,
                p_token_hash TEXT,
                p_expires_at TIMESTAMPTZ
            )
            RETURNS UUID
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_user public.users%ROWTYPE;
                v_token_id UUID;
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_user_id IS NULL THEN
                    RAISE EXCEPTION 'INVALID_USER_ID';
                END IF;
                IF p_token_type NOT IN ('email_verification', 'password_reset') THEN
                    RAISE EXCEPTION 'INVALID_TOKEN_TYPE';
                END IF;
                IF p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' THEN
                    RAISE EXCEPTION 'INVALID_TOKEN_HASH';
                END IF;
                IF p_expires_at IS NULL OR p_expires_at <= v_now THEN
                    RAISE EXCEPTION 'INVALID_EXPIRES_AT';
                END IF;

                SELECT * INTO v_user
                FROM public.users u
                WHERE u.id = p_user_id
                FOR UPDATE;

                IF NOT FOUND OR NOT v_user.is_active OR v_user.deleted_at IS NOT NULL THEN
                    RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE';
                END IF;

                UPDATE public.user_verification_tokens
                SET used_at = v_now
                WHERE user_id = p_user_id
                  AND token_type = p_token_type
                  AND used_at IS NULL;

                v_token_id := gen_random_uuid();
                INSERT INTO public.user_verification_tokens (
                    id, user_id, token_type, token_hash, expires_at, used_at, created_at
                )
                VALUES (
                    v_token_id, p_user_id, p_token_type, p_token_hash, p_expires_at, NULL, v_now
                );

                RETURN v_token_id;
            END;
            $$;
            """
        )
    )

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.consume_user_verification_token(
                p_token_type TEXT,
                p_token_hash TEXT,
                p_new_password_hash TEXT DEFAULT NULL
            )
            RETURNS TABLE(out_status VARCHAR(32), out_user_id UUID)
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, public
            AS $$
            DECLARE
                v_tok public.user_verification_tokens%ROWTYPE;
                v_user public.users%ROWTYPE;
                v_now TIMESTAMPTZ := clock_timestamp();
            BEGIN
                IF p_token_type NOT IN ('email_verification', 'password_reset') THEN
                    RAISE EXCEPTION 'INVALID_TOKEN_TYPE';
                END IF;
                IF p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' THEN
                    RAISE EXCEPTION 'INVALID_TOKEN_HASH';
                END IF;

                SELECT * INTO v_tok
                FROM public.user_verification_tokens uvt
                WHERE uvt.token_type = p_token_type
                  AND uvt.token_hash = p_token_hash
                FOR UPDATE;

                IF NOT FOUND THEN
                    RETURN QUERY SELECT 'invalid_token'::VARCHAR(32), NULL::UUID;
                    RETURN;
                END IF;
                IF v_tok.used_at IS NOT NULL THEN
                    RETURN QUERY SELECT 'token_used'::VARCHAR(32), NULL::UUID;
                    RETURN;
                END IF;
                IF v_tok.expires_at <= v_now THEN
                    RETURN QUERY SELECT 'token_expired'::VARCHAR(32), NULL::UUID;
                    RETURN;
                END IF;

                SELECT * INTO v_user
                FROM public.users u
                WHERE u.id = v_tok.user_id
                FOR UPDATE;

                IF NOT FOUND OR NOT v_user.is_active OR v_user.deleted_at IS NOT NULL THEN
                    RETURN QUERY SELECT 'account_unavailable'::VARCHAR(32), NULL::UUID;
                    RETURN;
                END IF;

                IF p_token_type = 'password_reset' THEN
                    IF p_new_password_hash IS NULL OR length(btrim(p_new_password_hash)) < 20 THEN
                        RAISE EXCEPTION 'INVALID_PASSWORD_HASH';
                    END IF;
                END IF;

                UPDATE public.user_verification_tokens
                SET used_at = v_now
                WHERE user_id = v_tok.user_id
                  AND token_type = p_token_type
                  AND used_at IS NULL;

                IF p_token_type = 'email_verification' THEN
                    UPDATE public.users
                    SET is_email_verified = TRUE,
                        email_verified_at = COALESCE(email_verified_at, v_now),
                        updated_at = v_now
                    WHERE id = v_tok.user_id;
                ELSE
                    UPDATE public.users
                    SET password_hash = p_new_password_hash,
                        updated_at = v_now
                    WHERE id = v_tok.user_id;

                    UPDATE public.user_sessions
                    SET revoked_at = v_now,
                        revoked_reason = 'password_reset',
                        updated_at = v_now
                    WHERE user_id = v_tok.user_id
                      AND revoked_at IS NULL;
                END IF;

                RETURN QUERY SELECT 'consumed'::VARCHAR(32), v_tok.user_id;
            END;
            $$;
            """
        )
    )

    # 7. Enforce postgres ownership and creatormitra_app-only EXECUTE grants across all helpers
    sigs = (
        "public.register_email_user(TEXT, TEXT, TEXT)",
        "public.get_platform_user_for_login(TEXT)",
        "public.authenticate_or_provision_google_user(TEXT, TEXT, BOOLEAN, TEXT)",
        "public.link_google_account_to_user(UUID, TEXT, TEXT, BOOLEAN)",
        "public.issue_user_verification_token(UUID, TEXT, TEXT, TIMESTAMPTZ)",
        "public.consume_user_verification_token(TEXT, TEXT, TEXT)",
        "public.rotate_refresh_session_by_hash(TEXT, TEXT, TIMESTAMPTZ)",
        "public.handle_meta_deauthorize(TEXT)",
    )
    for sig in sigs:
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
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                        GRANT EXECUTE ON FUNCTION {sig} TO creatormitra_app;
                    END IF;
                END $$;
                """
            )
        )


def downgrade() -> None:
    """Safely revert 0004 only when no email/google credentials exist."""
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM public.users
                    WHERE auth_provider IN ('email', 'google')
                ) THEN
                    RAISE EXCEPTION
                        'ROLLBACK_BLOCKED: cannot drop email/google credentials from users.';
                END IF;
            END $$;
            """
        )
    )

    for sig in (
        "public.consume_user_verification_token(TEXT, TEXT, TEXT)",
        "public.issue_user_verification_token(UUID, TEXT, TEXT, TIMESTAMPTZ)",
        "public.link_google_account_to_user(UUID, TEXT, TEXT, BOOLEAN)",
        "public.authenticate_or_provision_google_user(TEXT, TEXT, BOOLEAN, TEXT)",
        "public.get_platform_user_for_login(TEXT)",
        "public.register_email_user(TEXT, TEXT, TEXT)",
    ):
        op.execute(sa.text(f"DROP FUNCTION IF EXISTS {sig}"))

    op.drop_index("ix_user_verification_tokens_expires_at", table_name="user_verification_tokens")
    op.drop_index("ix_user_verification_tokens_user_id", table_name="user_verification_tokens")
    op.drop_table("user_verification_tokens")

    op.drop_constraint(op.f("ck_user_roles_valid_role"), "user_roles", type_="check")
    op.execute(sa.text("UPDATE public.user_roles SET role = 'user' WHERE role = 'creator'"))
    op.create_check_constraint(
        op.f("ck_user_roles_valid_role"),
        "user_roles",
        "role IN ('user', 'admin')",
    )

    op.drop_constraint("ck_users_valid_credential_anchor", "users", type_="check")
    op.drop_constraint(op.f("ck_users_valid_auth_provider"), "users", type_="check")
    op.drop_index("uq_users_google_sub_non_null", table_name="users")
    op.execute(sa.text("DROP INDEX IF EXISTS public.uq_users_email_lower"))
    op.alter_column(
        "users", "auth_provider", existing_type=sa.String(length=32), server_default=None
    )
    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=True)
    op.drop_column("users", "display_name")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "is_email_verified")
    op.drop_column("users", "google_sub")
    op.drop_column("users", "password_hash")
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

    # Restore 0003 functions cleanly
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
    resolve_sig = (
        "public.resolve_or_provision_instagram_user"
        "(TEXT, TEXT, TEXT, JSONB, TEXT, TEXT, TIMESTAMPTZ, BOOLEAN)"
    )
    for sig in (
        resolve_sig,
        "public.handle_meta_deauthorize(TEXT)",
        "public.rotate_refresh_session_by_hash(TEXT, TEXT, TIMESTAMPTZ)",
    ):
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'postgres') THEN
                        ALTER FUNCTION {sig} OWNER TO postgres;
                    END IF;
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                        GRANT EXECUTE ON FUNCTION {sig} TO creatormitra_app;
                    END IF;
                END $$;
                """
            )
        )
        op.execute(sa.text(f"REVOKE ALL ON FUNCTION {sig} FROM PUBLIC"))
