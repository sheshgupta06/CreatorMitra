"""Brand Voice defaults, normalization & AI prompt injection formatting."""

from app.modules.creators.schemas import CreatorProfileDetailResponse
from app.modules.reel_studio.models import CreatorBrandVoice
from app.modules.reel_studio.schemas import BrandVoiceResponse, ReelLanguage


def resolve_brand_voice(
    profile: CreatorProfileDetailResponse,
    saved_voice: CreatorBrandVoice | None,
) -> BrandVoiceResponse:
    """Return persisted BrandVoice or clean profile-derived defaults without fabrication."""
    if saved_voice is not None:
        return BrandVoiceResponse(
            id=saved_voice.id,
            creator_profile_id=saved_voice.creator_profile_id,
            brand_personality=saved_voice.brand_personality,
            preferred_tone=saved_voice.preferred_tone,
            language_preference=saved_voice.language_preference,  # type: ignore[arg-type]
            audience_type=saved_voice.audience_type,
            words_to_use=list(saved_voice.words_to_use_json),
            words_to_avoid=list(saved_voice.words_to_avoid_json),
            writing_style=saved_voice.writing_style,
            is_default=False,
            updated_at=saved_voice.updated_at,
        )

    niche = profile.detected_niche or "Creator Education"
    return BrandVoiceResponse(
        id=None,
        creator_profile_id=profile.id,
        brand_personality="Practical, clear, and audience-focused educator",
        preferred_tone="clear, practical, authentic",
        language_preference="english",
        audience_type=f"Followers learning actionable workflows in {niche}",
        words_to_use=[],
        words_to_avoid=["guaranteed viral", "overnight hack"],
        writing_style="Direct opening hook, structured 3-step explanation, and non-spammy CTA.",
        is_default=True,
        updated_at=None,
    )


def format_brand_voice_instructions(
    voice: BrandVoiceResponse,
    *,
    requested_language: ReelLanguage,
    requested_tone: str,
) -> str:
    """Format sanitized brand voice & language constraints for structured prompts."""
    use_list = ", ".join(voice.words_to_use[:12]) or "none specified"
    avoid_list = ", ".join(voice.words_to_avoid[:12]) or "misleading clickbait"
    return (
        f"Tone: {requested_tone or voice.preferred_tone}. "
        f"Personality: {voice.brand_personality}. "
        f"Target audience: {voice.audience_type}. "
        f"Output language: {requested_language} "
        "(hindi=Devanagari/natural spoken Hindi; hinglish=conversational Hindi+English Roman mix; "
        "english=crisp global English). "
        f"Writing style: {voice.writing_style}. "
        f"Preferred terms: {use_list}. "
        f"Never use terms: {avoid_list}."
    )

