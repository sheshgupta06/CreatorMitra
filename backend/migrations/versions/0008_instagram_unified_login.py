"""Persist tenant-owned Unified Login connections and account links.

Revision ID: 0008_instagram_unified_login
Revises: 0007_ai_reel_studio
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_instagram_unified_login"
down_revision: str | Sequence[str] | None = "0007_ai_reel_studio"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create encrypted Meta connection storage with owner-scoped RLS."""
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app'
                ) THEN
                    RAISE EXCEPTION
                        'Required runtime role creatormitra_app must exist before migration 0008';
                END IF;
                IF EXISTS (
                    SELECT 1
                    FROM pg_roles
                    WHERE rolname = 'creatormitra_app'
                      AND (
                          rolsuper
                          OR rolcreatedb
                          OR rolcreaterole
                          OR rolreplication
                          OR rolbypassrls
                      )
                ) THEN
                    RAISE EXCEPTION
                        'creatormitra_app must be a non-privileged NOBYPASSRLS runtime role';
                END IF;
            END $$;
            """
        )
    )
    op.create_table(
        "instagram_business_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("client_business_id", sa.String(length=128), nullable=False),
        sa.Column("config_id", sa.String(length=255), nullable=False),
        sa.Column("encrypted_access_token", sa.Text(), nullable=False),
        sa.Column("encryption_key_version", sa.String(length=32), nullable=False),
        sa.Column("token_type", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("connection_status", sa.String(length=32), nullable=False),
        sa.Column("last_connected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "connection_status IN ('connected', 'expired', 'revoked', 'disconnected')",
            name=op.f("ck_instagram_business_connections_valid_connection_status"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_instagram_business_connections_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
            name=op.f("pk_instagram_business_connections"),
        ),
        sa.UniqueConstraint(
            "id",
            "owner_user_id",
            name="uq_instagram_business_connections_id_owner",
        ),
        sa.UniqueConstraint(
            "owner_user_id",
            "client_business_id",
            name="uq_instagram_business_connections_owner_business",
        ),
    )
    op.create_index(
        "ix_instagram_business_connections_owner_user_id",
        "instagram_business_connections",
        ["owner_user_id"],
    )

    op.add_column(
        "social_accounts",
        sa.Column("business_connection_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_social_accounts_business_connection_owner",
        "social_accounts",
        "instagram_business_connections",
        ["business_connection_id", "owner_user_id"],
        ["id", "owner_user_id"],
        ondelete="CASCADE",
    )

    op.execute(
        sa.text(
            "ALTER TABLE public.instagram_business_connections "
            "ENABLE ROW LEVEL SECURITY"
        )
    )
    for role_name in ("PUBLIC", "anon", "authenticated", "service_role", "authenticator"):
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF '{role_name}' = 'PUBLIC' OR EXISTS (
                        SELECT 1 FROM pg_roles WHERE rolname = '{role_name}'
                    ) THEN
                        REVOKE ALL ON TABLE public.instagram_business_connections FROM {role_name};
                    END IF;
                END $$;
                """
            )
        )
    op.execute(
        sa.text(
            """
            GRANT SELECT, INSERT, UPDATE, DELETE
            ON public.instagram_business_connections TO creatormitra_app;
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE POLICY instagram_business_connections_owner_all
            ON public.instagram_business_connections FOR ALL TO creatormitra_app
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
            """
        )
    )


def downgrade() -> None:
    """Remove only the Unified Login schema and its tenant policy."""
    op.execute(
        sa.text(
            """
            DROP POLICY IF EXISTS instagram_business_connections_owner_all
                ON public.instagram_business_connections;
            """
        )
    )
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                    REVOKE ALL ON TABLE public.instagram_business_connections
                        FROM creatormitra_app;
                END IF;
            END $$;
            """
        )
    )
    op.drop_constraint(
        "fk_social_accounts_business_connection_owner",
        "social_accounts",
        type_="foreignkey",
    )
    op.drop_column("social_accounts", "business_connection_id")
    op.drop_index(
        "ix_instagram_business_connections_owner_user_id",
        table_name="instagram_business_connections",
    )
    op.drop_table("instagram_business_connections")
