"""Authenticated, CSRF-protected Data Collection Engine API routes."""

import json
import uuid
from email.parser import BytesParser
from email.policy import default as email_policy
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.modules.ingestion.schemas import (
    DataSourcesResponse,
    ImportJobListResponse,
    ImportJobSummary,
    IngestionUploadResponse,
    JsonUploadEnvelope,
    SyntheticDemoDatasetResponse,
)
from app.modules.ingestion.service import IngestionService

router = APIRouter(tags=["ingestion"])


async def _read_bounded_body(request: Request, *, max_stream_bytes: int) -> bytes:
    """Stream request body up to `max_stream_bytes`, failing closed on oversized payloads."""
    raw_content_length = request.headers.get("Content-Length")
    if raw_content_length:
        try:
            declared_len = int(raw_content_length)
        except ValueError as exc:
            raise AppException(
                code="INVALID_CONTENT_LENGTH",
                message="Invalid Content-Length header.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc
        if declared_len > max_stream_bytes:
            raise AppException(
                code="UPLOAD_TOO_LARGE",
                message="Uploaded payload exceeds maximum allowed size.",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            )

    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > max_stream_bytes:
            raise AppException(
                code="UPLOAD_TOO_LARGE",
                message="Uploaded payload exceeds maximum allowed size.",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _extract_multipart_upload(
    body: bytes,
    raw_content_type: str,
) -> tuple[str, bytes, str | None, Literal["csv", "json"] | None, uuid.UUID | None]:
    """Parse multipart/form-data safely using stdlib MIME parser without extra dependencies."""
    header_prefix = (
        f"Content-Type: {raw_content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
    )
    message = BytesParser(policy=email_policy).parsebytes(header_prefix + body)
    if not message.is_multipart():
        raise AppException(
            code="INVALID_MULTIPART_REQUEST",
            message="Malformed multipart/form-data upload payload.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    filename: str | None = None
    file_bytes: bytes | None = None
    part_content_type: str | None = None
    declared_format: Literal["csv", "json"] | None = None
    data_source_id: uuid.UUID | None = None

    for part in message.iter_parts():
        field_name = part.get_param("name", header="content-disposition")
        part_filename = part.get_filename()
        payload = part.get_payload(decode=True)
        raw_bytes = payload if isinstance(payload, bytes) else b""

        if field_name == "file" or (part_filename is not None and file_bytes is None):
            filename = part_filename
            file_bytes = raw_bytes
            part_content_type = part.get_content_type()
        elif field_name == "file_format":
            val = raw_bytes.decode("utf-8", errors="ignore").strip().lower()
            if val in {"csv", "json"}:
                declared_format = val  # type: ignore[assignment]
            elif val:
                raise AppException(
                    code="UNSUPPORTED_FILE_TYPE",
                    message="file_format must be 'csv' or 'json'.",
                    status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                )
        elif field_name == "data_source_id":
            val = raw_bytes.decode("utf-8", errors="ignore").strip()
            if val:
                try:
                    data_source_id = uuid.UUID(val)
                except ValueError as exc:
                    raise AppException(
                        code="INVALID_DATA_SOURCE_ID",
                        message="data_source_id must be a valid UUID.",
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    ) from exc

    if filename is None or file_bytes is None:
        raise AppException(
            code="MISSING_UPLOAD_FILE",
            message="Multipart form must include a 'file' part with a filename.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return filename, file_bytes, part_content_type, declared_format, data_source_id


def _extract_json_upload(
    body: bytes,
    query_filename: str | None,
    header_filename: str | None,
    query_data_source_id: uuid.UUID | None,
) -> tuple[str, bytes, str, Literal["csv", "json"] | None, uuid.UUID | None]:
    """Support structured `{filename, file_format, content}` envelope or raw JSON dataset."""
    try:
        parsed: Any = json.loads(body.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AppException(
            code="INVALID_JSON",
            message="Request body must be valid UTF-8 JSON.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc

    if (
        isinstance(parsed, dict)
        and "filename" in parsed
        and "file_format" in parsed
        and "content" in parsed
    ):
        try:
            envelope = JsonUploadEnvelope.model_validate(parsed)
        except ValidationError as exc:
            raise AppException(
                code="VALIDATION_ERROR",
                message="Invalid JSON upload envelope.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                details={"errors": exc.errors()},
            ) from exc

        if isinstance(envelope.content, str):
            raw_bytes = envelope.content.encode("utf-8")
        else:
            raw_bytes = json.dumps(envelope.content).encode("utf-8")
        mime = "text/csv" if envelope.file_format == "csv" else "application/json"
        return (
            envelope.filename,
            raw_bytes,
            mime,
            envelope.file_format,
            envelope.data_source_id or query_data_source_id,
        )

    resolved_name = query_filename or header_filename or "upload.json"
    return resolved_name, body, "application/json", "json", query_data_source_id


@router.post(
    "/uploads/import",
    response_model=IngestionUploadResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_request)],
    summary="Upload and normalize creator CSV/JSON dataset",
)
async def import_creator_dataset(
    request: Request,
    filename: Annotated[str | None, Query(max_length=255)] = None,
    data_source_id: Annotated[uuid.UUID | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> IngestionUploadResponse:
    """Ingest, validate, normalize, and record a user CSV or JSON creator dataset under RLS."""
    principal, db = auth_ctx
    raw_content_type = request.headers.get("Content-Type", "")
    base_mime = raw_content_type.split(";", 1)[0].strip().lower()
    overhead = 65536 if base_mime == "multipart/form-data" else 0
    body = await _read_bounded_body(
        request,
        max_stream_bytes=settings.ingestion_max_upload_bytes + overhead,
    )

    header_filename = request.headers.get("X-File-Name")
    declared_format: Literal["csv", "json"] | None = None
    part_content_type: str | None = base_mime or None
    resolved_source_id = data_source_id

    if base_mime == "multipart/form-data":
        resolved_name, raw_bytes, part_content_type, declared_format, mp_source_id = (
            _extract_multipart_upload(body, raw_content_type)
        )
        if mp_source_id is not None:
            resolved_source_id = mp_source_id
    elif base_mime == "application/json":
        resolved_name, raw_bytes, part_content_type, declared_format, resolved_source_id = (
            _extract_json_upload(body, filename, header_filename, resolved_source_id)
        )
    elif base_mime in {"text/csv", "application/csv", "text/plain"}:
        resolved_name = filename or header_filename or "upload.csv"
        raw_bytes = body
    else:
        raise AppException(
            code="UNSUPPORTED_MEDIA_TYPE",
            message=(
                "Unsupported Content-Type. Use multipart/form-data, application/json, or text/csv."
            ),
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )

    service = IngestionService(settings=settings)
    result = await service.process_upload(
        db,
        owner_user_id=principal.user_id,
        filename=resolved_name,
        raw_bytes=raw_bytes,
        content_type=part_content_type,
        declared_format=declared_format,
        data_source_id=resolved_source_id,
    )
    await db.commit()
    return result


@router.get(
    "/uploads/jobs",
    response_model=ImportJobListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's import jobs",
)
async def list_upload_jobs(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> ImportJobListResponse:
    """Return paginated data import jobs belonging solely to the authenticated user."""
    principal, db = auth_ctx
    service = IngestionService(settings=settings)
    return await service.list_jobs(
        db,
        owner_user_id=principal.user_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=ImportJobSummary,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated user's import job status",
)
async def get_import_job_status(
    job_id: uuid.UUID,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> ImportJobSummary:
    """Fetch a single import job strictly scoped to the authenticated owner."""
    principal, db = auth_ctx
    service = IngestionService(settings=settings)
    return await service.get_job(
        db,
        job_id=job_id,
        owner_user_id=principal.user_id,
    )


@router.get(
    "/ingestion/demo-dataset",
    response_model=SyntheticDemoDatasetResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch explicitly labeled synthetic demonstration dataset",
)
async def get_synthetic_demo_dataset(
    _auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> SyntheticDemoDatasetResponse:
    """Serve isolated synthetic demo data clearly distinguished from real user/API metrics."""
    service = IngestionService(settings=settings)
    return service.get_synthetic_demo()


@router.get(
    "/ingestion/sources",
    response_model=DataSourcesResponse,
    status_code=status.HTTP_200_OK,
    summary="List verified data sources and ingestion connector readiness",
)
async def list_ingestion_sources(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> DataSourcesResponse:
    """List verified `data_sources` visible via RLS alongside source adapter readiness."""
    _principal, db = auth_ctx
    service = IngestionService(settings=settings)
    return await service.list_sources(db)
