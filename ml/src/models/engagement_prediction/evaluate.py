"""Evaluation scaffold for engagement_prediction."""

from pathlib import Path
from typing import Any

from ml.src.models import load_model_config

DEFAULT_CONFIG_PATH = Path(__file__).resolve().with_name("config.yaml")


def evaluate(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, float | Any]:
    """Evaluate a trained engagement model on a held-out time-based test split."""
    _ = load_model_config(config_path)
    raise NotImplementedError(
        "engagement_prediction.evaluate is a scaffold only; implement after train() is validated."
    )
