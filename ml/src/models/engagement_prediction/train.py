"""Training scaffold for engagement_prediction (do not execute before data validation)."""

from pathlib import Path
from typing import Any

from ml.src.models import load_model_config

DEFAULT_CONFIG_PATH = Path(__file__).resolve().with_name("config.yaml")


def train(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Run training pipeline once datasets, labels, and leakage-free splits are validated."""
    _ = load_model_config(config_path)
    raise NotImplementedError(
        "engagement_prediction.train is a scaffold only; complete dataset and target "
        "validation before implementing model training."
    )
