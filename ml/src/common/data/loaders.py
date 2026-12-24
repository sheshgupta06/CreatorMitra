"""Read-only dataset loading utilities using centralized relative paths."""

from pathlib import Path

import pandas as pd

from ml.src.common import METADATA_DIR, PROCESSED_DATA_DIR, RAW_DATA_DIR

RAW_DATASETS: dict[str, Path] = {
    "instagram_reels": RAW_DATA_DIR / "instagram_reels" / "Instagram - Reels.csv",
    "cleaned_reels": RAW_DATA_DIR / "cleaned_reels" / "instagram_reels_clean.csv",
    "influencer_analytics": RAW_DATA_DIR / "influencer_analytics" / "top_insta_influencers_Cleaned_Data.csv",
    "influencer_database": RAW_DATA_DIR / "influencer_database" / "influencer_database.xlsx",
    "data_dictionary": METADATA_DIR / "data_dictionary.csv",
}


def resolve_dataset_path(dataset_key: str) -> Path:
    """Resolve a known dataset key to its relative workspace path."""
    if dataset_key not in RAW_DATASETS:
        known = ", ".join(sorted(RAW_DATASETS))
        raise KeyError(f"Unknown dataset key '{dataset_key}'. Known keys: {known}")
    return RAW_DATASETS[dataset_key]


def load_tabular_dataset(path: Path) -> pd.DataFrame:
    """Load a CSV or Excel dataset in read-only mode without mutating source files."""
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError(f"Unsupported dataset format '{suffix}' for {path}")


def get_processed_dir(domain: str) -> Path:
    """Return the processed data directory for a domain (reels, influencers, engagement)."""
    return PROCESSED_DATA_DIR / domain
