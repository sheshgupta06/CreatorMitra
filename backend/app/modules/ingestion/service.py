"""Orchestration service for Data Collection Engine uploads, jobs, and source discovery."""

import math
import uuid
from datetime import UTC, datetime
from typing import Literal, cast

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.core import DataImportJob, DataSource
from app.modules.analytics.repository import AnalyticsRepository
from app.modules.creators.repository import CreatorRepository
from app.modules.ingestion.connectors import list_source_capabilities
from app.modules.ingestion.repository import ImportJobRepository
from app.modules.ingestion.schemas import (
    DataSourcesResponse,
    DbSourceType,
    ImportJobListResponse,
    ImportJobSummary,
    IngestionBatchResult,
    IngestionUploadResponse,
    SyntheticDemoDatasetResponse,
    VerifiedDataSourceSummary,
    map_domain_provenance_to_db_source_type,
)
from app.modules.ingestion.synthetic_demo import build_synthetic_demo_dataset
from app.modules.ingestion.validation import (
    build_sanitized_error_summary,
    normalize_and_validate_dataset,
    parse_csv_payload,
    parse_json_payload,
    validate_and_sanitize_filename,
    validate_raw_upload_bytes,
)
from app.modules.media.repository import MediaRepository
from app.schemas.common import PaginationMeta

logger = get_logger(__name__)


def _to_job_summary(job: DataImportJob) -> ImportJobSummary:
    return ImportJobSummary(
        id=job.id,
        data_source_id=job.data_source_id,
        file_format=cast(Literal["csv", "json", "api_sync"], job.file_format),
        status=cast(Literal["queued", "processing", "completed", "failed"], job.status),
        rows_total=job.rows_total,
        rows_accepted=job.rows_accepted,
        rows_rejected=job.rows_rejected,
        error_summary_json=job.error_summary_json,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


class IngestionService:
    """Coordinates tenant-isolated upload parsing, validation, job tracking, and demo access."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings if settings is not None else get_settings()

    async def process_upload(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        filename: str,
        raw_bytes: bytes,
        content_type: str | None = None,
        declared_format: Literal["csv", "json"] | None = None,
        data_source_id: uuid.UUID | None = None,
    ) -> IngestionUploadResponse:
        """Validate, normalize, deduplicate, and record a user CSV/JSON import job under RLS."""
        safe_name, file_format = validate_and_sanitize_filename(
            filename,
            declared_format=declared_format,
        )
        decoded_text = validate_raw_upload_bytes(
            raw_bytes,
            content_type=content_type,
            file_format=file_format,
            max_bytes=self._settings.ingestion_max_upload_bytes,
        )

        repo = ImportJobRepository(db)
        db_source_type = map_domain_provenance_to_db_source_type("user_upload")

        if data_source_id is not None:
            data_source = await repo.get_verified_source_by_id(
                data_source_id,
                expected_source_type=db_source_type,
            )
            if data_source is None:
                raise AppException(
                    code="DATA_SOURCE_NOT_FOUND",
                    message="Requested verified 'user_upload' data source was not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
        else:
            data_source = await repo.get_default_verified_source(db_source_type)
            if data_source is None:
                raise AppException(
                    code="DATA_SOURCE_NOT_CONFIGURED",
                    message=(
                        "No verified 'user_upload' data source is registered in data_sources."
                    ),
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        job = await repo.create_for_owner(
            owner_user_id=owner_user_id,
            data_source_id=data_source.id,
            file_format=file_format,
            s3_object_key=None,
        )
        await repo.mark_processing(job)

        try:
            if file_format == "csv":
                raw_profile, raw_rows = parse_csv_payload(
                    decoded_text,
                    max_rows=self._settings.ingestion_max_rows,
                )
            else:
                raw_profile, raw_rows = parse_json_payload(
                    decoded_text,
                    max_rows=self._settings.ingestion_max_rows,
                )

            batch = normalize_and_validate_dataset(
                raw_rows,
                source_type="user_upload",
                raw_profile=raw_profile,
                max_rows=self._settings.ingestion_max_rows,
            )
        except AppException as exc:
            await repo.mark_failed(
                job,
                error_summary_json={"code": exc.code, "message": exc.message},
            )
            logger.warning(
                "ingestion_upload_failed",
                job_id=str(job.id),
                owner_user_id=str(owner_user_id),
                file_format=file_format,
                error_code=exc.code,
            )
            raise

        error_summary = build_sanitized_error_summary(batch.quality)
        if batch.quality.rows_accepted == 0:
            await repo.mark_failed(
                job,
                rows_total=batch.quality.rows_total,
                rows_accepted=0,
                rows_rejected=batch.quality.rows_rejected,
                error_summary_json=error_summary,
            )
        else:
            await self._persist_normalized_batch(
                db,
                owner_user_id=owner_user_id,
                data_source=data_source,
                job=job,
                batch=batch,
            )
            await repo.mark_completed(
                job,
                rows_total=batch.quality.rows_total,
                rows_accepted=batch.quality.rows_accepted,
                rows_rejected=batch.quality.rows_rejected,
                error_summary_json=error_summary,
            )

        logger.info(
            "ingestion_upload_processed",
            job_id=str(job.id),
            owner_user_id=str(owner_user_id),
            file_name=safe_name,
            file_format=file_format,
            source_type="user_upload",
            job_status=job.status,
            rows_total=job.rows_total,
            rows_accepted=job.rows_accepted,
            rows_rejected=job.rows_rejected,
            duplicate_rows_skipped=batch.quality.duplicate_rows_skipped,
        )

        return IngestionUploadResponse(
            job=_to_job_summary(job),
            provenance="user_upload",
            db_source_type=db_source_type,
            is_synthetic=False,
            quality=batch.quality,
            profile=batch.profile,
            records_preview=batch.records[:20],
        )

    async def _persist_normalized_batch(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        data_source: DataSource,
        job: DataImportJob,
        batch: IngestionBatchResult,
    ) -> None:
        """Persist accepted upload profile, media, metrics, and history with full provenance."""
        now = datetime.now(UTC)
        collected_at = batch.profile.collected_at if batch.profile is not None else now
        username = (
            batch.profile.username
            if batch.profile is not None
            else f"upload_{str(owner_user_id)[:8]}"
        )
        creator_repo = CreatorRepository(db)
        profile = await creator_repo.upsert_profile(
            owner_user_id=owner_user_id,
            username=username,
            source_type="user_upload",
            source_id=data_source.id,
            license_reference=data_source.license_reference,
            data_freshness="user_uploaded_snapshot",
            collected_at=collected_at,
            import_job_id=job.id,
            external_source_ref=str(job.id),
            display_name=batch.profile.display_name if batch.profile is not None else None,
            bio=batch.profile.bio if batch.profile is not None else None,
            followers_count=batch.profile.followers_count if batch.profile is not None else None,
            following_count=batch.profile.following_count if batch.profile is not None else None,
            media_count=batch.profile.media_count if batch.profile is not None else None,
        )

        media_repo = MediaRepository(db)
        analytics_repo = AnalyticsRepository(db)
        for rec in batch.records:
            media = await media_repo.upsert_media_with_metrics(
                owner_user_id=owner_user_id,
                creator_profile_id=profile.id,
                import_job_id=job.id,
                source_type="user_upload",
                source_id=data_source.id,
                license_reference=data_source.license_reference,
                data_freshness="user_uploaded_snapshot",
                collected_at=collected_at,
                dedup_key=rec.dedup_key,
                external_media_id=rec.external_media_id,
                external_source_ref=rec.external_media_id or rec.dedup_key,
                shortcode=rec.shortcode,
                media_type=rec.media_type,
                media_product_type=rec.media_product_type,
                caption=rec.caption,
                hashtags=rec.hashtags,
                permalink=rec.permalink,
                video_duration_seconds=rec.video_duration_seconds,
                published_at=rec.published_at,
                views=rec.metrics.views,
                reach=rec.metrics.reach,
                likes=rec.metrics.likes,
                comments=rec.metrics.comments,
                shares=rec.metrics.shares,
                saves=rec.metrics.saves,
                total_interactions=rec.metrics.total_interactions,
                engagement_rate_by_reach=rec.metrics.engagement_rate_by_reach,
                save_rate=rec.metrics.save_rate,
                availability_notes=rec.metrics.availability_notes,
            )
            await analytics_repo.record_media_snapshot(
                owner_user_id=owner_user_id,
                creator_profile_id=profile.id,
                media_id=media.id,
                snapshot_date=rec.published_at.date(),
                source_type="user_upload",
                source_id=data_source.id,
                license_reference=data_source.license_reference,
                data_freshness="user_uploaded_snapshot",
                collected_at=collected_at,
                external_source_ref=rec.external_media_id or rec.dedup_key,
                views=rec.metrics.views,
                reach=rec.metrics.reach,
                likes=rec.metrics.likes,
                comments=rec.metrics.comments,
                shares=rec.metrics.shares,
                saves=rec.metrics.saves,
                total_interactions=rec.metrics.total_interactions,
                engagement_rate_by_reach=rec.metrics.engagement_rate_by_reach,
            )

    async def list_jobs(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> ImportJobListResponse:
        """Return paginated list of import jobs belonging solely to `owner_user_id`."""
        repo = ImportJobRepository(db)
        jobs, total_items = await repo.list_for_owner_paginated(
            owner_user_id,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        return ImportJobListResponse(
            items=[_to_job_summary(job) for job in jobs],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total_items,
                total_pages=total_pages,
            ),
        )

    async def get_job(
        self,
        db: AsyncSession,
        *,
        job_id: uuid.UUID,
        owner_user_id: uuid.UUID,
    ) -> ImportJobSummary:
        """Return single import job strictly scoped to `owner_user_id`."""
        repo = ImportJobRepository(db)
        job = await repo.get_for_owner(job_id=job_id, owner_user_id=owner_user_id)
        if job is None:
            raise AppException(
                code="JOB_NOT_FOUND",
                message="Import job was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return _to_job_summary(job)

    def get_synthetic_demo(self) -> SyntheticDemoDatasetResponse:
        """Return explicitly isolated synthetic demonstration data."""
        return build_synthetic_demo_dataset()

    async def list_sources(self, db: AsyncSession) -> DataSourcesResponse:
        """Return verified registered data sources and connector capabilities."""
        repo = ImportJobRepository(db)
        verified = await repo.list_verified_sources()
        return DataSourcesResponse(
            capabilities=list_source_capabilities(),
            verified_sources=[
                VerifiedDataSourceSummary(
                    id=src.id,
                    name=src.name,
                    source_type=cast(DbSourceType, src.source_type),
                    license_reference=src.license_reference,
                    audit_status="verified",
                )
                for src in verified
            ],
        )
