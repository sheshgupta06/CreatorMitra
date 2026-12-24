import type { PaginationMeta, ProvenanceSource } from "./creator-data-types";

export type ReelLanguage = "english" | "hindi" | "hinglish";
export type ReelDurationSeconds = 15 | 30 | 45 | 60;
export type GenerationMode = "ai_generated" | "deterministic_fallback" | "user_edited";
export type EngineGenerationMode = "ai_generated" | "deterministic_fallback";
export type AIProviderName = "deterministic" | "gemini" | "openai" | "manual";
export type ProjectStatus = "draft" | "saved" | "archived";
export type ProjectContentType =
  | "reel_script"
  | "reel_idea"
  | "hook_pack"
  | "caption_pack"
  | "hashtag_pack"
  | "scene_plan"
  | "repurposed_content";
export type HookStyle =
  | "curiosity"
  | "educational"
  | "storytelling"
  | "problem_solution"
  | "question"
  | "contrarian";
export type CaptionStyle = "short" | "detailed" | "educational" | "storytelling" | "promotional";
export type RepurposeTargetFormat =
  | "reel_script"
  | "carousel_outline"
  | "short_caption"
  | "long_caption"
  | "educational_post"
  | "storytelling_format";

export interface BrandVoiceProfilePayload {
  creator_id?: string | null;
  brand_personality: string;
  preferred_tone: string;
  language_preference: ReelLanguage;
  audience_type: string;
  words_to_use: string[];
  words_to_avoid: string[];
  writing_style: string;
}

export interface BrandVoiceResponse {
  id: string | null;
  creator_profile_id: string;
  brand_personality: string;
  preferred_tone: string;
  language_preference: ReelLanguage;
  audience_type: string;
  words_to_use: string[];
  words_to_avoid: string[];
  writing_style: string;
  is_default: boolean;
  updated_at: string | null;
}

export interface ReelContentBrief {
  creator_id?: string | null;
  source_type?: ProvenanceSource | null;
  topic: string;
  content_category: string;
  target_audience: string;
  content_objective: string;
  duration_seconds: ReelDurationSeconds;
  language: ReelLanguage;
  tone: string;
  content_format: string;
  cta_preference: string;
}

export interface ReelIdeaItem {
  title: string;
  topic: string;
  category: string;
  target_audience: string;
  content_objective: string;
  suggested_format: string;
  estimated_duration: ReelDurationSeconds;
  creative_angle: string;
  supporting_evidence: string;
  generation_mode: EngineGenerationMode;
}

export interface GenerateIdeasResponse {
  creator_profile_id: string;
  project_id: string | null;
  generation_mode: EngineGenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  ideas: ReelIdeaItem[];
}

export interface ReelHookItem {
  style: HookStyle;
  hook_text: string;
  delivery_note: string;
}

export interface GenerateHooksResponse {
  creator_profile_id: string;
  project_id: string | null;
  generation_mode: EngineGenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  hooks: ReelHookItem[];
}

export interface ReelSceneItem {
  scene_number: number;
  duration_seconds: number;
  visual_direction: string;
  voiceover: string;
  on_screen_text: string;
  transition_suggestion: string;
  editing_notes: string;
}

export interface VoiceoverScriptSection {
  language: ReelLanguage;
  narration_text: string;
  estimated_word_count: number;
  target_duration_seconds: ReelDurationSeconds;
  audio_note: string;
}

export interface ReelScriptPayload {
  reel_title: string;
  hook: string;
  introduction: string;
  main_content: string[];
  scene_sequence: ReelSceneItem[];
  voiceover: VoiceoverScriptSection;
  on_screen_text: string[];
  cta: string;
  estimated_duration: ReelDurationSeconds;
  total_scene_duration_seconds: number;
  duration_alignment_note: string;
  caption_suggestion: string;
}

export interface GenerateScriptResponse {
  creator_profile_id: string;
  project_id: string | null;
  version_number: number | null;
  generation_mode: EngineGenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  script: ReelScriptPayload;
}

export interface CaptionVariantItem {
  style: CaptionStyle;
  caption_text: string;
  cta_line: string;
  includes_emojis: boolean;
}

export interface GenerateCaptionsResponse {
  creator_profile_id: string;
  project_id: string | null;
  generation_mode: EngineGenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  captions: CaptionVariantItem[];
  cta_options: string[];
}

export interface HashtagGroupsPayload {
  broad: string[];
  niche: string[];
  topic_specific: string[];
  usage_note: string;
}

export interface GenerateHashtagsResponse {
  creator_profile_id: string;
  project_id: string | null;
  generation_mode: EngineGenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  hashtags: HashtagGroupsPayload;
}

export interface GenerateScenesResponse {
  creator_profile_id: string;
  project_id: string | null;
  generation_mode: EngineGenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  estimated_duration: ReelDurationSeconds;
  total_scene_duration_seconds: number;
  scenes: ReelSceneItem[];
  voiceover: VoiceoverScriptSection;
}

export interface RepurposeContentRequest {
  creator_id?: string | null;
  source_type?: ProvenanceSource | null;
  source_media_id?: string | null;
  source_project_id?: string | null;
  source_text?: string | null;
  target_format: RepurposeTargetFormat;
  language: ReelLanguage;
  duration_seconds: ReelDurationSeconds;
  tone: string;
  save_to_library?: boolean;
}

export interface RepurposedContentPayload {
  target_format: RepurposeTargetFormat;
  source_reference_label: string;
  source_provenance: ProvenanceSource | "creator_draft";
  title: string;
  hook_or_headline: string;
  body_sections: string[];
  caption_draft: string;
  cta_suggestion: string;
  originality_note: string;
}

export interface RepurposeContentResponse {
  creator_profile_id: string;
  project_id: string | null;
  generation_mode: EngineGenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  repurposed: RepurposedContentPayload;
}

export interface ReelContentVersionResponse {
  id: string;
  version_number: number;
  generation_mode: GenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  change_note: string | null;
  content_json: Record<string, unknown>;
  created_at: string;
}

export interface ReelProjectSummary {
  id: string;
  creator_profile_id: string | null;
  source_type: ProvenanceSource | null;
  title: string;
  topic: string;
  content_category: string;
  content_type: ProjectContentType;
  status: ProjectStatus;
  duration_seconds: number;
  language: ReelLanguage;
  tone: string;
  latest_version_number: number;
  generation_mode: GenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReelProjectDetailResponse extends ReelProjectSummary {
  target_audience: string;
  content_objective: string;
  content_format: string;
  cta_preference: string;
  brief_json: Record<string, unknown>;
  current_content_json: Record<string, unknown>;
  versions: ReelContentVersionResponse[];
}

export interface StudioDashboardStats {
  total_projects: number;
  draft_count: number;
  saved_count: number;
  archived_count: number;
  saved_ideas_count: number;
  total_assets_count: number;
}

export interface ReelProjectsListResponse {
  items: ReelProjectSummary[];
  pagination: PaginationMeta;
  stats: StudioDashboardStats;
}

export interface CreateReelProjectPayload {
  creator_id?: string | null;
  source_type?: ProvenanceSource | null;
  title: string;
  topic: string;
  content_category: string;
  content_type: ProjectContentType;
  status: ProjectStatus;
  target_audience: string;
  content_objective: string;
  duration_seconds: ReelDurationSeconds;
  language: ReelLanguage;
  tone: string;
  content_format: string;
  cta_preference: string;
  brief_json: Record<string, unknown>;
  content_json: Record<string, unknown>;
  generation_mode?: GenerationMode;
  ai_provider?: AIProviderName;
  change_note?: string | null;
}

export interface UpdateReelProjectPayload {
  title?: string | null;
  content_category?: string | null;
  status?: ProjectStatus | null;
  duration_seconds?: ReelDurationSeconds | null;
  language?: ReelLanguage | null;
  tone?: string | null;
  cta_preference?: string | null;
  content_json?: Record<string, unknown> | null;
  change_note?: string | null;
}

