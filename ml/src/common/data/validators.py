"""Dataset schema, completeness, and provenance validation helpers."""

from dataclasses import dataclass
from typing import Iterable

import pandas as pd


@dataclass(frozen=True)
class ValidationReport:
    """Summary of dataset validation checks."""

    row_count: int
    column_count: int
    missing_required_columns: tuple[str, ...]
    duplicate_rows: int
    null_counts: dict[str, int]

    @property
    def is_valid(self) -> bool:
        """Return True when all required columns are present and dataset is non-empty."""
        return self.row_count > 0 and len(self.missing_required_columns) == 0


def validate_dataframe(
    df: pd.DataFrame,
    required_columns: Iterable[str] = (),
) -> ValidationReport:
    """Inspect row counts, required columns, duplicates, and null values."""
    req = tuple(required_columns)
    missing = tuple(col for col in req if col not in df.columns)
    null_counts = {col: int(count) for col, count in df.isna().sum().items() if count > 0}
    return ValidationReport(
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        missing_required_columns=missing,
        duplicate_rows=int(df.duplicated().sum()),
        null_counts=null_counts,
    )
