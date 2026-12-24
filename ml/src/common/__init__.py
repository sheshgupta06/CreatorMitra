"""Shared ML utilities and centralized relative workspace path configuration."""

from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]
ML_DIR: Path = PROJECT_ROOT / "ml"
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
EXTERNAL_API_DATA_DIR: Path = DATA_DIR / "external_api"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
SYNTHETIC_DATA_DIR: Path = DATA_DIR / "synthetic"
METADATA_DIR: Path = DATA_DIR / "metadata"
ARTIFACTS_DIR: Path = ML_DIR / "artifacts"
MODELS_ARTIFACTS_DIR: Path = ARTIFACTS_DIR / "models"
METRICS_ARTIFACTS_DIR: Path = ARTIFACTS_DIR / "metrics"
REPORTS_ARTIFACTS_DIR: Path = ARTIFACTS_DIR / "reports"
