import { apiRequest } from "./api-client";
import type {
  BrandVoiceProfilePayload,
  BrandVoiceResponse,
  CaptionStyle,
  CreateReelProjectPayload,
  GenerateCaptionsResponse,
  GenerateHashtagsResponse,
  GenerateHooksResponse,
  GenerateIdeasResponse,
  GenerateScenesResponse,
  GenerateScriptResponse,
  HookStyle,
  ProjectContentType,
  ProjectStatus,
  ReelContentBrief,
  ReelDurationSeconds,
  ReelProjectDetailResponse,
  ReelProjectsListResponse,
  ReelSceneItem,
  ReelScriptPayload,
  RepurposeContentRequest,
  RepurposeContentResponse,
  UpdateReelProjectPayload,
} from "./reel-studio-types";

function buildQueryString(
  params: Record<string, string | number | boolean | undefined | null>
): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export function validateReelBrief(brief: ReelContentBrief): string | null {
  if (brief.topic.trim().length < 2) {
    return "Please enter a topic (at least 2 characters) before generating.";
  }
  if (brief.content_category.trim().length < 2) {
    return "Please specify a content category.";
  }
  if (brief.target_audience.trim().length < 2) {
    return "Please describe your target audience.";
  }
  return null;
}

export function computeTotalSceneSeconds(scenes: readonly ReelSceneItem[]): number {
  return scenes.reduce((sum, item) => sum + Math.max(0, Number(item.duration_seconds) || 0), 0);
}

export function formatScriptExportText(
  script: ReelScriptPayload,
  durationSeconds: ReelDurationSeconds
): string {
  const lines = [
    `TITLE: ${script.reel_title}`,
    `TARGET DURATION: ${durationSeconds}s (Scenes Total: ${computeTotalSceneSeconds(script.scene_sequence)}s)`,
    `LANGUAGE: ${script.voiceover.language}`,
    "",
    `HOOK:`,
    script.hook,
    "",
    `INTRODUCTION:`,
    script.introduction,
    "",
    `MAIN POINTS:`,
    ...script.main_content.map((pt, i) => `${i + 1}. ${pt}`),
    "",
    `SCENE SEQUENCE:`,
    ...script.scene_sequence.map(
      (s) =>
        `[Scene ${s.scene_number} - ${s.duration_seconds}s] Visual: ${s.visual_direction} | Text: ${s.on_screen_text} | VO: ${s.voiceover}`
    ),
    "",
    `CLEAN VOICEOVER (${script.voiceover.estimated_word_count} words):`,
    script.voiceover.narration_text,
    "",
    `CTA: ${script.cta}`,
    "",
    `CAPTION SUGGESTION:`,
    script.caption_suggestion,
    "",
    "NOTE: CreatorMitra prepares production scripts only; review and publish manually to Instagram.",
  ];
  return lines.join("\n");
}

export const reelStudioApi = {
  generateIdeas: (
    payload: ReelContentBrief & { count?: number; save_to_library?: boolean },
    baseUrlOverride?: string
  ) =>
    apiRequest<GenerateIdeasResponse>("/reel-studio/ideas/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  generateHooks: (
    payload: ReelContentBrief & { styles?: HookStyle[]; save_to_library?: boolean },
    baseUrlOverride?: string
  ) =>
    apiRequest<GenerateHooksResponse>("/reel-studio/hooks/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  generateScript: (
    payload: ReelContentBrief & { save_to_library?: boolean; project_id?: string | null },
    baseUrlOverride?: string
  ) =>
    apiRequest<GenerateScriptResponse>("/reel-studio/scripts/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  generateCaptions: (
    payload: ReelContentBrief & {
      include_emojis?: boolean;
      styles?: CaptionStyle[];
      save_to_library?: boolean;
    },
    baseUrlOverride?: string
  ) =>
    apiRequest<GenerateCaptionsResponse>("/reel-studio/captions/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  generateHashtags: (
    payload: ReelContentBrief & { save_to_library?: boolean },
    baseUrlOverride?: string
  ) =>
    apiRequest<GenerateHashtagsResponse>("/reel-studio/hashtags/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  generateScenes: (
    payload: ReelContentBrief & {
      hook_override?: string | null;
      key_points?: string[];
      save_to_library?: boolean;
    },
    baseUrlOverride?: string
  ) =>
    apiRequest<GenerateScenesResponse>("/reel-studio/scenes/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  repurposeContent: (payload: RepurposeContentRequest, baseUrlOverride?: string) =>
    apiRequest<RepurposeContentResponse>("/reel-studio/repurpose", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  listProjects: (
    params: {
      search?: string;
      content_type?: ProjectContentType;
      content_category?: string;
      status?: ProjectStatus;
      page?: number;
      page_size?: number;
    } = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<ReelProjectsListResponse>(
      `/reel-studio/projects${buildQueryString({
        search: params.search,
        content_type: params.content_type,
        content_category: params.content_category,
        status: params.status,
        page: params.page,
        page_size: params.page_size,
      })}`,
      { method: "GET", baseUrlOverride }
    ),

  createProject: (payload: CreateReelProjectPayload, baseUrlOverride?: string) =>
    apiRequest<ReelProjectDetailResponse>("/reel-studio/projects", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  getProject: (projectId: string, baseUrlOverride?: string) =>
    apiRequest<ReelProjectDetailResponse>(
      `/reel-studio/projects/${encodeURIComponent(projectId)}`,
      { method: "GET", baseUrlOverride }
    ),

  updateProject: (
    projectId: string,
    payload: UpdateReelProjectPayload,
    baseUrlOverride?: string
  ) =>
    apiRequest<ReelProjectDetailResponse>(
      `/reel-studio/projects/${encodeURIComponent(projectId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
        baseUrlOverride,
      }
    ),

  deleteProject: (projectId: string, baseUrlOverride?: string) =>
    apiRequest<void>(`/reel-studio/projects/${encodeURIComponent(projectId)}`, {
      method: "DELETE",
      baseUrlOverride,
    }),

  getBrandVoice: (creatorId?: string, baseUrlOverride?: string) =>
    apiRequest<BrandVoiceResponse>(
      `/reel-studio/brand-voice${buildQueryString({ creator_id: creatorId })}`,
      { method: "GET", baseUrlOverride }
    ),

  upsertBrandVoice: (payload: BrandVoiceProfilePayload, baseUrlOverride?: string) =>
    apiRequest<BrandVoiceResponse>("/reel-studio/brand-voice", {
      method: "PUT",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),
};

