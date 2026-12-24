"""Non-destructive data cleaning and normalization scaffolds."""

import pandas as pd


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the DataFrame with stripped, lowercase snake_case column names."""
    cleaned = df.copy()
    cleaned.columns = [
        str(col).strip().lower().replace(" ", "_") for col in cleaned.columns
    ]
    return cleaned


def parse_utc_timestamps(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Return a copy with the specified timestamp column coerced to UTC datetime."""
    if column not in df.columns:
        raise KeyError(f"Timestamp column '{column}' not found in DataFrame.")
    cleaned = df.copy()
    cleaned[column] = pd.to_datetime(cleaned[column], errors="coerce", utc=True)
    return cleaned
