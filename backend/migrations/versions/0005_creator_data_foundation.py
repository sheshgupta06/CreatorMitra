"""Creator Data Foundation entities, provenance constraints, RLS policies & runtime grants.

Revision ID: 0005_creator_data_foundation
Revises: 0004_restore_platform_auth
Create Date: 2026-12-15
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_creator_data_foundation"
down_revision: str | Sequence[str] | None = "0004_restore_platform_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_TABLES: tuple[str, ...] = (
    "creator_profiles",
    "creator_categories",
    "creator_media",
    "media_metrics",
    "performance_history",
    "audience_insights",
)

_ALL_NEW_TABLES: tuple[str, ...] = (
    "content_categories",
    *_TENANT_TABLES,
)

_BASELINE_CATEGORIES: tuple[tuple[str, str, str], ...] = (
    ("education", "Education & Tutorials", "Educational explainers, courses, and how-to content."),
    ("fitness", "Fitness & Wellness", "Workouts, nutrition, mobility, and wellness creators."),
    ("tech", "Tech & AI", "Software, consumer technology, AI tools, and engineering."),
    ("fashion", "Fashion & Style", "Apparel, styling, lookbooks, and wardrobe curation."),
    ("beauty", "Beauty & Skincare", "Makeup, skincare routines, and cosmetic reviews."),
    ("food", "Food & Cooking", "Recipes, culinary storytelling, and restaurant reviews."),
    ("travel", "Travel & Outdoors", "Destinations, itineraries, and outdoor adventure."),
    ("finance", "Personal Finance", "Budgeting, investing literacy, and creator business."),
    ("entertainment", "Comedy & Entertainment", "Skits, commentary, music, and pop culture."),
    ("lifestyle", "Lifestyle & Productivity", "Daily vlogs, habits, workspace, and routines."),
)


def upgrade() -> None:
    """Create normalized Creator Data Foundation tables with provenance checks & RLS."""
    # 1. content_categories (shared read-only taxonomy)
    op.create_table(
        "content_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("parent_category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["parent_category_id"],
            ["content_categories.id"],
            name=op.f("fk_content_categories_parent_category_id_content_categories"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_categories")),
        sa.UniqueConstraint("slug", name="uq_content_categories_slug"),
        sa.UniqueConstraint("name", name="uq_content_categories_name"),
    )
    op.create_index(
        "ix_content_categories_parent_id",
        "content_categories",
        ["parent_category_id"],
        unique=False,
    )

    now = datetime.now(UTC)
    categories_table = sa.table(
        "content_categories",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("slug", sa.String()),
        sa.column("name", sa.String()),
        sa.column("parent_category_id", postgresql.UUID(as_uuid=True)),
        sa.column("description", sa.Text()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        categories_table,
        [
            {
                "id": uuid.uuid5(uuid.NAMESPACE_DNS, f"creatormitra.category.{slug}"),
                "slug": slug,
                "name": name,
                "parent_category_id": None,
                "description": desc,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
            for slug, name, desc in _BASELINE_CATEGORIES
        ],
    )

    # 2. creator_profiles
    op.create_table(
        "creator_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("social_account_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("import_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("username", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("profile_picture_url", sa.Text(), nullable=True),
        sa.Column("account_type", sa.String(length=32), nullable=True),
        sa.Column("followers_count", sa.BigInteger(), nullable=True),
        sa.Column("following_count", sa.BigInteger(), nullable=True),
        sa.Column("media_count", sa.Integer(), nullable=True),
        sa.Column("detected_niche", sa.String(length=128), nullable=True),
        sa.Column("detected_category", sa.String(length=128), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_source_ref", sa.String(length=128), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("license_reference", sa.String(length=255), nullable=False),
        sa.Column("data_freshness", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_creator_profiles_valid_source_type"),
        ),
        sa.CheckConstraint(
            "account_type IS NULL OR account_type IN "
            "('creator', 'business', 'personal', 'unknown')",
            name=op.f("ck_creator_profiles_valid_account_type"),
        ),
        sa.CheckConstraint(
            "followers_count IS NULL OR followers_count >= 0",
            name=op.f("ck_creator_profiles_non_negative_followers_count"),
        ),
        sa.CheckConstraint(
            "following_count IS NULL OR following_count >= 0",
            name=op.f("ck_creator_profiles_non_negative_following_count"),
        ),
        sa.CheckConstraint(
            "media_count IS NULL OR media_count >= 0",
            name=op.f("ck_creator_profiles_non_negative_media_count"),
        ),
        sa.ForeignKeyConstraint(
            ["import_job_id"],
            ["data_import_jobs.id"],
            name=op.f("fk_creator_profiles_import_job_id_data_import_jobs"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_creator_profiles_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["social_account_id"],
            ["social_accounts.id"],
            name=op.f("fk_creator_profiles_social_account_id_social_accounts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_creator_profiles_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creator_profiles")),
        sa.UniqueConstraint(
            "owner_user_id",
            "source_type",
            "username",
            name="uq_creator_profiles_owner_source_username",
        ),
    )
    op.create_index(
        "ix_creator_profiles_owner_user_id",
        "creator_profiles",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_creator_profiles_owner_source",
        "creator_profiles",
        ["owner_user_id", "source_type"],
        unique=False,
    )
    op.create_index(
        "ix_creator_profiles_social_account_id",
        "creator_profiles",
        ["social_account_id"],
        unique=False,
    )
    op.create_index(
        "ix_creator_profiles_source_id",
        "creator_profiles",
        ["source_id"],
        unique=False,
    )

    # 3. creator_categories
    op.create_table(
        "creator_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("confidence_score", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_source_ref", sa.String(length=128), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("license_reference", sa.String(length=255), nullable=False),
        sa.Column("data_freshness", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_creator_categories_valid_source_type"),
        ),
        sa.CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name=op.f("ck_creator_categories_valid_confidence_score"),
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["content_categories.id"],
            name=op.f("fk_creator_categories_category_id_content_categories"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_creator_categories_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_creator_categories_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_creator_categories_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creator_categories")),
        sa.UniqueConstraint(
            "creator_profile_id",
            "category_id",
            name="uq_creator_categories_profile_category",
        ),
    )
    op.create_index(
        "ix_creator_categories_owner_user_id",
        "creator_categories",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_creator_categories_profile_id",
        "creator_categories",
        ["creator_profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_creator_categories_category_id",
        "creator_categories",
        ["category_id"],
        unique=False,
    )
    op.create_index(
        "uq_creator_categories_single_primary",
        "creator_categories",
        ["creator_profile_id"],
        unique=True,
        postgresql_where=sa.text("is_primary IS TRUE"),
    )

    # 4. creator_media
    op.create_table(
        "creator_media",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("external_media_id", sa.String(length=128), nullable=True),
        sa.Column("shortcode", sa.String(length=64), nullable=True),
        sa.Column("dedup_key", sa.String(length=128), nullable=False),
        sa.Column("media_type", sa.String(length=32), nullable=False),
        sa.Column("media_product_type", sa.String(length=32), nullable=True),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("hashtags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("permalink", sa.Text(), nullable=True),
        sa.Column("video_duration_seconds", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_source_ref", sa.String(length=128), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("license_reference", sa.String(length=255), nullable=False),
        sa.Column("data_freshness", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_creator_media_valid_source_type"),
        ),
        sa.CheckConstraint(
            "media_type IN ('IMAGE', 'VIDEO', 'CAROUSEL_ALBUM')",
            name=op.f("ck_creator_media_valid_media_type"),
        ),
        sa.CheckConstraint(
            "media_product_type IS NULL OR media_product_type IN ('FEED', 'REELS', 'STORY', 'AD')",
            name=op.f("ck_creator_media_valid_media_product_type"),
        ),
        sa.CheckConstraint(
            "video_duration_seconds IS NULL OR video_duration_seconds >= 0",
            name=op.f("ck_creator_media_non_negative_duration"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_creator_media_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["import_job_id"],
            ["data_import_jobs.id"],
            name=op.f("fk_creator_media_import_job_id_data_import_jobs"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_creator_media_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_creator_media_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creator_media")),
        sa.UniqueConstraint(
            "creator_profile_id",
            "source_type",
            "dedup_key",
            name="uq_creator_media_profile_source_dedup",
        ),
    )
    op.create_index(
        "uq_creator_media_owner_source_external_id",
        "creator_media",
        ["owner_user_id", "source_type", "external_media_id"],
        unique=True,
        postgresql_where=sa.text("external_media_id IS NOT NULL"),
    )
    op.create_index(
        "ix_creator_media_owner_user_id",
        "creator_media",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_creator_media_owner_source",
        "creator_media",
        ["owner_user_id", "source_type"],
        unique=False,
    )
    op.create_index(
        "ix_creator_media_profile_published",
        "creator_media",
        ["creator_profile_id", "published_at"],
        unique=False,
    )
    op.create_index(
        "ix_creator_media_source_id",
        "creator_media",
        ["source_id"],
        unique=False,
    )

    # 5. media_metrics
    op.create_table(
        "media_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("media_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("views", sa.BigInteger(), nullable=True),
        sa.Column("reach", sa.BigInteger(), nullable=True),
        sa.Column("likes", sa.BigInteger(), nullable=True),
        sa.Column("comments", sa.BigInteger(), nullable=True),
        sa.Column("shares", sa.BigInteger(), nullable=True),
        sa.Column("saves", sa.BigInteger(), nullable=True),
        sa.Column("total_interactions", sa.BigInteger(), nullable=True),
        sa.Column("engagement_rate_by_reach", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("save_rate", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("availability_notes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_source_ref", sa.String(length=128), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("license_reference", sa.String(length=255), nullable=False),
        sa.Column("data_freshness", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_media_metrics_valid_source_type"),
        ),
        sa.CheckConstraint(
            "source_type != 'public_research' OR "
            "(reach IS NULL AND saves IS NULL AND total_interactions IS NULL)",
            name=op.f("ck_media_metrics_no_private_insights_in_public_research"),
        ),
        sa.CheckConstraint(
            "views IS NULL OR views >= 0",
            name=op.f("ck_media_metrics_non_negative_views"),
        ),
        sa.CheckConstraint(
            "reach IS NULL OR reach >= 0",
            name=op.f("ck_media_metrics_non_negative_reach"),
        ),
        sa.CheckConstraint(
            "likes IS NULL OR likes >= 0",
            name=op.f("ck_media_metrics_non_negative_likes"),
        ),
        sa.CheckConstraint(
            "comments IS NULL OR comments >= 0",
            name=op.f("ck_media_metrics_non_negative_comments"),
        ),
        sa.CheckConstraint(
            "shares IS NULL OR shares >= 0",
            name=op.f("ck_media_metrics_non_negative_shares"),
        ),
        sa.CheckConstraint(
            "saves IS NULL OR saves >= 0",
            name=op.f("ck_media_metrics_non_negative_saves"),
        ),
        sa.CheckConstraint(
            "total_interactions IS NULL OR total_interactions >= 0",
            name=op.f("ck_media_metrics_non_negative_total_interactions"),
        ),
        sa.CheckConstraint(
            "engagement_rate_by_reach IS NULL OR engagement_rate_by_reach >= 0",
            name=op.f("ck_media_metrics_non_negative_engagement_rate"),
        ),
        sa.CheckConstraint(
            "save_rate IS NULL OR save_rate >= 0",
            name=op.f("ck_media_metrics_non_negative_save_rate"),
        ),
        sa.ForeignKeyConstraint(
            ["media_id"],
            ["creator_media.id"],
            name=op.f("fk_media_metrics_media_id_creator_media"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_media_metrics_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_media_metrics_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_metrics")),
        sa.UniqueConstraint("media_id", name="uq_media_metrics_media_id"),
    )
    op.create_index(
        "ix_media_metrics_owner_user_id",
        "media_metrics",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_media_metrics_owner_source",
        "media_metrics",
        ["owner_user_id", "source_type"],
        unique=False,
    )
    op.create_index(
        "ix_media_metrics_source_id",
        "media_metrics",
        ["source_id"],
        unique=False,
    )

    # 6. performance_history
    op.create_table(
        "performance_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("media_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("followers_count", sa.BigInteger(), nullable=True),
        sa.Column("views", sa.BigInteger(), nullable=True),
        sa.Column("reach", sa.BigInteger(), nullable=True),
        sa.Column("likes", sa.BigInteger(), nullable=True),
        sa.Column("comments", sa.BigInteger(), nullable=True),
        sa.Column("shares", sa.BigInteger(), nullable=True),
        sa.Column("saves", sa.BigInteger(), nullable=True),
        sa.Column("total_interactions", sa.BigInteger(), nullable=True),
        sa.Column("engagement_rate_by_reach", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_source_ref", sa.String(length=128), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("license_reference", sa.String(length=255), nullable=False),
        sa.Column("data_freshness", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name=op.f("ck_performance_history_valid_source_type"),
        ),
        sa.CheckConstraint(
            "source_type != 'public_research' OR "
            "(reach IS NULL AND saves IS NULL AND total_interactions IS NULL)",
            name=op.f("ck_performance_history_no_private_insights_in_public_research"),
        ),
        sa.CheckConstraint(
            "followers_count IS NULL OR followers_count >= 0",
            name=op.f("ck_performance_history_non_negative_followers_count"),
        ),
        sa.CheckConstraint(
            "views IS NULL OR views >= 0",
            name=op.f("ck_performance_history_non_negative_views"),
        ),
        sa.CheckConstraint(
            "reach IS NULL OR reach >= 0",
            name=op.f("ck_performance_history_non_negative_reach"),
        ),
        sa.CheckConstraint(
            "likes IS NULL OR likes >= 0",
            name=op.f("ck_performance_history_non_negative_likes"),
        ),
        sa.CheckConstraint(
            "comments IS NULL OR comments >= 0",
            name=op.f("ck_performance_history_non_negative_comments"),
        ),
        sa.CheckConstraint(
            "shares IS NULL OR shares >= 0",
            name=op.f("ck_performance_history_non_negative_shares"),
        ),
        sa.CheckConstraint(
            "saves IS NULL OR saves >= 0",
            name=op.f("ck_performance_history_non_negative_saves"),
        ),
        sa.CheckConstraint(
            "total_interactions IS NULL OR total_interactions >= 0",
            name=op.f("ck_performance_history_non_negative_total_interactions"),
        ),
        sa.CheckConstraint(
            "engagement_rate_by_reach IS NULL OR engagement_rate_by_reach >= 0",
            name=op.f("ck_performance_history_non_negative_engagement_rate"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_performance_history_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["media_id"],
            ["creator_media.id"],
            name=op.f("fk_performance_history_media_id_creator_media"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_performance_history_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_performance_history_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_performance_history")),
    )
    op.create_index(
        "uq_performance_history_media_date_source",
        "performance_history",
        ["media_id", "snapshot_date", "source_type"],
        unique=True,
        postgresql_where=sa.text("media_id IS NOT NULL"),
    )
    op.create_index(
        "uq_performance_history_profile_date_source",
        "performance_history",
        ["creator_profile_id", "snapshot_date", "source_type"],
        unique=True,
        postgresql_where=sa.text("media_id IS NULL"),
    )
    op.create_index(
        "ix_performance_history_owner_user_id",
        "performance_history",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_performance_history_profile_date",
        "performance_history",
        ["creator_profile_id", "snapshot_date"],
        unique=False,
    )
    op.create_index(
        "ix_performance_history_owner_source",
        "performance_history",
        ["owner_user_id", "source_type"],
        unique=False,
    )
    op.create_index(
        "ix_performance_history_source_id",
        "performance_history",
        ["source_id"],
        unique=False,
    )

    # 7. audience_insights
    op.create_table(
        "audience_insights",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("social_account_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metric_name", sa.String(length=64), nullable=False),
        sa.Column("breakdown_type", sa.String(length=32), nullable=False),
        sa.Column("breakdown_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("availability_status", sa.String(length=32), nullable=False),
        sa.Column("period", sa.String(length=32), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_source_ref", sa.String(length=128), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("license_reference", sa.String(length=255), nullable=False),
        sa.Column("data_freshness", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api')",
            name=op.f("ck_audience_insights_valid_source_type"),
        ),
        sa.CheckConstraint(
            "breakdown_type IN ('age_gender', 'country', 'city', 'online_followers', 'locale')",
            name=op.f("ck_audience_insights_valid_breakdown_type"),
        ),
        sa.CheckConstraint(
            "availability_status IN "
            "('available', 'insufficient_followers', 'permission_missing', 'unavailable')",
            name=op.f("ck_audience_insights_valid_availability_status"),
        ),
        sa.ForeignKeyConstraint(
            ["creator_profile_id"],
            ["creator_profiles.id"],
            name=op.f("fk_audience_insights_creator_profile_id_creator_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_audience_insights_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["social_account_id"],
            ["social_accounts.id"],
            name=op.f("fk_audience_insights_social_account_id_social_accounts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_audience_insights_source_id_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audience_insights")),
        sa.UniqueConstraint(
            "creator_profile_id",
            "metric_name",
            "breakdown_type",
            "period",
            "source_type",
            name="uq_audience_insights_profile_metric_breakdown_period_source",
        ),
    )
    op.create_index(
        "ix_audience_insights_owner_user_id",
        "audience_insights",
        ["owner_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_audience_insights_profile_metric",
        "audience_insights",
        ["creator_profile_id", "metric_name", "breakdown_type"],
        unique=False,
    )
    op.create_index(
        "ix_audience_insights_social_account_id",
        "audience_insights",
        ["social_account_id"],
        unique=False,
    )
    op.create_index(
        "ix_audience_insights_source_id",
        "audience_insights",
        ["source_id"],
        unique=False,
    )

    # 8. Mandatory Stage 3B / REV-04 inline RLS + Data API lockdown + runtime role policies
    for tbl in _ALL_NEW_TABLES:
        op.execute(sa.text(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY"))

    table_csv = ", ".join(f"public.{t}" for t in _ALL_NEW_TABLES)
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

    tenant_csv = ", ".join(f"public.{t}" for t in _TENANT_TABLES)
    op.execute(
        sa.text(
            f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                    GRANT SELECT ON public.content_categories TO creatormitra_app;
                    GRANT SELECT, INSERT, UPDATE, DELETE ON {tenant_csv} TO creatormitra_app;

                    DROP POLICY IF EXISTS content_categories_active_read
                        ON public.content_categories;
                    CREATE POLICY content_categories_active_read
                        ON public.content_categories
                        FOR SELECT TO creatormitra_app
                        USING (is_active = TRUE);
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
    """Drop Creator Data Foundation policies, grants, indexes, and tables cleanly back to 0004."""
    table_csv = ", ".join(f"public.{t}" for t in _ALL_NEW_TABLES)
    policy_drops = "\n".join(
        f"DROP POLICY IF EXISTS {tbl}_owner_all ON public.{tbl};" for tbl in _TENANT_TABLES
    )
    op.execute(
        sa.text(
            f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app') THEN
                    DROP POLICY IF EXISTS content_categories_active_read
                        ON public.content_categories;
                    {policy_drops}
                    REVOKE ALL ON TABLE {table_csv} FROM creatormitra_app;
                END IF;
            END $$;
            """
        )
    )

    for tbl in (
        "audience_insights",
        "performance_history",
        "media_metrics",
        "creator_media",
        "creator_categories",
        "creator_profiles",
        "content_categories",
    ):
        op.drop_table(tbl)
