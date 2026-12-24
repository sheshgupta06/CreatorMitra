"""CreatorMitra ML model scaffolds and shared config helper."""

from pathlib import Path
from typing import Any

import yaml


def load_model_config(config_path: Path) -> dict[str, Any]:
    """Load a YAML configuration file for a model module."""
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    return data if isinstance(data, dict) else {}
