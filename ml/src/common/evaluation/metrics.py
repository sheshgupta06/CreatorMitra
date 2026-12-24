"""Shared regression and classification evaluation metric scaffolds."""

from typing import Sequence

from sklearn.metrics import (
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    root_mean_squared_error,
)


def compute_regression_metrics(
    y_true: Sequence[float],
    y_pred: Sequence[float],
) -> dict[str, float]:
    """Compute MAE, RMSE, and R2 for continuous engagement/views predictions."""
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(root_mean_squared_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def compute_classification_metrics(
    y_true: Sequence[str | int],
    y_pred: Sequence[str | int],
    average: str = "weighted",
) -> dict[str, float]:
    """Compute Precision, Recall, and F1-score for classification/segmentation tasks."""
    return {
        "precision": float(precision_score(y_true, y_pred, average=average, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, average=average, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, average=average, zero_division=0)),
    }
