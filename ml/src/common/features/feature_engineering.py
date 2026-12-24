"""Shared feature extraction scaffolds (non-model-specific)."""

import re

import pandas as pd

HASHTAG_PATTERN = re.compile(r"#\w+", flags=re.UNICODE)


def extract_text_metadata_features(
    df: pd.DataFrame,
    caption_column: str = "caption",
) -> pd.DataFrame:
    """Derive basic caption length, word count, and hashtag count features without mutating input."""
    if caption_column not in df.columns:
        raise KeyError(f"Caption column '{caption_column}' not found in DataFrame.")

    features = df.copy()
    captions = features[caption_column].fillna("").astype(str)
    features["caption_char_count"] = captions.str.len()
    features["hashtag_count_derived"] = captions.apply(
        lambda text: len(HASHTAG_PATTERN.findall(text))
    )
    features["caption_word_count_derived"] = captions.apply(
        lambda text: len(HASHTAG_PATTERN.sub("", text).split())
    )
    return features
