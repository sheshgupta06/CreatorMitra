"""Owner-scoped repository for data_import_jobs and verified data_sources."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import DataImportJob, DataSource


class ImportJobRepository:
    """Repository enforcing mandatory owner_user_id scoping on every query and mutation."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_for_owner(
        self,
        *,
        owner_user_id: uuid.UUID,
        data_source_id: uuid.UUID,
        file_format: str,
        s3_object_key: str | None = None,
    ) -> DataImportJob:
        """Create an import job owned strictly by the verified server-side user ID."""
        job = DataImportJob(
            owner_user_id=owner_user_id,
            data_source_id=data_source_id,
            file_format=file_format,
            s3_object_key=s3_object_key,
            status="queued",
        )
        self.db.add(job)
        await self.db.flush()
        return job

    async def list_for_owner(self, owner_user_id: uuid.UUID) -> list[DataImportJob]:
        """Return only import jobs belonging to owner_user_id."""
        result = await self.db.execute(
            select(DataImportJob)
            .where(DataImportJob.owner_user_id == owner_user_id)
            .order_by(DataImportJob.created_at.desc())
        )
        return list(result.scalars().all())

    async def list_for_owner_paginated(
        self,
        owner_user_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DataImportJob], int]:
        """Return paginated import jobs and total count strictly scoped to owner_user_id."""
        total = int(
            (
                await self.db.execute(
                    select(func.count(DataImportJob.id)).where(
                        DataImportJob.owner_user_id == owner_user_id
                    )
                )
            ).scalar_one()
        )
        offset = (page - 1) * page_size
        result = await self.db.execute(
            select(DataImportJob)
            .where(DataImportJob.owner_user_id == owner_user_id)
            .order_by(DataImportJob.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        return list(result.scalars().all()), total

    async def get_for_owner(
        self,
        job_id: uuid.UUID,
        owner_user_id: uuid.UUID,
    ) -> DataImportJob | None:
        """Fetch a single import job only if owned by owner_user_id."""
        result = await self.db.execute(
            select(DataImportJob).where(
                DataImportJob.id == job_id,
                DataImportJob.owner_user_id == owner_user_id,
            )
        )
        return result.scalar_one_or_none()

    async def mark_processing(self, job: DataImportJob) -> DataImportJob:
        """Transition queued job to processing state with UTC start timestamp."""
        job.status = "processing"
        job.started_at = datetime.now(UTC)
        await self.db.flush()
        return job

    async def mark_completed(
        self,
        job: DataImportJob,
        *,
        rows_total: int,
        rows_accepted: int,
        rows_rejected: int,
        error_summary_json: dict[str, Any] | None = None,
    ) -> DataImportJob:
        """Record final successful import counts and sanitized diagnostics."""
        job.status = "completed"
        job.rows_total = rows_total
        job.rows_accepted = rows_accepted
        job.rows_rejected = rows_rejected
        job.error_summary_json = error_summary_json
        job.completed_at = datetime.now(UTC)
        await self.db.flush()
        return job

    async def mark_failed(
        self,
        job: DataImportJob,
        *,
        rows_total: int = 0,
        rows_accepted: int = 0,
        rows_rejected: int = 0,
        error_summary_json: dict[str, Any] | None = None,
    ) -> DataImportJob:
        """Record failed import attempt with non-PII diagnostic summary."""
        job.status = "failed"
        job.rows_total = rows_total
        job.rows_accepted = rows_accepted
        job.rows_rejected = rows_rejected
        job.error_summary_json = error_summary_json
        job.completed_at = datetime.now(UTC)
        await self.db.flush()
        return job

    async def get_verified_source_by_id(
        self,
        source_id: uuid.UUID,
        *,
        expected_source_type: str | None = None,
    ) -> DataSource | None:
        """Return verified data source visible under runtime RLS."""
        stmt = select(DataSource).where(
            DataSource.id == source_id,
            DataSource.audit_status == "verified",
        )
        if expected_source_type is not None:
            stmt = stmt.where(DataSource.source_type == expected_source_type)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_default_verified_source(self, source_type: str) -> DataSource | None:
        """Return the earliest verified data source matching `source_type`."""
        result = await self.db.execute(
            select(DataSource)
            .where(
                DataSource.source_type == source_type,
                DataSource.audit_status == "verified",
            )
            .order_by(DataSource.created_at.asc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_verified_sources(self) -> list[DataSource]:
        """Return all verified data sources visible under `creatormitra_app` RLS."""
        result = await self.db.execute(
            select(DataSource)
            .where(DataSource.audit_status == "verified")
            .order_by(DataSource.created_at.asc())
        )
        return list(result.scalars().all())
