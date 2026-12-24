"""Content Calendar and Saved Discovery Creators tables with inline RLS.

Revision ID: 0009_content_calendar_and_discovery
Revises: 0008_instagram_unified_login
Create Date: 2026-12-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_calendar_and_discovery"
down_revision: str | Sequence[str] | None = "0008_instagram_unified_login"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_TABLES: tuple[str, ...] = (
    "content_calendar_entries",
    "saved_discovery_creators",
)


def upgrade() -> None:
    """Create content_calendar_entries and saved_discovery_creators with RLS."""
    op.create_table(
        "content_calendar_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("scheduled_time", sa.Time(), nullable=True),
        sa.Column("caption_notes", sa.Text(), nullable=True),
        sa.Column("hashtags_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_idea_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "content_type IN ('REEL', 'CAROUSEL', 'POST', 'STORY')",
            name=op.f("ck_content_calendar_entries_valid_calendar_content_type"),
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'planned', 'scheduled', 'published')",
            name=op.f("ck_content_calendar_entries_valid_calendar_status"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_content_calendar_entries_creator_profile_id_creator_profiles"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_content_calendar_entries_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_calendar_entries")),
    )
    op.create_index(
        "ix_content_calendar_entries_owner_user_id",
        "content_calendar_entries",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_content_calendar_entries_owner_date",
        "content_calendar_entries",
        ["owner_user_id", "scheduled_date"],
        unique=False,
    )

    op.create_table(
        "saved_discovery_creators",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=True),
        sa.Column("profile_picture_url", sa.Text(), nullable=True),
        sa.Column("followers_count", sa.Integer(), nullable=True),
        sa.Column("following_count", sa.Integer(), nullable=True),
        sa.Column("media_count", sa.Integer(), nullable=True),
        sa.Column("niche", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_saved_discovery_creators_creator_profile_id_creator_profiles"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_saved_discovery_creators_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_saved_discovery_creators")),
        sa.UniqueConstraint(
            "owner_user_id",
            "username",
            name="uq_saved_discovery_creators_owner_username",
        ),
    )
    op.create_index(
        "ix_saved_discovery_creators_owner_user_id",
        "saved_discovery_creators",
        ["owner_user_id"],
        unique=False,
    )

    table_csv = ", ".join(f"public.{t}" for t in _TENANT_TABLES)
    for tbl in _TENANT_TABLES:
        op.execute(sa.text(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;"))

    for role_name in ("PUBLIC", "anon", "authenticated"):
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF EXISTS (
                        SELECT 1 FROM pg_roles WHERE rolname = '{role_name}'
                    ) THEN
                        REVOKE ALL ON TABLE {table_csv} FROM {role_name};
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
                    GRANT SELECT, INSERT, UPDATE, DELETE ON {table_csv} TO creatormitra_app;
                END IF;
            END $$;
            """
        )
    )

    for tbl in _TENANT_TABLES:
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                        DROP POLICY IF EXISTS {tbl}_owner_all ON public.{tbl};
                        CREATE POLICY {tbl}_owner_all ON public.{tbl}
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
                    END IF;
                END $$;
                """
            )
        )


def downgrade() -> None:
    """Revert content_calendar_entries and saved_discovery_creators."""
    table_csv = ", ".join(f"public.{t}" for t in _TENANT_TABLES)
    policy_drops = "\n".join(
        f"DROP POLICY IF EXISTS {tbl}_owner_all ON public.{tbl};" for tbl in _TENANT_TABLES
    )
    op.execute(
        sa.text(
            f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                    {policy_drops}
                    REVOKE ALL ON TABLE {table_csv} FROM creatormitra_app;
                END IF;
            END $$;
            """
        )
    )
    op.drop_table("saved_discovery_creators")
    op.drop_table("content_calendar_entries")
