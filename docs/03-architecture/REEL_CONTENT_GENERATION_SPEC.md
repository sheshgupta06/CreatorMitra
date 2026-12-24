# CreatorMitra — Reel Content Generation Specification

**Implemented In:** `backend/app/modules/reel_studio/engine/`

## 1. Multi-Language Support (`english`, `hindi`, `hinglish`)

- Every generation engine (`idea_generator.py`, `hook_generator.py`, `script_generator.py`, `caption_generator.py`, `scene_planner.py`, `repurposing.py`) supports `english`, `hindi` (Devanagari natural spoken Hindi), and `hinglish` (Romanized Hindi-English creator conversational blend) across both AI prompts and verified deterministic fallback templates.

## 2. Duration & Scene Timing Alignment

Supported Reel durations: `15`, `30`, `45`, and `60` seconds.

| Target Duration | Expected Word Window (`assess_script_duration_alignment`) | Default Shot Cadence |
| --- | --- | --- |
| `15s` | `18 – 55` words | 3 timed beats (`~3s / 7s / 5s`) |
| `30s` | `40 – 105` words | 4 timed scenes (`~4s / 8s / 12s / 6s`) |
| `45s` | `65 – 150` words | 4 scaled scenes (`45s` exact total) |
| `60s` | `90 – 200` words | 4 scaled scenes (`60s` exact total) |

`align_scene_durations()` proportionally adjusts scene timings whenever total scene duration drifts by more than `3s`, guaranteeing `sum(scene.duration_seconds) == target_duration`.

## 3. Supported Asset Workflows

1. **Reel Idea Generator (`idea_generator.py`):** Title, topic, category, target audience, content objective, format, duration, creative angle, intelligence-backed `supporting_evidence`, and honest `generation_mode`.
2. **Hook Generator (`hook_generator.py`):** Covers `curiosity`, `educational`, `storytelling`, `problem_solution`, `question`, and `contrarian` hooks with delivery framing.
3. **Script Generator (`script_generator.py`):** Complete `ReelScriptPayload` combining hook, introduction, main points, timed scenes, isolated `VoiceoverScriptSection`, on-screen cues, ethical CTA, caption draft, and duration alignment diagnostics.
4. **Caption & CTA Generator (`caption_generator.py`):** Generates `short`, `detailed`, `educational`, `storytelling`, and `promotional` variants respecting `include_emojis` and non-spammy CTA guidelines.
5. **Hashtag Generator (`hashtag_generator.py`):** Categorizes tags into `broad`, `niche`, and `topic_specific` while stripping banned bait tags (`#viral`, `#goviral`, `#follow4follow`).
6. **Scene Planner & Voiceover (`scene_planner.py`):** Produces sequential shots (`visual_direction`, `voiceover`, `on_screen_text`, `transition_suggestion`, `editing_notes`) plus a clean isolated `VoiceoverScriptSection`.
7. **Content Repurposing (`repurposing.py`):** Adapts creator-owned `CreatorMedia`, saved `ReelProject`, or creator-supplied draft text into `reel_script`, `carousel_outline`, `short_caption`, `long_caption`, `educational_post`, or `storytelling_format` while preserving source provenance and never copying third-party content verbatim.

