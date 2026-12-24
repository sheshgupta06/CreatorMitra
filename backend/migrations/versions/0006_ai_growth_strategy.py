"""AI Growth Strategy Engine tables, provenance constraints, RLS policies & runtime grants.

Revision ID: 0006_ai_growth_strategy
Revises: 0005_creator_data_foundation
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_ai_growth_strategy"
down_revision: str | Sequence[str] | None = "0005_creator_data_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_TABLES: tuple[str, ...] = (
    "growth_strategies",
    "growth_strategy_versions",
    "growth_recommendations",
    "generated_content_ideas",
    "action_plans",
    "action_plan_tasks",
    "recommendation_feedback",
)


def upgrade() -> None:
    """Create AI Growth Strategy Engine tables with inline RLS and creatormitra_app policies."""
    # 1. growth_strategies
    op.create_table(
        "growth_strategies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("latest_version_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_growth_strategies_valid_source_type"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'archived')",
            name=op.f("ck_growth_strategies_valid_status"),
        ),
        sa.CheckConstraint(
            "latest_version_number >= 1",
            name=op.f("ck_growth_strategies_positive_version_number"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_growth_strategies_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_growth_strategies_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_growth_strategies_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_growth_strategies")),
        sa.UniqueConstraint(
            "creator_profile_id",
            "source_type",
            name="uq_growth_strategies_profile_source",
        ),
    )
    op.create_index(
        "ix_growth_strategies_owner_user_id",
        "growth_strategies",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_growth_strategies_creator_profile_id",
        "growth_strategies",
        ["creator_profile_id"],
        unique=False,
    )

    # 2. growth_strategy_versions
    op.create_table(
        "growth_strategy_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("strategy_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("generation_mode", sa.String(length=32), nullable=False),
        sa.Column("ai_provider", sa.String(length=32), nullable=False),
        sa.Column("ai_model", sa.String(length=128), nullable=True),
        sa.Column("fallback_reason", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("analysis_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("analysis_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("confidence_level", sa.String(length=32), nullable=False),
        sa.Column("coverage_ratio", sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "version_number >= 1",
            name=op.f("ck_growth_strategy_versions_positive_version"),
        ),
        sa.CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback')",
            name=op.f("ck_growth_strategy_versions_valid_generation_mode"),
        ),
        sa.CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai')",
            name=op.f("ck_growth_strategy_versions_valid_ai_provider"),
        ),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_growth_strategy_versions_valid_source_type"),
        ),
        sa.CheckConstraint(
            "confidence_level IN ('insufficient', 'low', 'medium', 'high')",
            name=op.f("ck_growth_strategy_versions_valid_confidence_level"),
        ),
        sa.CheckConstraint(
            "coverage_ratio >= 0 AND coverage_ratio <= 1",
            name=op.f("ck_growth_strategy_versions_valid_coverage_ratio"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_growth_strategy_versions_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_growth_strategy_versions_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_growth_strategy_versions_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["strategy_id"],
            ["growth_strategies.id"],
            name=op.f("fk_growth_strategy_versions_strategy_id_growth_strategies"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_growth_strategy_versions")),
        sa.UniqueConstraint(
            "strategy_id",
            "version_number",
            name="uq_growth_strategy_versions_strategy_version",
        ),
    )
    op.create_index(
        "ix_growth_strategy_versions_owner_user_id",
        "growth_strategy_versions",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_growth_strategy_versions_strategy_id",
        "growth_strategy_versions",
        ["strategy_id"],
        unique=False,
    )
    op.create_index(
        "ix_growth_strategy_versions_profile_id",
        "growth_strategy_versions",
        ["creator_profile_id"],
        unique=False,
    )

    # 3. growth_recommendations
    op.create_table(
        "growth_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("strategy_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("priority", sa.String(length=24), nullable=False),
        sa.Column("priority_score", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("impact_level", sa.String(length=24), nullable=False),
        sa.Column("effort_level", sa.String(length=24), nullable=False),
        sa.Column("confidence_level", sa.String(length=24), nullable=False),
        sa.Column("evidence_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=False),
        sa.Column("expected_direction", sa.Text(), nullable=False),
        sa.Column("required_action", sa.Text(), nullable=False),
        sa.Column("measurement_method", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('engagement_improvement', 'content_quality', "
            "'content_consistency', 'niche_clarity', 'reel_optimization', "
            "'audience_engagement', 'content_diversification', 'posting_strategy')",
            name=op.f("ck_growth_recommendations_valid_category"),
        ),
        sa.CheckConstraint(
            "priority IN ('critical', 'high', 'medium', 'low')",
            name=op.f("ck_growth_recommendations_valid_priority"),
        ),
        sa.CheckConstraint(
            "impact_level IN ('high', 'medium', 'low')",
            name=op.f("ck_growth_recommendations_valid_impact"),
        ),
        sa.CheckConstraint(
            "effort_level IN ('low', 'medium', 'high')",
            name=op.f("ck_growth_recommendations_valid_effort"),
        ),
        sa.CheckConstraint(
            "confidence_level IN ('insufficient', 'low', 'medium', 'high')",
            name=op.f("ck_growth_recommendations_valid_confidence"),
        ),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_growth_recommendations_valid_source_type"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_growth_recommendations_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_growth_recommendations_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["strategy_version_id"],
            ["growth_strategy_versions.id"],
            name=op.f("fk_growth_recommendations_strategy_version_id_growth_strategy_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_growth_recommendations")),
    )
    op.create_index(
        "ix_growth_recommendations_owner_user_id",
        "growth_recommendations",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_growth_recommendations_version_id",
        "growth_recommendations",
        ["strategy_version_id"],
        unique=False,
    )
    op.create_index(
        "ix_growth_recommendations_profile_id",
        "growth_recommendations",
        ["creator_profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_growth_recommendations_category",
        "growth_recommendations",
        ["category"],
        unique=False,
    )

    # 4. generated_content_ideas
    op.create_table(
        "generated_content_ideas",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("strategy_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("format_type", sa.String(length=24), nullable=False),
        sa.Column("opening_hook", sa.Text(), nullable=False),
        sa.Column("video_outline_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("caption_draft", sa.Text(), nullable=False),
        sa.Column("cta_suggestion", sa.Text(), nullable=False),
        sa.Column("content_category", sa.String(length=128), nullable=False),
        sa.Column("intended_audience", sa.String(length=255), nullable=False),
        sa.Column("content_objective", sa.String(length=255), nullable=False),
        sa.Column("supporting_evidence", sa.Text(), nullable=False),
        sa.Column("generation_mode", sa.String(length=32), nullable=False),
        sa.Column("ai_provider", sa.String(length=32), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "format_type IN ('REEL', 'CAROUSEL', 'POST')",
            name=op.f("ck_generated_content_ideas_valid_format"),
        ),
        sa.CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback')",
            name=op.f("ck_generated_content_ideas_valid_generation_mode"),
        ),
        sa.CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai')",
            name=op.f("ck_generated_content_ideas_valid_ai_provider"),
        ),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_generated_content_ideas_valid_source_type"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_generated_content_ideas_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_generated_content_ideas_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["strategy_version_id"],
            ["growth_strategy_versions.id"],
            name=op.f("fk_generated_content_ideas_strategy_version_id_growth_strategy_versions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_generated_content_ideas")),
    )
    op.create_index(
        "ix_generated_content_ideas_owner_user_id",
        "generated_content_ideas",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_generated_content_ideas_profile_id",
        "generated_content_ideas",
        ["creator_profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_generated_content_ideas_version_id",
        "generated_content_ideas",
        ["strategy_version_id"],
        unique=False,
    )

    # 5. action_plans
    op.create_table(
        "action_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("strategy_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_horizon", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("target_kpis_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "roadmap_phases_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "plan_horizon IN ('7_day', '30_day')",
            name=op.f("ck_action_plans_valid_horizon"),
        ),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_action_plans_valid_source_type"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_action_plans_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_action_plans_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["strategy_version_id"],
            ["growth_strategy_versions.id"],
            name=op.f("fk_action_plans_strategy_version_id_growth_strategy_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_action_plans")),
    )
    op.create_index(
        "ix_action_plans_owner_user_id", "action_plans", ["owner_user_id"], unique=False
    )
    op.create_index(
        "ix_action_plans_version_id", "action_plans", ["strategy_version_id"], unique=False
    )
    op.create_index(
        "ix_action_plans_profile_id", "action_plans", ["creator_profile_id"], unique=False
    )

    # 6. action_plan_tasks
    op.create_table(
        "action_plan_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action_plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("day_number", sa.Integer(), nullable=False),
        sa.Column("week_number", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(length=24), nullable=False),
        sa.Column("estimated_effort_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("expected_outcome", sa.Text(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "day_number >= 1 AND day_number <= 30",
            name=op.f("ck_action_plan_tasks_valid_day_number"),
        ),
        sa.CheckConstraint(
            "week_number IS NULL OR (week_number >= 1 AND week_number <= 5)",
            name=op.f("ck_action_plan_tasks_valid_week_number"),
        ),
        sa.CheckConstraint(
            "priority IN ('critical', 'high', 'medium', 'low')",
            name=op.f("ck_action_plan_tasks_valid_priority"),
        ),
        sa.CheckConstraint(
            "estimated_effort_minutes >= 5",
            name=op.f("ck_action_plan_tasks_valid_effort_minutes"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'skipped')",
            name=op.f("ck_action_plan_tasks_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["action_plan_id"],
            ["action_plans.id"],
            name=op.f("fk_action_plan_tasks_action_plan_id_action_plans"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_action_plan_tasks_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_action_plan_tasks")),
    )
    op.create_index(
        "ix_action_plan_tasks_owner_user_id",
        "action_plan_tasks",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_action_plan_tasks_action_plan_id",
        "action_plan_tasks",
        ["action_plan_id"],
        unique=False,
    )

    # 7. recommendation_feedback
    op.create_table(
        "recommendation_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("helpful", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('helpful', 'applied', 'planned', 'dismissed', 'not_relevant')",
            name=op.f("ck_recommendation_feedback_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_recommendation_feedback_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recommendation_id"],
            ["growth_recommendations.id"],
            name=op.f("fk_recommendation_feedback_recommendation_id_growth_recommendations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation_feedback")),
        sa.UniqueConstraint(
            "owner_user_id",
            "recommendation_id",
            name="uq_recommendation_feedback_owner_rec",
        ),
    )
    op.create_index(
        "ix_recommendation_feedback_owner_user_id",
        "recommendation_feedback",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_recommendation_feedback_rec_id",
        "recommendation_feedback",
        ["recommendation_id"],
        unique=False,
    )

    # 8. Mandatory Stage 3B / REV-04 inline RLS + Data API lockdown + runtime role policies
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
    """Revert Growth Strategy Engine policies, grants, and tables back to 0005."""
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
        "recommendation_feedback",
        "action_plan_tasks",
        "action_plans",
        "generated_content_ideas",
        "growth_recommendations",
        "growth_strategy_versions",
        "growth_strategies",
    ):
        op.drop_table(tbl)
