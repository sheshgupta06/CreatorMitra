"""AI Reel Studio tables, constraints, inline RLS policies & runtime grants.

Revision ID: 0007_ai_reel_studio
Revises: 0006_ai_growth_strategy
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_ai_reel_studio"
down_revision: str | Sequence[str] | None = "0006_ai_growth_strategy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_TABLES: tuple[str, ...] = (
    "creator_brand_voice",
    "reel_projects",
    "reel_content_versions",
    "generated_content_assets",
    "content_generation_jobs",
)


def upgrade() -> None:
    """Create AI Reel Studio tables with inline RLS and creatormitra_app owner policies."""
    # 1. creator_brand_voice
    op.create_table(
        "creator_brand_voice",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("brand_personality", sa.String(length=200), nullable=False),
        sa.Column("preferred_tone", sa.String(length=80), nullable=False),
        sa.Column("language_preference", sa.String(length=24), nullable=False),
        sa.Column("audience_type", sa.String(length=200), nullable=False),
        sa.Column("words_to_use_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("words_to_avoid_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("writing_style", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "language_preference IN ('english', 'hindi', 'hinglish')",
            name=op.f("ck_creator_brand_voice_valid_language_preference"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_creator_brand_voice_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_creator_brand_voice_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creator_brand_voice")),
        sa.UniqueConstraint(
            "owner_user_id",
            "creator_profile_id",
            name="uq_creator_brand_voice_owner_profile",
        ),
    )
    op.create_index(
        "ix_creator_brand_voice_owner_user_id",
        "creator_brand_voice",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_creator_brand_voice_profile_id",
        "creator_brand_voice",
        ["creator_profile_id"],
        unique=False,
    )

    # 2. reel_projects
    op.create_table(
        "reel_projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("topic", sa.String(length=220), nullable=False),
        sa.Column("content_category", sa.String(length=120), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("target_audience", sa.String(length=220), nullable=False),
        sa.Column("content_objective", sa.String(length=220), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(length=24), nullable=False),
        sa.Column("tone", sa.String(length=64), nullable=False),
        sa.Column("content_format", sa.String(length=64), nullable=False),
        sa.Column("cta_preference", sa.String(length=200), nullable=False),
        sa.Column("brief_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "current_content_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("latest_version_number", sa.Integer(), nullable=False),
        sa.Column("generation_mode", sa.String(length=32), nullable=False),
        sa.Column("ai_provider", sa.String(length=32), nullable=False),
        sa.Column("ai_model", sa.String(length=128), nullable=True),
        sa.Column("fallback_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "content_type IN ('reel_script', 'reel_idea', 'hook_pack', 'caption_pack', "
            "'hashtag_pack', 'scene_plan', 'repurposed_content')",
            name=op.f("ck_reel_projects_valid_content_type"),
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'saved', 'archived')",
            name=op.f("ck_reel_projects_valid_status"),
        ),
        sa.CheckConstraint(
            "duration_seconds IN (15, 30, 45, 60)",
            name=op.f("ck_reel_projects_valid_duration_seconds"),
        ),
        sa.CheckConstraint(
            "language IN ('english', 'hindi', 'hinglish')",
            name=op.f("ck_reel_projects_valid_language"),
        ),
        sa.CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback', 'user_edited')",
            name=op.f("ck_reel_projects_valid_generation_mode"),
        ),
        sa.CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai', 'manual')",
            name=op.f("ck_reel_projects_valid_ai_provider"),
        ),
        sa.CheckConstraint(
            "source_type IS NULL OR source_type IN "
            "('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_reel_projects_valid_source_type"),
        ),
        sa.CheckConstraint(
            "latest_version_number >= 1",
            name=op.f("ck_reel_projects_positive_version_number"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_reel_projects_creator_profile_id_creator_profiles"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_reel_projects_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reel_projects")),
    )
    op.create_index("ix_reel_projects_owner_user_id", "reel_projects", ["owner_user_id"])
    op.create_index("ix_reel_projects_profile_id", "reel_projects", ["creator_profile_id"])
    op.create_index("ix_reel_projects_status", "reel_projects", ["status"])
    op.create_index("ix_reel_projects_category", "reel_projects", ["content_category"])

    # 3. reel_content_versions
    op.create_table(
        "reel_content_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("brief_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("content_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("generation_mode", sa.String(length=32), nullable=False),
        sa.Column("ai_provider", sa.String(length=32), nullable=False),
        sa.Column("ai_model", sa.String(length=128), nullable=True),
        sa.Column("fallback_reason", sa.Text(), nullable=True),
        sa.Column("change_note", sa.String(length=240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "version_number >= 1",
            name=op.f("ck_reel_content_versions_positive_version"),
        ),
        sa.CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback', 'user_edited')",
            name=op.f("ck_reel_content_versions_valid_generation_mode"),
        ),
        sa.CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai', 'manual')",
            name=op.f("ck_reel_content_versions_valid_ai_provider"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_reel_content_versions_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["reel_projects.id"],
            name=op.f("fk_reel_content_versions_project_id_reel_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reel_content_versions")),
        sa.UniqueConstraint(
            "project_id",
            "version_number",
            name="uq_reel_content_versions_project_version",
        ),
    )
    op.create_index(
        "ix_reel_content_versions_owner_user_id",
        "reel_content_versions",
        ["owner_user_id"],
    )
    op.create_index(
        "ix_reel_content_versions_project_id",
        "reel_content_versions",
        ["project_id"],
    )

    # 4. generated_content_assets
    op.create_table(
        "generated_content_assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("asset_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("topic", sa.String(length=220), nullable=False),
        sa.Column("content_category", sa.String(length=120), nullable=False),
        sa.Column("language", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("generation_mode", sa.String(length=32), nullable=False),
        sa.Column("ai_provider", sa.String(length=32), nullable=False),
        sa.Column("ai_model", sa.String(length=128), nullable=True),
        sa.Column("fallback_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "asset_type IN ('idea', 'hook', 'script', 'caption', 'hashtags', "
            "'scene_plan', 'voiceover', 'repurpose')",
            name=op.f("ck_generated_content_assets_valid_asset_type"),
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'saved', 'archived')",
            name=op.f("ck_generated_content_assets_valid_status"),
        ),
        sa.CheckConstraint(
            "language IN ('english', 'hindi', 'hinglish')",
            name=op.f("ck_generated_content_assets_valid_language"),
        ),
        sa.CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback', 'user_edited')",
            name=op.f("ck_generated_content_assets_valid_generation_mode"),
        ),
        sa.CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai', 'manual')",
            name=op.f("ck_generated_content_assets_valid_ai_provider"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_generated_content_assets_creator_profile_id_creator_profiles"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_generated_content_assets_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["reel_projects.id"],
            name=op.f("fk_generated_content_assets_project_id_reel_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_generated_content_assets")),
    )
    op.create_index(
        "ix_generated_content_assets_owner_user_id",
        "generated_content_assets",
        ["owner_user_id"],
    )
    op.create_index(
        "ix_generated_content_assets_project_id",
        "generated_content_assets",
        ["project_id"],
    )
    op.create_index(
        "ix_generated_content_assets_type_status",
        "generated_content_assets",
        ["asset_type", "status"],
    )

    # 5. content_generation_jobs
    op.create_table(
        "content_generation_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workflow_type", sa.String(length=32), nullable=False),
        sa.Column("input_brief_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("generation_mode", sa.String(length=32), nullable=False),
        sa.Column("ai_provider", sa.String(length=32), nullable=False),
        sa.Column("ai_model", sa.String(length=128), nullable=True),
        sa.Column("fallback_reason", sa.Text(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "workflow_type IN ('ideas', 'hooks', 'script', 'captions', 'hashtags', "
            "'scenes', 'voiceover', 'repurpose')",
            name=op.f("ck_content_generation_jobs_valid_workflow_type"),
        ),
        sa.CheckConstraint(
            "status IN ('completed', 'failed')",
            name=op.f("ck_content_generation_jobs_valid_status"),
        ),
        sa.CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback')",
            name=op.f("ck_content_generation_jobs_valid_generation_mode"),
        ),
        sa.CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai')",
            name=op.f("ck_content_generation_jobs_valid_ai_provider"),
        ),
        sa.CheckConstraint(
            "duration_ms >= 0",
            name=op.f("ck_content_generation_jobs_non_negative_duration_ms"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_content_generation_jobs_creator_profile_id_creator_profiles"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_content_generation_jobs_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["reel_projects.id"],
            name=op.f("fk_content_generation_jobs_project_id_reel_projects"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_generation_jobs")),
    )
    op.create_index(
        "ix_content_generation_jobs_owner_user_id",
        "content_generation_jobs",
        ["owner_user_id"],
    )
    op.create_index(
        "ix_content_generation_jobs_workflow",
        "content_generation_jobs",
        ["workflow_type"],
    )

    # 6. Inline RLS, Data API revocations, and creatormitra_app owner policies
    for tbl in _TENANT_TABLES:
        op.execute(sa.text(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY"))

    table_csv = ", ".join(f"public.{t}" for t in _TENANT_TABLES)
    for role_name in ("PUBLIC", "anon", "authenticated", "service_role", "authenticator"):
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF '{role_name}' = 'PUBLIC' OR EXISTS (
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
    """Revert AI Reel Studio policies, grants, and tables back to 0006_ai_growth_strategy."""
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

    for tbl in (
        "content_generation_jobs",
        "generated_content_assets",
        "reel_content_versions",
        "reel_projects",
        "creator_brand_voice",
    ):
        op.drop_table(tbl)
