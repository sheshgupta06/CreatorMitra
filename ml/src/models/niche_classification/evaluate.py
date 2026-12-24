"""Evaluation scaffold for niche_classification."""

from pathlib import Path
from typing import Any

from ml.src.models import load_model_config

DEFAULT_CONFIG_PATH = Path(__file__).resolve().with_name("config.yaml")


def evaluate(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, float | Any]:
    """Evaluate classifier Precision, Recall, and F1-score on a held-out test set."""
    _ = load_model_config(config_path)
    raise NotImplementedError(
        "niche_classification.evaluate is a scaffold only; implement after train() is validated."
    )
