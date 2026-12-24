"""Unit tests for Data Collection Engine validation, normalization, dedup & adapters."""

import pytest

from app.core.exceptions import AppException
from app.modules.ingestion.connectors import FutureInstagramApiAdapter, list_source_capabilities
from app.modules.ingestion.schemas import map_domain_provenance_to_db_source_type
from app.modules.ingestion.synthetic_demo import build_synthetic_demo_dataset
from app.modules.ingestion.validation import (
    build_sanitized_error_summary,
    normalize_and_validate_dataset,
    parse_csv_payload,
    parse_json_payload,
    validate_and_sanitize_filename,
    validate_raw_upload_bytes,
)


def test_filename_and_raw_bytes_security_validation() -> None:
    safe_csv, fmt_csv = validate_and_sanitize_filename("my_reels_2026.csv")
    assert safe_csv == "my_reels_2026.csv"
    assert fmt_csv == "csv"

    safe_json, fmt_json = validate_and_sanitize_filename("export-v1.json", declared_format="json")
    assert safe_json == "export-v1.json"
    assert fmt_json == "json"

    bad_names = (
        "",
        "../secrets.csv",
        "dir/file.csv",
        "a\\b.json",
        "bad\x00.csv",
        "bad name!.csv",
    )
    for bad_name in bad_names:
        with pytest.raises(AppException):
            validate_and_sanitize_filename(bad_name)

    with pytest.raises(AppException) as exc_ext:
        validate_and_sanitize_filename("malware.exe")
    assert exc_ext.value.status_code == 415

    with pytest.raises(AppException) as exc_mismatch:
        validate_and_sanitize_filename("data.csv", declared_format="json")
    assert exc_mismatch.value.code == "FILE_FORMAT_MISMATCH"

    with pytest.raises(AppException) as exc_empty:
        validate_raw_upload_bytes(b"", content_type="text/csv", file_format="csv", max_bytes=1024)
    assert exc_empty.value.code == "EMPTY_UPLOAD"

    with pytest.raises(AppException) as exc_big:
        validate_raw_upload_bytes(
            b"a" * 2048, content_type="text/csv", file_format="csv", max_bytes=1024
        )
    assert exc_big.value.status_code == 413

    with pytest.raises(AppException) as exc_bin:
        validate_raw_upload_bytes(
            b"abc\x00def", content_type="text/csv", file_format="csv", max_bytes=1024
        )
    assert exc_bin.value.code == "INVALID_FILE_CONTENT"

    with pytest.raises(AppException) as exc_mime:
        validate_raw_upload_bytes(
            b"a,b\n1,2\n",
            content_type="application/octet-stream",
            file_format="csv",
            max_bytes=1024,
        )
    assert exc_mime.value.status_code == 415

    with pytest.raises(AppException) as exc_utf8:
        validate_raw_upload_bytes(
            b"\xff\xfe\xfd", content_type="text/csv", file_format="csv", max_bytes=1024
        )
    assert exc_utf8.value.code == "INVALID_FILE_ENCODING"


def test_csv_parsing_normalization_missing_metrics_and_formula_neutralization() -> None:
    csv_text = (
        "username,external_media_id,media_type,media_product_type,caption,published_at,"
        "plays,reach,likes,comments,shares,saves,duration\n"
        "@tech_creator,ig_101,reel,reels,=cmd|' /C calc'!A0 #AI #Python,2026-12-01T10:00:00Z,"
        "1000,800,100,20,10,30,32.5\n"
        "@tech_creator,ig_102,image,feed,No reach export #Design,2026-12-02T12:00:00+00:00,"
        ",,,45,5,,\n"
    )
    raw_profile, raw_rows = parse_csv_payload(csv_text, max_rows=100)
    batch = normalize_and_validate_dataset(
        raw_rows,
        source_type="user_upload",
        raw_profile=raw_profile,
        max_rows=100,
    )

    assert batch.profile is not None
    assert batch.profile.username == "tech_creator"
    assert batch.quality.rows_total == 2
    assert batch.quality.rows_accepted == 2
    assert batch.quality.rows_rejected == 0
    assert batch.quality.has_private_insights is True

    first, second = batch.records
    assert first.media_type == "VIDEO"
    assert first.media_product_type == "REELS"
    assert first.caption is not None and first.caption.startswith("'=")
    assert first.hashtags == ["ai", "python"]
    assert first.metrics.views == 1000
    assert first.metrics.availability_notes.get("views") == "mapped_from_legacy_plays_alias"
    assert first.metrics.total_interactions == 160
    assert first.metrics.engagement_rate_by_reach == 20.0
    assert first.metrics.save_rate == 3.75

    # Missing metrics remain None (never fabricated as 0).
    assert second.media_type == "IMAGE"
    assert second.metrics.views is None
    assert second.metrics.reach is None
    assert second.metrics.saves is None
    assert second.metrics.engagement_rate_by_reach is None
    assert second.metrics.save_rate is None
    assert second.metrics.total_interactions == 50


def test_json_dedup_pii_rejection_and_quality_reporting() -> None:
    payload = """
    {
      "profile": {
        "username": "quality_creator",
        "followers_count": 4200
      },
      "media": [
        {
          "external_media_id": "m_1",
          "media_type": "VIDEO",
          "caption": "First post #growth",
          "published_at": "2026-12-05T10:00:00Z",
          "views": 500,
          "reach": 400,
          "likes": 40,
          "comments": 4,
          "shares": 2,
          "saves": 14
        },
        {
          "external_media_id": "m_1",
          "media_type": "VIDEO",
          "caption": "Duplicate m_1",
          "published_at": "2026-12-05T10:00:00Z",
          "views": 500
        },
        {
          "external_media_id": "m_2_pii",
          "media_type": "IMAGE",
          "published_at": "2026-12-06T10:00:00Z",
          "commenter_email": "leak@example.com",
          "likes": 12
        },
        {
          "external_media_id": "m_3_bad_num",
          "media_type": "IMAGE",
          "published_at": "2026-12-07T10:00:00Z",
          "likes": -5
        }
      ]
    }
    """
    raw_profile, raw_rows = parse_json_payload(payload, max_rows=50)
    batch = normalize_and_validate_dataset(
        raw_rows,
        source_type="user_upload",
        raw_profile=raw_profile,
        max_rows=50,
    )

    assert batch.quality.rows_total == 4
    assert batch.quality.rows_accepted == 1
    assert batch.quality.duplicate_rows_skipped == 1
    assert batch.quality.rows_rejected == 2
    assert any(issue.code == "PROHIBITED_PII_FIELD" for issue in batch.quality.errors)
    assert any(issue.code == "ROW_VALIDATION_ERROR" for issue in batch.quality.errors)
    assert any(issue.code == "DUPLICATE_RECORD" for issue in batch.quality.warnings)

    summary = build_sanitized_error_summary(batch.quality)
    assert summary is not None
    assert "leak@example.com" not in str(summary)


def test_csv_and_json_row_limits_and_malformed_inputs() -> None:
    with pytest.raises(AppException) as exc_csv:
        parse_csv_payload("a,b\n1,2\n3,4\n", max_rows=1)
    assert exc_csv.value.code == "ROW_LIMIT_EXCEEDED"

    with pytest.raises(AppException) as exc_json:
        parse_json_payload("{not-valid-json", max_rows=10)
    assert exc_json.value.code == "INVALID_JSON"

    with pytest.raises(AppException) as exc_schema:
        parse_json_payload('{"other": []}', max_rows=10)
    assert exc_schema.value.code == "INVALID_JSON_SCHEMA"


@pytest.mark.asyncio
async def test_synthetic_demo_and_future_instagram_adapter_isolation() -> None:
    demo = build_synthetic_demo_dataset()
    assert demo.source_type == "synthetic_demo"
    assert demo.is_synthetic is True
    assert demo.license_reference == "internal_synthetic_demo"
    assert demo.quality.rows_accepted == 5
    assert demo.quality.rows_rejected == 0
    assert demo.quality.completeness_score == 1.0
    assert all(item.source_type == "synthetic_demo" for item in demo.media)

    assert map_domain_provenance_to_db_source_type("user_upload") == "user_upload"
    assert map_domain_provenance_to_db_source_type("synthetic_demo") == "synthetic_demo"
    assert map_domain_provenance_to_db_source_type("instagram_api") == "meta_api"

    caps = {c.provenance: c for c in list_source_capabilities()}
    assert caps["user_upload"].enabled is True
    assert caps["synthetic_demo"].enabled is True
    assert caps["instagram_api"].enabled is False
    assert caps["instagram_api"].db_source_type == "meta_api"

    ig_adapter = FutureInstagramApiAdapter()
    with pytest.raises(AppException) as exc_ig:
        await ig_adapter.fetch_creator_snapshot()
    assert exc_ig.value.status_code == 501
    assert exc_ig.value.code == "INTEGRATION_NOT_ENABLED"
