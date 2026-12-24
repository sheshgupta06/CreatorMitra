"""Secure upload validation, CSV/JSON parsing, normalization, dedup & quality scoring."""

import csv
import hashlib
import io
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from fastapi import status

from app.core.exceptions import AppException
from app.modules.ingestion.schemas import (
    DataQualityIssue,
    DataQualityReport,
    IngestionBatchResult,
    MediaProductType,
    MediaType,
    NormalizedCreatorProfile,
    NormalizedMediaRecord,
    NormalizedMetrics,
    ProvenanceSource,
)

ALLOWED_EXTENSIONS: dict[str, Literal["csv", "json"]] = {
    ".csv": "csv",
    ".json": "json",
}

ALLOWED_MIME_BY_FORMAT: dict[Literal["csv", "json"], frozenset[str]] = {
    "csv": frozenset({"text/csv", "application/csv", "application/vnd.ms-excel", "text/plain"}),
    "json": frozenset({"application/json", "text/json", "text/plain"}),
}

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

# Prohibited third-party PII or unlicensed scraper attributes per PD-009 and SECURITY.md.
PROHIBITED_PII_FIELDS = frozenset(
    {
        "email",
        "email_address",
        "commenter_email",
        "phone",
        "phone_number",
        "mobile",
        "whatsapp",
        "commenter_phone",
        "top_comments",
        "commenters",
        "commenter_avatar",
        "tagged_users",
    }
)

PRIVATE_INSIGHT_FIELDS = ("views", "reach", "shares", "saves")
METRIC_TRACKED_COLUMNS = ("views", "reach", "likes", "comments", "shares", "saves")
HASHTAG_PATTERN = re.compile(r"#([A-Za-z0-9_]{1,64})")
FILENAME_SAFE_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,180}$")

MEDIA_TYPE_ALIASES: dict[str, MediaType] = {
    "image": "IMAGE",
    "photo": "IMAGE",
    "post": "IMAGE",
    "video": "VIDEO",
    "reel": "VIDEO",
    "reels": "VIDEO",
    "carousel": "CAROUSEL_ALBUM",
    "carousel_album": "CAROUSEL_ALBUM",
}

PRODUCT_TYPE_ALIASES: dict[str, MediaProductType] = {
    "feed": "FEED",
    "reel": "REELS",
    "reels": "REELS",
    "story": "STORY",
    "stories": "STORY",
}


def validate_and_sanitize_filename(
    raw_filename: str,
    declared_format: Literal["csv", "json"] | None = None,
) -> tuple[str, Literal["csv", "json"]]:
    """Validate upload filename, block path traversal, and resolve canonical format."""
    cleaned = raw_filename.strip()
    if not cleaned or "\x00" in cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise AppException(
            code="INVALID_FILENAME",
            message="Filename contains disallowed path characters or is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    safe_name = Path(cleaned).name
    if not FILENAME_SAFE_PATTERN.fullmatch(safe_name):
        raise AppException(
            code="INVALID_FILENAME",
            message="Filename contains unsupported characters.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    suffix = Path(safe_name).suffix.lower()
    inferred_format = ALLOWED_EXTENSIONS.get(suffix)
    if inferred_format is None:
        raise AppException(
            code="UNSUPPORTED_FILE_TYPE",
            message="Only .csv and .json files are supported.",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )

    if declared_format is not None and declared_format != inferred_format:
        raise AppException(
            code="FILE_FORMAT_MISMATCH",
            message="Declared file format does not match the filename extension.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    return safe_name, inferred_format


def validate_raw_upload_bytes(
    raw_bytes: bytes,
    *,
    content_type: str | None,
    file_format: Literal["csv", "json"],
    max_bytes: int,
) -> str:
    """Enforce upload byte limits, MIME compatibility, binary rejection, and UTF-8 decoding."""
    if not raw_bytes:
        raise AppException(
            code="EMPTY_UPLOAD",
            message="Uploaded file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if len(raw_bytes) > max_bytes:
        raise AppException(
            code="UPLOAD_TOO_LARGE",
            message=f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )

    if b"\x00" in raw_bytes:
        raise AppException(
            code="INVALID_FILE_CONTENT",
            message="Binary payloads are not permitted; provide valid UTF-8 CSV or JSON.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if content_type:
        base_mime = content_type.split(";", 1)[0].strip().lower()
        allowed_mimes = ALLOWED_MIME_BY_FORMAT[file_format]
        if base_mime and base_mime not in allowed_mimes:
            raise AppException(
                code="UNSUPPORTED_MEDIA_TYPE",
                message=f"Content type '{base_mime}' is not valid for {file_format.upper()} files.",
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            )

    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppException(
            code="INVALID_FILE_ENCODING",
            message="Uploaded file must be valid UTF-8 text.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc

    if not decoded.strip():
        raise AppException(
            code="EMPTY_UPLOAD",
            message="Uploaded file contains no data records.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return decoded


def sanitize_text_cell(value: str | None, *, max_length: int = 5000) -> str | None:
    """Trim whitespace and neutralize leading spreadsheet formula characters."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.startswith(FORMULA_PREFIXES):
        cleaned = f"'{cleaned}"
    return cleaned[:max_length]


def _normalize_header_name(header: str) -> str:
    return re.sub(r"[\s\-]+", "_", header.strip().lower())


def parse_csv_payload(
    text: str,
    *,
    max_rows: int,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Parse UTF-8 CSV content into normalized raw row dictionaries."""
    stream = io.StringIO(text)
    reader = csv.DictReader(stream)
    if not reader.fieldnames:
        raise AppException(
            code="INVALID_CSV_HEADER",
            message="CSV file must include a valid header row.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    normalized_headers = [_normalize_header_name(h) for h in reader.fieldnames if h is not None]
    if not normalized_headers or any(not h for h in normalized_headers):
        raise AppException(
            code="INVALID_CSV_HEADER",
            message="CSV header contains blank column names.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    rows: list[dict[str, Any]] = []
    for raw_row in reader:
        if None in raw_row:
            raise AppException(
                code="MALFORMED_CSV_ROW",
                message="CSV row has more columns than header fields.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        mapped: dict[str, Any] = {}
        has_any_value = False
        for key, val in raw_row.items():
            if key is None:
                continue
            norm_key = _normalize_header_name(key)
            if isinstance(val, str) and val.strip():
                has_any_value = True
            mapped[norm_key] = val
        if not has_any_value:
            continue
        rows.append(mapped)
        if len(rows) > max_rows:
            raise AppException(
                code="ROW_LIMIT_EXCEEDED",
                message=f"Upload exceeds maximum allowed limit of {max_rows} rows.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

    if not rows:
        raise AppException(
            code="EMPTY_DATASET",
            message="CSV file contains headers but no data rows.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    # Extract optional shared profile fields if present consistently on the first row.
    first = rows[0]
    profile: dict[str, Any] | None = None
    if first.get("username"):
        profile = {
            "username": first.get("username"),
            "display_name": first.get("display_name"),
            "bio": first.get("bio"),
            "followers_count": first.get("followers_count"),
            "following_count": first.get("following_count"),
            "media_count": first.get("media_count"),
        }
    return profile, rows


def parse_json_payload(
    text: str,
    *,
    max_rows: int,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Parse JSON content accepting `{profile, media}`, `{items}`, or list-of-records."""
    try:
        parsed: Any = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AppException(
            code="INVALID_JSON",
            message="Uploaded JSON content could not be parsed.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc

    profile: dict[str, Any] | None = None
    raw_items: Any
    if isinstance(parsed, list):
        raw_items = parsed
    elif isinstance(parsed, dict):
        raw_profile = parsed.get("profile")
        if raw_profile is not None:
            if not isinstance(raw_profile, dict):
                raise AppException(
                    code="INVALID_JSON_SCHEMA",
                    message="'profile' field must be a JSON object.",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            profile = {_normalize_header_name(str(k)): v for k, v in raw_profile.items()}
        if "media" in parsed:
            raw_items = parsed["media"]
        elif "items" in parsed:
            raw_items = parsed["items"]
        else:
            raise AppException(
                code="INVALID_JSON_SCHEMA",
                message="JSON object must include a 'media' or 'items' array.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
    else:
        raise AppException(
            code="INVALID_JSON_SCHEMA",
            message="JSON root must be an object or array of media objects.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    if not isinstance(raw_items, list) or not raw_items:
        raise AppException(
            code="EMPTY_DATASET",
            message="JSON upload must contain at least one media record.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if len(raw_items) > max_rows:
        raise AppException(
            code="ROW_LIMIT_EXCEEDED",
            message=f"Upload exceeds maximum allowed limit of {max_rows} rows.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    rows: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            raise AppException(
                code="INVALID_JSON_SCHEMA",
                message="Each media entry in JSON upload must be an object.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        rows.append({_normalize_header_name(str(k)): v for k, v in item.items()})

    return profile, rows


def _parse_nullable_int(value: Any, *, field_name: str) -> int | None:
    if value is None or isinstance(value, bool):
        if isinstance(value, bool):
            raise ValueError(f"{field_name} must be an integer.")
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, float):
        if not value.is_integer():
            raise ValueError(f"{field_name} must be a whole integer.")
        parsed = int(value)
    elif isinstance(value, str):
        cleaned = value.strip().replace(",", "")
        if not cleaned:
            return None
        parsed = int(cleaned)
    else:
        raise ValueError(f"{field_name} must be an integer.")

    if parsed < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return parsed


def _parse_nullable_duration(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        if isinstance(value, bool):
            raise ValueError("video_duration_seconds must be numeric.")
        return None
    if isinstance(value, (int, float)):
        parsed = float(value)
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = float(cleaned)
    else:
        raise ValueError("video_duration_seconds must be numeric.")

    if parsed < 0 or parsed > 36000:
        raise ValueError("video_duration_seconds is out of valid range.")
    return round(parsed, 2)


def _parse_utc_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        dt = datetime.fromtimestamp(float(value), tz=UTC)
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("published_at is required.")
        if cleaned.endswith("Z"):
            cleaned = f"{cleaned[:-1]}+00:00"
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
    else:
        raise ValueError("published_at must be an ISO-8601 timestamp or Unix epoch.")

    utc_dt = dt.astimezone(UTC)
    if utc_dt > datetime.now(UTC) + timedelta(days=1):
        raise ValueError("published_at cannot be more than 1 day in the future.")
    return utc_dt


def _extract_hashtags(raw_hashtags: Any, caption: str | None) -> list[str]:
    tags: list[str] = []
    if isinstance(raw_hashtags, list):
        for tag in raw_hashtags:
            if isinstance(tag, str):
                cleaned = tag.strip().lstrip("#").lower()
                if cleaned and len(cleaned) <= 64:
                    tags.append(cleaned)
    elif isinstance(raw_hashtags, str) and raw_hashtags.strip():
        for part in re.split(r"[\s,;]+", raw_hashtags.strip()):
            cleaned = part.strip().lstrip("#").lower()
            if cleaned and len(cleaned) <= 64:
                tags.append(cleaned)

    if caption:
        for found in HASHTAG_PATTERN.findall(caption):
            tags.append(found.lower())

    return list(dict.fromkeys(tags))


def _resolve_media_type(raw_value: Any) -> MediaType:
    if not isinstance(raw_value, str) or not raw_value.strip():
        raise ValueError("media_type is required.")
    normalized = raw_value.strip().lower()
    mapped = MEDIA_TYPE_ALIASES.get(normalized)
    if mapped is None:
        raise ValueError(f"Unsupported media_type '{raw_value}'.")
    return mapped


def _resolve_product_type(raw_value: Any) -> MediaProductType | None:
    if raw_value is None:
        return None
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None
    mapped = PRODUCT_TYPE_ALIASES.get(raw_value.strip().lower())
    if mapped is None:
        raise ValueError(f"Unsupported media_product_type '{raw_value}'.")
    return mapped


def _normalize_profile(
    raw_profile: dict[str, Any] | None,
    *,
    source_type: ProvenanceSource,
    warnings: list[DataQualityIssue],
) -> NormalizedCreatorProfile | None:
    if raw_profile is None:
        return None

    raw_username = raw_profile.get("username")
    if not isinstance(raw_username, str) or not raw_username.strip():
        warnings.append(
            DataQualityIssue(
                field="profile.username",
                code="PROFILE_SKIPPED",
                message="Profile block omitted because username was empty.",
                severity="warning",
            )
        )
        return None

    for key in raw_profile:
        if key in PROHIBITED_PII_FIELDS:
            warnings.append(
                DataQualityIssue(
                    field=f"profile.{key}",
                    code="PROHIBITED_PII_FIELD_IGNORED",
                    message=f"Prohibited PII field '{key}' was stripped from profile.",
                    severity="warning",
                )
            )

    try:
        followers = _parse_nullable_int(
            raw_profile.get("followers_count"), field_name="followers_count"
        )
        following = _parse_nullable_int(
            raw_profile.get("following_count"), field_name="following_count"
        )
        media_count = _parse_nullable_int(
            raw_profile.get("media_count"), field_name="media_count"
        )
    except ValueError as exc:
        warnings.append(
            DataQualityIssue(
                field="profile",
                code="PROFILE_NUMERIC_WARNING",
                message=str(exc),
                severity="warning",
            )
        )
        followers = None
        following = None
        media_count = None

    return NormalizedCreatorProfile(
        username=raw_username.strip().lstrip("@")[:128],
        display_name=sanitize_text_cell(
            str(raw_profile["display_name"]) if raw_profile.get("display_name") else None,
            max_length=255,
        ),
        bio=sanitize_text_cell(
            str(raw_profile["bio"]) if raw_profile.get("bio") else None,
            max_length=1000,
        ),
        followers_count=followers,
        following_count=following,
        media_count=media_count,
        source_type=source_type,
        collected_at=datetime.now(UTC),
    )


def _compute_dedup_key(
    *,
    external_media_id: str | None,
    shortcode: str | None,
    media_type: MediaType,
    published_at: datetime,
    caption: str | None,
) -> str:
    if external_media_id:
        return f"id:{external_media_id}"
    if shortcode:
        return f"sc:{shortcode}"
    caption_hash = hashlib.sha256((caption or "").encode("utf-8")).hexdigest()[:16]
    return f"fp:{media_type}:{published_at.isoformat()}:{caption_hash}"


def normalize_and_validate_dataset(
    raw_rows: list[dict[str, Any]],
    *,
    source_type: ProvenanceSource,
    raw_profile: dict[str, Any] | None = None,
    max_rows: int = 5000,
) -> IngestionBatchResult:
    """Validate, normalize, deduplicate, and score quality across parsed upload records."""
    if len(raw_rows) > max_rows:
        raise AppException(
            code="ROW_LIMIT_EXCEEDED",
            message=f"Dataset exceeds maximum allowed limit of {max_rows} rows.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    warnings: list[DataQualityIssue] = []
    errors: list[DataQualityIssue] = []
    seen_dedup_keys: set[str] = set()
    accepted_records: list[NormalizedMediaRecord] = []
    duplicate_rows_skipped = 0
    rows_rejected = 0

    profile = _normalize_profile(raw_profile, source_type=source_type, warnings=warnings)

    for idx, row in enumerate(raw_rows, start=1):
        prohibited_found = sorted(k for k in row if k in PROHIBITED_PII_FIELDS and row.get(k))
        if prohibited_found:
            rows_rejected += 1
            errors.append(
                DataQualityIssue(
                    row_number=idx,
                    field=prohibited_found[0],
                    code="PROHIBITED_PII_FIELD",
                    message=(
                        "Row rejected because prohibited third-party PII fields "
                        f"({', '.join(prohibited_found)}) are not allowed."
                    ),
                    severity="error",
                )
            )
            continue

        try:
            raw_ext_id = row.get("external_media_id") or row.get("media_id") or row.get("id")
            external_media_id = str(raw_ext_id).strip()[:128] if raw_ext_id else None
            raw_shortcode = row.get("shortcode")
            shortcode = str(raw_shortcode).strip()[:64] if raw_shortcode else None

            media_type = _resolve_media_type(row.get("media_type"))
            product_type = _resolve_product_type(
                row.get("media_product_type") or row.get("product_type")
            )
            published_at = _parse_utc_timestamp(row.get("published_at") or row.get("timestamp"))
            caption = sanitize_text_cell(
                str(row["caption"]) if row.get("caption") is not None else None,
                max_length=5000,
            )
            hashtags = _extract_hashtags(row.get("hashtags"), caption)
            raw_permalink = row.get("permalink")
            permalink: str | None = None
            if isinstance(raw_permalink, str) and raw_permalink.strip():
                candidate = raw_permalink.strip()[:512]
                if not candidate.startswith(("https://", "http://")):
                    raise ValueError("permalink must start with http:// or https://.")
                permalink = candidate

            duration = _parse_nullable_duration(
                row.get("video_duration_seconds") or row.get("duration")
            )

            availability_notes: dict[str, str] = {}
            raw_views = row.get("views")
            if raw_views is None and row.get("plays") is not None:
                raw_views = row.get("plays")
                availability_notes["views"] = "mapped_from_legacy_plays_alias"

            views = _parse_nullable_int(raw_views, field_name="views")
            reach = _parse_nullable_int(row.get("reach"), field_name="reach")
            likes = _parse_nullable_int(
                row.get("likes") if "likes" in row else row.get("like_count"),
                field_name="likes",
            )
            comments = _parse_nullable_int(
                row.get("comments") if "comments" in row else row.get("comments_count"),
                field_name="comments",
            )
            shares = _parse_nullable_int(
                row.get("shares") if "shares" in row else row.get("shares_count"),
                field_name="shares",
            )
            saves = _parse_nullable_int(
                row.get("saves") if "saves" in row else row.get("saved"),
                field_name="saves",
            )

            interaction_parts = [v for v in (likes, comments, shares, saves) if v is not None]
            total_interactions = sum(interaction_parts) if interaction_parts else None
            if total_interactions is None:
                availability_notes["total_interactions"] = "unavailable_no_interaction_metrics"

            engagement_rate: float | None = None
            if reach is not None and reach > 0 and total_interactions is not None:
                engagement_rate = round((total_interactions / reach) * 100.0, 4)
            elif reach is None or reach == 0:
                availability_notes["engagement_rate_by_reach"] = "unavailable_missing_or_zero_reach"

            save_rate: float | None = None
            if reach is not None and reach > 0 and saves is not None:
                save_rate = round((saves / reach) * 100.0, 4)
            elif saves is None:
                availability_notes["save_rate"] = "unavailable_missing_saves"

        except ValueError as exc:
            rows_rejected += 1
            errors.append(
                DataQualityIssue(
                    row_number=idx,
                    code="ROW_VALIDATION_ERROR",
                    message=str(exc)[:255],
                    severity="error",
                )
            )
            continue

        dedup_key = _compute_dedup_key(
            external_media_id=external_media_id,
            shortcode=shortcode,
            media_type=media_type,
            published_at=published_at,
            caption=caption,
        )
        if dedup_key in seen_dedup_keys:
            duplicate_rows_skipped += 1
            warnings.append(
                DataQualityIssue(
                    row_number=idx,
                    field="external_media_id",
                    code="DUPLICATE_RECORD",
                    message="Duplicate media record skipped during batch normalization.",
                    severity="warning",
                )
            )
            continue
        seen_dedup_keys.add(dedup_key)

        accepted_records.append(
            NormalizedMediaRecord(
                external_media_id=external_media_id,
                shortcode=shortcode,
                media_type=media_type,
                media_product_type=product_type,
                caption=caption,
                hashtags=hashtags,
                permalink=permalink,
                video_duration_seconds=duration,
                published_at=published_at,
                source_type=source_type,
                dedup_key=dedup_key,
                metrics=NormalizedMetrics(
                    views=views,
                    reach=reach,
                    likes=likes,
                    comments=comments,
                    shares=shares,
                    saves=saves,
                    total_interactions=total_interactions,
                    engagement_rate_by_reach=engagement_rate,
                    save_rate=save_rate,
                    availability_notes=availability_notes,
                ),
            )
        )

    rows_total = len(raw_rows)
    rows_accepted = len(accepted_records)

    missing_columns: list[str] = []
    if accepted_records:
        total_metric_slots = rows_accepted * len(METRIC_TRACKED_COLUMNS)
        populated_slots = 0
        for col in METRIC_TRACKED_COLUMNS:
            col_present = sum(
                1 for rec in accepted_records if getattr(rec.metrics, col) is not None
            )
            populated_slots += col_present
            if col_present == 0:
                missing_columns.append(col)
        completeness_score = round(populated_slots / total_metric_slots, 4)
        has_private_insights = any(
            getattr(rec.metrics, field) is not None
            for rec in accepted_records
            for field in PRIVATE_INSIGHT_FIELDS
        )
    else:
        completeness_score = 0.0
        missing_columns = list(METRIC_TRACKED_COLUMNS)
        has_private_insights = False

    quality = DataQualityReport(
        rows_total=rows_total,
        rows_accepted=rows_accepted,
        rows_rejected=rows_rejected,
        duplicate_rows_skipped=duplicate_rows_skipped,
        completeness_score=completeness_score,
        missing_metrics_columns=missing_columns,
        has_private_insights=has_private_insights,
        warnings=warnings[:50],
        errors=errors[:50],
    )

    return IngestionBatchResult(
        source_type=source_type,
        profile=profile,
        records=accepted_records,
        quality=quality,
    )


def build_sanitized_error_summary(quality: DataQualityReport) -> dict[str, Any] | None:
    """Build compact non-PII diagnostic summary stored in `data_import_jobs.error_summary_json`."""
    if not quality.errors and not quality.warnings and quality.duplicate_rows_skipped == 0:
        return None
    return {
        "duplicate_rows_skipped": quality.duplicate_rows_skipped,
        "completeness_score": quality.completeness_score,
        "missing_metrics_columns": quality.missing_metrics_columns,
        "errors": [issue.model_dump() for issue in quality.errors[:20]],
        "warnings": [issue.model_dump() for issue in quality.warnings[:20]],
    }
