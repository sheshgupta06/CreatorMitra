"""Strict Pydantic v2 contracts for AI Reel Studio engines, AI JSON, and HTTP APIs."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PaginationMeta, ProvenanceSource

ReelLanguage = Literal["english", "hindi", "hinglish"]
ReelDurationSeconds = Literal[15, 30, 45, 60]
GenerationMode = Literal["ai_generated", "deterministic_fallback", "user_edited"]
EngineGenerationMode = Literal["ai_generated", "deterministic_fallback"]
AIProviderName = Literal["deterministic", "gemini", "openai", "manual"]
ProjectStatus = Literal["draft", "saved", "archived"]
ProjectContentType = Literal[
    "reel_script",
    "reel_idea",
    "hook_pack",
    "caption_pack",
    "hashtag_pack",
    "scene_plan",
    "repurposed_content",
]
AssetType = Literal[
    "idea",
    "hook",
    "script",
    "caption",
    "hashtags",
    "scene_plan",
    "voiceover",
    "repurpose",
]
HookStyle = Literal[
    "curiosity",
    "educational",
    "storytelling",
    "problem_solution",
    "question",
    "contrarian",
]
CaptionStyle = Literal["short", "detailed", "educational", "storytelling", "promotional"]
RepurposeTargetFormat = Literal[
    "reel_script",
    "carousel_outline",
    "short_caption",
    "long_caption",
    "educational_post",
    "storytelling_format",
]


class BrandVoiceProfilePayload(BaseModel):
    """Upsert request for per-creator brand voice preferences."""

    model_config = ConfigDict(extra="forbid")

    creator_id: uuid.UUID | None = None
    brand_personality: str = Field(min_length=2, max_length=200)
    preferred_tone: str = Field(min_length=2, max_length=80)
    language_preference: ReelLanguage = "english"
    audience_type: str = Field(min_length=2, max_length=200)
    words_to_use: list[str] = Field(default_factory=list, max_length=30)
    words_to_avoid: list[str] = Field(default_factory=list, max_length=30)
    writing_style: str = Field(min_length=4, max_length=1200)

    @field_validator("words_to_use", "words_to_avoid")
    @classmethod
    def normalize_word_lists(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in values:
            token = item.strip()
            if token and token.lower() not in seen:
                seen.add(token.lower())
                cleaned.append(token[:60])
        return cleaned


class BrandVoiceResponse(BaseModel):
    """Serialized creator brand voice configuration."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID | None = None
    creator_profile_id: uuid.UUID
    brand_personality: str
    preferred_tone: str
    language_preference: ReelLanguage
    audience_type: str
    words_to_use: list[str]
    words_to_avoid: list[str]
    writing_style: str
    is_default: bool = False
    updated_at: datetime | None = None


class ReelContentBrief(BaseModel):
    """Canonical structured brief shared across AI Reel Studio workflows."""

    model_config = ConfigDict(extra="forbid")

    creator_id: uuid.UUID | None = None
    source_type: ProvenanceSource | None = None
    topic: str = Field(min_length=2, max_length=200)
    content_category: str = Field(default="Creator Education", min_length=2, max_length=120)
    target_audience: str = Field(default="Creators & learners", min_length=2, max_length=200)
    content_objective: str = Field(
        default="Increase saves and practical clarity", min_length=2, max_length=200
    )
    duration_seconds: ReelDurationSeconds = 30
    language: ReelLanguage = "english"
    tone: str = Field(default="clear, practical, authentic", min_length=2, max_length=64)
    content_format: str = Field(default="REEL", min_length=2, max_length=64)
    cta_preference: str = Field(default="save_this_post", min_length=2, max_length=200)


class GenerateIdeasRequest(ReelContentBrief):
    """Request payload for POST /api/v1/reel-studio/ideas/generate."""

    count: int = Field(default=4, ge=1, le=8)
    save_to_library: bool = True


class ReelIdeaItem(BaseModel):
    """Single structured Reel concept item."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=4, max_length=220)
    topic: str = Field(min_length=2, max_length=200)
    category: str = Field(min_length=2, max_length=120)
    target_audience: str = Field(min_length=2, max_length=200)
    content_objective: str = Field(min_length=2, max_length=200)
    suggested_format: str = Field(min_length=2, max_length=64)
    estimated_duration: ReelDurationSeconds
    creative_angle: str = Field(min_length=6, max_length=500)
    supporting_evidence: str = Field(min_length=6, max_length=500)
    generation_mode: EngineGenerationMode = "deterministic_fallback"


class GenerateIdeasResponse(BaseModel):
    """Response payload for idea generation."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    project_id: uuid.UUID | None = None
    generation_mode: EngineGenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    ideas: list[ReelIdeaItem]


def _default_hook_styles() -> list[HookStyle]:
    return [
        "curiosity",
        "educational",
        "storytelling",
        "problem_solution",
        "question",
        "contrarian",
    ]


def _default_caption_styles() -> list[CaptionStyle]:
    return ["short", "detailed", "educational", "storytelling", "promotional"]


class GenerateHooksRequest(ReelContentBrief):
    """Request payload for POST /api/v1/reel-studio/hooks/generate."""

    styles: list[HookStyle] = Field(default_factory=_default_hook_styles)
    save_to_library: bool = True


class ReelHookItem(BaseModel):
    """Single categorized opening hook without engagement bait."""

    model_config = ConfigDict(extra="forbid")

    style: HookStyle
    hook_text: str = Field(min_length=6, max_length=400)
    delivery_note: str = Field(min_length=4, max_length=250)


class GenerateHooksResponse(BaseModel):
    """Response payload for opening hook generation."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    project_id: uuid.UUID | None = None
    generation_mode: EngineGenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    hooks: list[ReelHookItem]


class ReelSceneItem(BaseModel):
    """Single sequential scene inside a Reel production plan."""

    model_config = ConfigDict(extra="forbid")

    scene_number: int = Field(ge=1, le=20)
    duration_seconds: int = Field(ge=2, le=60)
    visual_direction: str = Field(min_length=4, max_length=400)
    voiceover: str = Field(min_length=2, max_length=500)
    on_screen_text: str = Field(min_length=1, max_length=200)
    transition_suggestion: str = Field(min_length=2, max_length=160)
    editing_notes: str = Field(min_length=2, max_length=240)


class VoiceoverScriptSection(BaseModel):
    """Clean narration text isolated from camera/visual directions."""

    model_config = ConfigDict(extra="forbid")

    language: ReelLanguage
    narration_text: str = Field(min_length=10, max_length=4000)
    estimated_word_count: int = Field(ge=1)
    target_duration_seconds: ReelDurationSeconds
    audio_note: str = (
        "Clean text voiceover script only; CreatorMitra does not synthesize audio files."
    )


class ReelScriptPayload(BaseModel):
    """Complete structured Reel script including scenes, voiceover, on-screen text, and CTA."""

    model_config = ConfigDict(extra="forbid")

    reel_title: str = Field(min_length=4, max_length=220)
    hook: str = Field(min_length=6, max_length=400)
    introduction: str = Field(min_length=6, max_length=600)
    main_content: list[str] = Field(min_length=1, max_length=8)
    scene_sequence: list[ReelSceneItem] = Field(min_length=2, max_length=12)
    voiceover: VoiceoverScriptSection
    on_screen_text: list[str] = Field(min_length=1, max_length=12)
    cta: str = Field(min_length=4, max_length=300)
    estimated_duration: ReelDurationSeconds
    total_scene_duration_seconds: int = Field(ge=5, le=120)
    duration_alignment_note: str
    caption_suggestion: str = Field(min_length=10, max_length=2000)


class GenerateScriptRequest(ReelContentBrief):
    """Request payload for POST /api/v1/reel-studio/scripts/generate."""

    save_to_library: bool = True
    project_id: uuid.UUID | None = None


class GenerateScriptResponse(BaseModel):
    """Response payload for full Reel script generation."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    project_id: uuid.UUID | None = None
    version_number: int | None = None
    generation_mode: EngineGenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    script: ReelScriptPayload


class GenerateCaptionsRequest(ReelContentBrief):
    """Request payload for POST /api/v1/reel-studio/captions/generate."""

    include_emojis: bool = False
    styles: list[CaptionStyle] = Field(default_factory=_default_caption_styles)
    save_to_library: bool = True


class CaptionVariantItem(BaseModel):
    """Single style-specific Instagram caption + ethical CTA pairing."""

    model_config = ConfigDict(extra="forbid")

    style: CaptionStyle
    caption_text: str = Field(min_length=10, max_length=2200)
    cta_line: str = Field(min_length=4, max_length=300)
    includes_emojis: bool = False


class GenerateCaptionsResponse(BaseModel):
    """Response payload for caption & CTA variants."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    project_id: uuid.UUID | None = None
    generation_mode: EngineGenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    captions: list[CaptionVariantItem]
    cta_options: list[str]


class GenerateHashtagsRequest(ReelContentBrief):
    """Request payload for POST /api/v1/reel-studio/hashtags/generate."""

    save_to_library: bool = True


class HashtagGroupsPayload(BaseModel):
    """Grouped discovery hashtags without viral-reach guarantees."""

    model_config = ConfigDict(extra="forbid")

    broad: list[str] = Field(min_length=1, max_length=10)
    niche: list[str] = Field(min_length=1, max_length=10)
    topic_specific: list[str] = Field(min_length=1, max_length=10)
    usage_note: str = (
        "Relevant topical tags to help categorize your Reel; reach depends on retention and fit."
    )


class GenerateHashtagsResponse(BaseModel):
    """Response payload for categorized hashtags."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    project_id: uuid.UUID | None = None
    generation_mode: EngineGenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    hashtags: HashtagGroupsPayload


class GenerateScenesRequest(ReelContentBrief):
    """Request payload for POST /api/v1/reel-studio/scenes/generate."""

    hook_override: str | None = Field(default=None, max_length=400)
    key_points: list[str] = Field(default_factory=list, max_length=6)
    save_to_library: bool = True


class GenerateScenesResponse(BaseModel):
    """Response payload for standalone Scene Planner & clean Voiceover breakdown."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    project_id: uuid.UUID | None = None
    generation_mode: EngineGenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    estimated_duration: ReelDurationSeconds
    total_scene_duration_seconds: int
    scenes: list[ReelSceneItem]
    voiceover: VoiceoverScriptSection


class RepurposeContentRequest(BaseModel):
    """Request payload for POST /api/v1/reel-studio/repurpose."""

    model_config = ConfigDict(extra="forbid")

    creator_id: uuid.UUID | None = None
    source_type: ProvenanceSource | None = None
    source_media_id: uuid.UUID | None = None
    source_project_id: uuid.UUID | None = None
    source_text: str | None = Field(default=None, max_length=4000)
    target_format: RepurposeTargetFormat = "reel_script"
    language: ReelLanguage = "english"
    duration_seconds: ReelDurationSeconds = 30
    tone: str = Field(default="clear, practical", min_length=2, max_length=64)
    save_to_library: bool = True


class RepurposedContentPayload(BaseModel):
    """Transformed content asset preserving original owner provenance."""

    model_config = ConfigDict(extra="forbid")

    target_format: RepurposeTargetFormat
    source_reference_label: str
    source_provenance: ProvenanceSource | Literal["creator_draft"]
    title: str = Field(min_length=4, max_length=220)
    hook_or_headline: str = Field(min_length=4, max_length=400)
    body_sections: list[str] = Field(min_length=1, max_length=12)
    caption_draft: str = Field(min_length=10, max_length=2200)
    cta_suggestion: str = Field(min_length=4, max_length=300)
    originality_note: str


class RepurposeContentResponse(BaseModel):
    """Response payload for content repurposing."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    project_id: uuid.UUID | None = None
    generation_mode: EngineGenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    repurposed: RepurposedContentPayload


class CreateReelProjectRequest(BaseModel):
    """Explicit save request for POST /api/v1/reel-studio/projects."""

    model_config = ConfigDict(extra="forbid")

    creator_id: uuid.UUID | None = None
    source_type: ProvenanceSource | None = None
    title: str = Field(min_length=2, max_length=220)
    topic: str = Field(min_length=2, max_length=220)
    content_category: str = Field(default="Creator Education", min_length=2, max_length=120)
    content_type: ProjectContentType = "reel_script"
    status: ProjectStatus = "saved"
    target_audience: str = Field(default="Creators", min_length=2, max_length=220)
    content_objective: str = Field(default="Save & educate", min_length=2, max_length=220)
    duration_seconds: ReelDurationSeconds = 30
    language: ReelLanguage = "english"
    tone: str = Field(default="clear, practical", min_length=2, max_length=64)
    content_format: str = Field(default="REEL", min_length=2, max_length=64)
    cta_preference: str = Field(default="save_this_post", min_length=2, max_length=200)
    brief_json: dict[str, Any] = Field(default_factory=dict)
    content_json: dict[str, Any] = Field(default_factory=dict)
    generation_mode: GenerationMode = "user_edited"
    ai_provider: AIProviderName = "manual"
    change_note: str | None = Field(default="Created in Reel Studio", max_length=240)


class UpdateReelProjectRequest(BaseModel):
    """Edit/archive/save request for PATCH /api/v1/reel-studio/projects/{project_id}."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=220)
    content_category: str | None = Field(default=None, min_length=2, max_length=120)
    status: ProjectStatus | None = None
    duration_seconds: ReelDurationSeconds | None = None
    language: ReelLanguage | None = None
    tone: str | None = Field(default=None, min_length=2, max_length=64)
    cta_preference: str | None = Field(default=None, min_length=2, max_length=200)
    content_json: dict[str, Any] | None = None
    change_note: str | None = Field(default="Edited in Reel Studio", max_length=240)


class ReelContentVersionResponse(BaseModel):
    """Version snapshot metadata attached to a ReelProject detail response."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    version_number: int
    generation_mode: GenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    change_note: str | None = None
    content_json: dict[str, Any]
    created_at: datetime


class ReelProjectSummary(BaseModel):
    """Content Library item summary."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    creator_profile_id: uuid.UUID | None = None
    source_type: ProvenanceSource | None = None
    title: str
    topic: str
    content_category: str
    content_type: ProjectContentType
    status: ProjectStatus
    duration_seconds: int
    language: ReelLanguage
    tone: str
    latest_version_number: int
    generation_mode: GenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class ReelProjectDetailResponse(ReelProjectSummary):
    """Full editable Reel Studio project including brief, current content & version history."""

    target_audience: str
    content_objective: str
    content_format: str
    cta_preference: str
    brief_json: dict[str, Any]
    current_content_json: dict[str, Any]
    versions: list[ReelContentVersionResponse] = Field(default_factory=list)


class StudioDashboardStats(BaseModel):
    """Live database counts shown inside the AI Reel Studio dashboard."""

    model_config = ConfigDict(extra="forbid")

    total_projects: int
    draft_count: int
    saved_count: int
    archived_count: int
    saved_ideas_count: int
    total_assets_count: int


class ReelProjectsListResponse(BaseModel):
    """Paginated Content Library list plus live dashboard counts."""

    model_config = ConfigDict(extra="forbid")

    items: list[ReelProjectSummary]
    pagination: PaginationMeta
    stats: StudioDashboardStats


# ---------------------------------------------------------------------------
# Strict AI JSON Output Validation Contracts (used with generate_validated_json)
# ---------------------------------------------------------------------------
class _AIHookDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    style: HookStyle
    hook_text: str = Field(min_length=6, max_length=400)
    delivery_note: str = Field(min_length=4, max_length=250)


class _AIIdeaDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=4, max_length=220)
    suggested_format: str = Field(min_length=2, max_length=64)
    creative_angle: str = Field(min_length=6, max_length=500)
    supporting_evidence: str = Field(min_length=6, max_length=500)


class AIRelIdeasOutput(BaseModel):
    """Validated AI output for Reel Idea generation."""

    model_config = ConfigDict(extra="forbid")
    ideas: list[_AIIdeaDraft] = Field(min_length=1, max_length=8)


class AIHooksOutput(BaseModel):
    """Validated AI output for Reel Hook generation."""

    model_config = ConfigDict(extra="forbid")
    hooks: list[_AIHookDraft] = Field(min_length=1, max_length=10)


class _AISceneDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene_number: int = Field(ge=1, le=20)
    duration_seconds: int = Field(ge=2, le=60)
    visual_direction: str = Field(min_length=4, max_length=400)
    voiceover: str = Field(min_length=2, max_length=500)
    on_screen_text: str = Field(min_length=1, max_length=200)
    transition_suggestion: str = Field(min_length=2, max_length=160)
    editing_notes: str = Field(min_length=2, max_length=240)


class AIScriptOutput(BaseModel):
    """Validated AI output for full Reel script generation."""

    model_config = ConfigDict(extra="forbid")
    reel_title: str = Field(min_length=4, max_length=220)
    hook: str = Field(min_length=6, max_length=400)
    introduction: str = Field(min_length=6, max_length=600)
    main_content: list[str] = Field(min_length=1, max_length=8)
    scene_sequence: list[_AISceneDraft] = Field(min_length=2, max_length=12)
    voiceover_narration: str = Field(min_length=10, max_length=4000)
    on_screen_text: list[str] = Field(min_length=1, max_length=12)
    cta: str = Field(min_length=4, max_length=300)
    caption_suggestion: str = Field(min_length=10, max_length=2000)


class _AICaptionDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    style: CaptionStyle
    caption_text: str = Field(min_length=10, max_length=2200)
    cta_line: str = Field(min_length=4, max_length=300)


class AICaptionsOutput(BaseModel):
    """Validated AI output for captions + CTA variants."""

    model_config = ConfigDict(extra="forbid")
    captions: list[_AICaptionDraft] = Field(min_length=1, max_length=8)
    cta_options: list[str] = Field(min_length=1, max_length=8)


class AIHashtagsOutput(BaseModel):
    """Validated AI output for grouped hashtags."""

    model_config = ConfigDict(extra="forbid")
    broad: list[str] = Field(min_length=1, max_length=10)
    niche: list[str] = Field(min_length=1, max_length=10)
    topic_specific: list[str] = Field(min_length=1, max_length=10)


class AIScenesOutput(BaseModel):
    """Validated AI output for standalone scene planning."""

    model_config = ConfigDict(extra="forbid")
    scenes: list[_AISceneDraft] = Field(min_length=2, max_length=12)
    voiceover_narration: str = Field(min_length=10, max_length=4000)


class AIRepurposeOutput(BaseModel):
    """Validated AI output for content repurposing."""

    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=4, max_length=220)
    hook_or_headline: str = Field(min_length=4, max_length=400)
    body_sections: list[str] = Field(min_length=1, max_length=12)
    caption_draft: str = Field(min_length=10, max_length=2200)
    cta_suggestion: str = Field(min_length=4, max_length=300)
