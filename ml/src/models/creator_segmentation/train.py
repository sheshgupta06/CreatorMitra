"""Training scaffold for creator_segmentation (do not execute before data validation)."""

from pathlib import Path
from typing import Any

from ml.src.models import load_model_config

DEFAULT_CONFIG_PATH = Path(__file__).resolve().with_name("config.yaml")


def train(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Run creator clustering pipeline once influencer dataset quality is validated."""
    _ = load_model_config(config_path)
    raise NotImplementedError(
        "creator_segmentation.train is a scaffold only; complete influencer EDA and "
        "feature validation before implementing clustering."
    )
