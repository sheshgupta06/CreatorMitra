"""Prompt sanitization, anti-bait filtering & duration/scene timing validation."""

import re

from app.modules.reel_studio.schemas import ReelDurationSeconds, ReelSceneItem

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_UNSAFE_BAIT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\b(?:guarantee[sd]?|100%\s+guaranteed)\b", re.IGNORECASE),
        "designed to support",
    ),
    (
        re.compile(r"\b(?:go\s+viral|guaranteed\s+viral|viral\s+hack)\b", re.IGNORECASE),
        "stronger viewer resonance",
    ),
    (
        re.compile(r"\b\d+\s*[kKmM]\+?\s+followers?\b", re.IGNORECASE),
        "steady follower growth",
    ),
    (
        re.compile(r"\bcomment\s+['\"]?[A-Z]{2,15}['\"]?\s+10\s+times\b", re.IGNORECASE),
        "share your perspective in the comments",
    ),
)

_DURATION_WORD_RANGES: dict[ReelDurationSeconds, tuple[int, int]] = {
    15: (18, 55),
    30: (40, 105),
    45: (65, 150),
    60: (90, 200),
}


def sanitize_untrusted_text(raw: str | None, *, max_len: int = 300) -> str:
    """Strip control characters and bound untrusted creator text before AI prompting."""
    if raw is None:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", raw).strip()
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def strip_misleading_claims_and_bait(
    text: str,
    *,
    words_to_avoid: list[str] | None = None,
) -> str:
    """Remove engagement bait, guaranteed virality claims, and creator-banned words."""
    cleaned = sanitize_untrusted_text(text, max_len=4000)
    for pattern, replacement in _UNSAFE_BAIT_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    if words_to_avoid:
        for banned in words_to_avoid:
            token = banned.strip()
            if token:
                cleaned = re.sub(
                    rf"\b{re.escape(token)}\b",
                    "",
                    cleaned,
                    flags=re.IGNORECASE,
                )
    return " ".join(cleaned.split()).strip(" ,;-")


def align_scene_durations(
    scenes: list[ReelSceneItem],
    target_duration: ReelDurationSeconds,
) -> tuple[list[ReelSceneItem], int]:
    """Scale or adjust scene durations so total scene duration matches target Reel length."""
    if not scenes:
        return [], 0
    total = sum(s.duration_seconds for s in scenes)
    if abs(total - target_duration) <= 3:
        return scenes, total

    ratio = target_duration / max(1, total)
    adjusted: list[ReelSceneItem] = []
    running = 0
    for idx, scene in enumerate(scenes):
        if idx == len(scenes) - 1:
            dur = max(2, target_duration - running)
        else:
            dur = max(2, round(scene.duration_seconds * ratio))
            running += dur
        adjusted.append(scene.model_copy(update={"duration_seconds": dur}))
    return adjusted, sum(s.duration_seconds for s in adjusted)


def assess_script_duration_alignment(
    narration_text: str,
    scenes: list[ReelSceneItem],
    target_duration: ReelDurationSeconds,
) -> tuple[int, list[ReelSceneItem], int, str]:
    """Validate word count pacing (~2.2 wps) and align scene timings to selected duration."""
    aligned_scenes, total_scene_dur = align_scene_durations(scenes, target_duration)
    word_count = max(1, len(narration_text.split()))
    min_words, max_words = _DURATION_WORD_RANGES[target_duration]

    if min_words <= word_count <= max_words:
        note = (
            f"Script pacing ({word_count} words) and {len(aligned_scenes)} scenes "
            f"({total_scene_dur}s) align cleanly with {target_duration}s Reel target."
        )
    elif word_count < min_words:
        note = (
            f"Script has {word_count} spoken words; target {min_words}-{max_words} words or allow "
            f"visual pauses across {total_scene_dur}s."
        )
    else:
        note = (
            f"Script has {word_count} spoken words (recommended max {max_words} for "
            f"{target_duration}s); trim filler pauses for crisp delivery."
        )
    return word_count, aligned_scenes, total_scene_dur, note

