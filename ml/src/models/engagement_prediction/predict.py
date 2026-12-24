"""Inference scaffold for engagement_prediction (do not execute before training)."""

from pathlib import Path
from typing import Any

import pandas as pd

from ml.src.models import load_model_config

DEFAULT_CONFIG_PATH = Path(__file__).resolve().with_name("config.yaml")


def predict(features: pd.DataFrame, config_path: Path = DEFAULT_CONFIG_PATH) -> Any:
    """Generate predictions from a validated, trained engagement model artifact."""
    _ = load_model_config(config_path)
    raise NotImplementedError(
        "engagement_prediction.predict is a scaffold only; no trained model artifact exists yet."
    )
