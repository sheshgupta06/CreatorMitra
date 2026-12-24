import { apiRequest } from "./api-client";

export interface ContentOptimizationItem {
  category: "hook" | "hashtags" | "cta" | "follow_up";
  title: string;
  suggestion: string;
  is_ai_generated: boolean;
}

export interface ContentAnalyzeRequest {
  creator_profile_id?: string | null;
  media_id?: string | null;
  content_url?: string | null;
  caption?: string | null;
  content_type?: "REEL" | "POST" | "CAROUSEL" | "UPLOAD";
}

export interface ContentAnalyzeResponse {
  media_id: string | null;
  content_type: string;
  content_url: string | null;
  caption: string;
  published_at: string | null;
  metrics: {
    views: number | null;
    reach: number | null;
    likes: number | null;
    comments: number | null;
    shares: number | null;
    saves: number | null;
    engagement_rate_by_reach: number | null;
  };
  caption_analysis: {
    word_count: number;
    line_count: number;
    opening_line: string;
    has_cta: boolean;
    has_question: boolean;
    readability_note: string;
  };
  hashtag_analysis: {
    count: number;
    hashtags: string[];
    assessment: string;
  };
  strengths: string[];
  weaknesses: string[];
  ai_optimizations: ContentOptimizationItem[];
  is_ai_generated_summary: boolean;
  disclaimer: string;
}

export type CalendarContentType = "REEL" | "CAROUSEL" | "POST" | "STORY";
export type CalendarStatus = "draft" | "planned" | "scheduled" | "published";

export interface CalendarEntry {
  id: string;
  creator_profile_id: string | null;
  title: string;
  content_type: CalendarContentType;
  status: CalendarStatus;
  scheduled_date: string;
  scheduled_time: string | null;
  caption_notes: string | null;
  hashtags: string[];
  source_idea_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface CalendarEntryListResponse {
  items: CalendarEntry[];
  counts: {
    total: number;
    draft: number;
    planned: number;
    scheduled: number;
    published: number;
  };
  publishing_supported: boolean;
  publishing_notice: string;
}

export interface CalendarEntryCreatePayload {
  creator_profile_id?: string | null;
  title: string;
  content_type: CalendarContentType;
  status: CalendarStatus;
  scheduled_date: string;
  scheduled_time?: string | null;
  caption_notes?: string | null;
  hashtags?: string[];
}

export interface CalendarEntryUpdatePayload {
  creator_profile_id?: string | null;
  title?: string;
  content_type?: CalendarContentType;
  status?: CalendarStatus;
  scheduled_date?: string;
  scheduled_time?: string | null;
  caption_notes?: string | null;
  hashtags?: string[];
}

export interface DiscoveryCreatorItem {
  creator_profile_id: string | null;
  username: string;
  full_name: string | null;
  profile_picture_url: string | null;
  followers_count: number | null;
  following_count: number | null;
  media_count: number | null;
  niche: string | null;
  category: string | null;
  source_type: string;
  is_saved: boolean;
  profile_url: string;
}

export interface DiscoverySearchResponse {
  items: DiscoveryCreatorItem[];
  total: number;
  broad_search_supported: boolean;
  limitation_notice: string;
}

export interface SavedDiscoveryCreator {
  id: string;
  creator_profile_id: string | null;
  username: string;
  full_name: string | null;
  profile_picture_url: string | null;
  followers_count: number | null;
  following_count: number | null;
  media_count: number | null;
  niche: string | null;
  notes: string | null;
  source_type: string;
  created_at: string;
}

export interface MCPToolItem {
  name: string;
  description: string;
  category: string;
  availability: "ready" | "system" | "planned";
  input_schema: Record<string, unknown>;
}

export interface MCPStatusResponse {
  server_name: string;
  status: "healthy" | "degraded";
  protocol_version: string;
  transport: string;
  last_checked_at: string;
  database_status: "ok" | "unavailable";
  redis_status: "ok" | "unavailable";
  registered_tools_count: number;
  endpoint_url: string;
}

export interface MCPTestConnectionResponse {
  success: boolean;
  status: "healthy" | "degraded";
  latency_ms: number;
  checked_at: string;
  checks: Record<string, string>;
  message: string;
}

export const modulesApi = {
  analyzeContent: (payload: ContentAnalyzeRequest, baseUrlOverride?: string) =>
    apiRequest<ContentAnalyzeResponse>("/intelligence/analyze-content", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  listCalendarEntries: (
    params: {
      creator_profile_id?: string;
      status?: CalendarStatus;
      content_type?: CalendarContentType;
    } = {},
    baseUrlOverride?: string
  ) => {
    const qs = new URLSearchParams();
    if (params.creator_profile_id) qs.set("creator_profile_id", params.creator_profile_id);
    if (params.status) qs.set("status", params.status);
    if (params.content_type) qs.set("content_type", params.content_type);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<CalendarEntryListResponse>(`/calendar/entries${suffix}`, {
      method: "GET",
      baseUrlOverride,
    });
  },

  createCalendarEntry: (
    payload: CalendarEntryCreatePayload,
    baseUrlOverride?: string
  ) =>
    apiRequest<CalendarEntry>("/calendar/entries", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  updateCalendarEntry: (
    entryId: string,
    payload: CalendarEntryUpdatePayload,
    baseUrlOverride?: string
  ) =>
    apiRequest<CalendarEntry>(`/calendar/entries/${encodeURIComponent(entryId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  deleteCalendarEntry: (entryId: string, baseUrlOverride?: string) =>
    apiRequest<void>(`/calendar/entries/${encodeURIComponent(entryId)}`, {
      method: "DELETE",
      baseUrlOverride,
    }),

  importCalendarIdeas: (
    creatorProfileId?: string | null,
    baseUrlOverride?: string
  ) =>
    apiRequest<{ imported_count: number; items: CalendarEntry[] }>(
      "/calendar/import-ideas",
      {
        method: "POST",
        body: JSON.stringify({
          creator_profile_id: creatorProfileId ?? null,
          limit: 5,
        }),
        baseUrlOverride,
      }
    ),

  searchDiscovery: (
    params: {
      q?: string;
      niche?: string;
      min_followers?: number;
      max_followers?: number;
    } = {},
    baseUrlOverride?: string
  ) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.niche) qs.set("niche", params.niche);
    if (params.min_followers !== undefined)
      qs.set("min_followers", String(params.min_followers));
    if (params.max_followers !== undefined)
      qs.set("max_followers", String(params.max_followers));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<DiscoverySearchResponse>(`/discovery/search${suffix}`, {
      method: "GET",
      baseUrlOverride,
    });
  },

  listSavedDiscovery: (baseUrlOverride?: string) =>
    apiRequest<{ items: SavedDiscoveryCreator[] }>("/discovery/saved", {
      method: "GET",
      baseUrlOverride,
    }),

  saveDiscoveryCreator: (
    creator: DiscoveryCreatorItem,
    baseUrlOverride?: string
  ) =>
    apiRequest<SavedDiscoveryCreator>("/discovery/saved", {
      method: "POST",
      body: JSON.stringify({
        creator_profile_id: creator.creator_profile_id,
        username: creator.username,
        full_name: creator.full_name,
        profile_picture_url: creator.profile_picture_url,
        followers_count: creator.followers_count,
        following_count: creator.following_count,
        media_count: creator.media_count,
        niche: creator.niche,
        source_type: creator.source_type,
      }),
      baseUrlOverride,
    }),

  deleteSavedDiscovery: (savedId: string, baseUrlOverride?: string) =>
    apiRequest<void>(`/discovery/saved/${encodeURIComponent(savedId)}`, {
      method: "DELETE",
      baseUrlOverride,
    }),

  getMcpStatus: (baseUrlOverride?: string) =>
    apiRequest<MCPStatusResponse>("/mcp/status", {
      method: "GET",
      baseUrlOverride,
    }),

  listMcpTools: (baseUrlOverride?: string) =>
    apiRequest<{ items: MCPToolItem[]; total: number }>("/mcp/tools", {
      method: "GET",
      baseUrlOverride,
    }),

  testMcpConnection: (baseUrlOverride?: string) =>
    apiRequest<MCPTestConnectionResponse>("/mcp/test-connection", {
      method: "POST",
      body: JSON.stringify({}),
      baseUrlOverride,
    }),
};
