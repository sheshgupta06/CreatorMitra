"""Provider abstraction isolating CSV/JSON, synthetic demo, and future Meta API sources."""

from typing import Protocol

from fastapi import status

from app.core.exceptions import AppException
from app.modules.ingestion.schemas import (
    DbSourceType,
    ProvenanceSource,
    SourceCapabilitySummary,
    map_domain_provenance_to_db_source_type,
)


class IngestionSourceAdapter(Protocol):
    """Contract implemented by each data collection source adapter."""

    @property
    def source_type(self) -> ProvenanceSource:
        """Canonical domain provenance identifier."""

    @property
    def db_source_type(self) -> DbSourceType:
        """Database `data_sources.source_type` enum identifier."""

    @property
    def is_enabled(self) -> bool:
        """Whether this source adapter is active in the current milestone."""

    def describe(self) -> SourceCapabilitySummary:
        """Return safe capability metadata for API discovery."""


class UserUploadAdapter:
    """Active Milestone 1 adapter for authenticated user CSV/JSON uploads."""

    source_type: ProvenanceSource = "user_upload"
    db_source_type: DbSourceType = map_domain_provenance_to_db_source_type("user_upload")
    is_enabled: bool = True

    def describe(self) -> SourceCapabilitySummary:
        return SourceCapabilitySummary(
            provenance=self.source_type,
            db_source_type=self.db_source_type,
            enabled=True,
            reason=None,
        )


class SyntheticDemoAdapter:
    """Active Milestone 1 adapter serving explicitly isolated synthetic demonstration data."""

    source_type: ProvenanceSource = "synthetic_demo"
    db_source_type: DbSourceType = map_domain_provenance_to_db_source_type("synthetic_demo")
    is_enabled: bool = True

    def describe(self) -> SourceCapabilitySummary:
        return SourceCapabilitySummary(
            provenance=self.source_type,
            db_source_type=self.db_source_type,
            enabled=True,
            reason=None,
        )


class FutureInstagramApiAdapter:
    """Deferred adapter placeholder for Meta Unified Login / Graph API ingestion."""

    source_type: ProvenanceSource = "instagram_api"
    db_source_type: DbSourceType = map_domain_provenance_to_db_source_type("instagram_api")
    is_enabled: bool = False
    disabled_reason: str = (
        "Deferred until Option 1 authentication, Meta Unified Login multi-user compatibility "
        "verification, and Meta App Review (including instagram_manage_insights) are completed."
    )

    def describe(self) -> SourceCapabilitySummary:
        return SourceCapabilitySummary(
            provenance=self.source_type,
            db_source_type=self.db_source_type,
            enabled=False,
            reason=self.disabled_reason,
        )

    async def fetch_creator_snapshot(self) -> None:
        """Fail closed when invoked prior to Meta OAuth & App Review authorization."""
        raise AppException(
            code="INTEGRATION_NOT_ENABLED",
            message=self.disabled_reason,
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
        )


def list_source_capabilities() -> list[SourceCapabilitySummary]:
    """Return runtime capability statuses for all ingestion provenance channels."""
    adapters: tuple[IngestionSourceAdapter, ...] = (
        UserUploadAdapter(),
        SyntheticDemoAdapter(),
        FutureInstagramApiAdapter(),
    )
    return [adapter.describe() for adapter in adapters]
