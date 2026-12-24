# CreatorMitra — Brand Voice System Specification

**Storage Entity:** `creator_brand_voice` in [models.py](../../backend/app/modules/reel_studio/models.py)  
**Domain Helpers:** [brand_voice.py](../../backend/app/modules/reel_studio/engine/brand_voice.py)  
**UI Component:** [BrandVoiceSettings.tsx](../../frontend/src/components/reel-studio/BrandVoiceSettings.tsx)

## 1. Per-Creator Brand Voice Model

Anchored uniquely by `(owner_user_id, creator_profile_id)` (`uq_creator_brand_voice_owner_profile`), allowing a creator to save distinct voice settings per owned creator profile:

- `brand_personality`: Creator voice archetype (e.g., `"Practical, clear tech educator"`).
- `preferred_tone`: Desired communication tone (e.g., `"authentic"`, `"encouraging"`).
- `language_preference`: Canonical default (`english`, `hindi`, or `hinglish`).
- `audience_type`: Core audience framing.
- `words_to_use` (`words_to_use_json`): Normalized deduplicated vocabulary terms encouraged in outputs.
- `words_to_avoid` (`words_to_avoid_json`): Normalized banned phrases stripped deterministically by `strip_misleading_claims_and_bait()`.
- `writing_style`: Freeform structural & pacing guidelines.

## 2. Default Fallback & Vocabulary Enforcement

- When no `creator_brand_voice` row exists yet for a profile, `resolve_brand_voice()` returns safe profile-derived defaults marked `is_default: true`.
- During every generation pass (`ideas`, `hooks`, `scripts`, `captions`, `scenes`, `repurpose`), `format_brand_voice_instructions()` injects sanitized Brand Voice constraints into the AI context, while `strip_misleading_claims_and_bait()` enforces regex removal of every phrase in `words_to_avoid` across both AI-generated and deterministic fallback outputs.

