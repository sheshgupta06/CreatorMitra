import { apiRequest } from "./api-client";
import type {
  AudienceInsightsListResponse,
  AudienceInsightsQueryParams,
  ContentCategoryListResponse,
  CreatorMediaListResponse,
  CreatorMediaQueryParams,
  CreatorProfileDetail,
  CreatorProfileListResponse,
  CreatorProfileUpdatePayload,
  MediaMetricsDetailResponse,
  PerformanceHistoryResponse,
  PerformanceQueryParams,
  ProvenanceSource,
} from "./creator-data-types";

function buildQueryString(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export const creatorDataApi = {
  getMyCreatorProfile: (sourceType?: ProvenanceSource, baseUrlOverride?: string) =>
    apiRequest<CreatorProfileDetail>(
      `/creators/me${buildQueryString({ source_type: sourceType })}`,
      {
        method: "GET",
        baseUrlOverride,
      }
    ),

  listMyCreatorProfiles: (
    params: {
      page?: number;
      page_size?: number;
      source_type?: ProvenanceSource;
      include_synthetic?: boolean;
      include_public_research?: boolean;
    } = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<CreatorProfileListResponse>(
      `/creators${buildQueryString({
        page: params.page,
        page_size: params.page_size,
        source_type: params.source_type,
        include_synthetic: params.include_synthetic,
        include_public_research: params.include_public_research,
      })}`,
      {
        method: "GET",
        baseUrlOverride,
      }
    ),

  getCreatorProfile: (creatorId: string, baseUrlOverride?: string) =>
    apiRequest<CreatorProfileDetail>(`/creators/${encodeURIComponent(creatorId)}`, {
      method: "GET",
      baseUrlOverride,
    }),

  updateMyCreatorProfile: (
    payload: CreatorProfileUpdatePayload,
    baseUrlOverride?: string
  ) =>
    apiRequest<CreatorProfileDetail>("/creators/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  listContentCategories: (baseUrlOverride?: string) =>
    apiRequest<ContentCategoryListResponse>("/categories", {
      method: "GET",
      baseUrlOverride,
    }),

  listCreatorMedia: (
    creatorId: string,
    params: CreatorMediaQueryParams = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<CreatorMediaListResponse>(
      `/creators/${encodeURIComponent(creatorId)}/media${buildQueryString({
        page: params.page,
        page_size: params.page_size,
        media_type: params.media_type,
        media_product_type: params.media_product_type,
        source_type: params.source_type,
        published_after: params.published_after,
        published_before: params.published_before,
      })}`,
      {
        method: "GET",
        baseUrlOverride,
      }
    ),

  getMediaMetrics: (mediaId: string, baseUrlOverride?: string) =>
    apiRequest<MediaMetricsDetailResponse>(`/media/${encodeURIComponent(mediaId)}/metrics`, {
      method: "GET",
      baseUrlOverride,
    }),

  getCreatorPerformance: (
    creatorId: string,
    params: PerformanceQueryParams = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<PerformanceHistoryResponse>(
      `/creators/${encodeURIComponent(creatorId)}/performance${buildQueryString({
        page: params.page,
        page_size: params.page_size,
        start_date: params.start_date,
        end_date: params.end_date,
        media_id: params.media_id,
        source_type: params.source_type,
      })}`,
      {
        method: "GET",
        baseUrlOverride,
      }
    ),

  getCreatorAudienceInsights: (
    creatorId: string,
    params: AudienceInsightsQueryParams = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<AudienceInsightsListResponse>(
      `/creators/${encodeURIComponent(creatorId)}/audience-insights${buildQueryString({
        page: params.page,
        page_size: params.page_size,
        breakdown_type: params.breakdown_type,
        metric_name: params.metric_name,
        period: params.period,
        source_type: params.source_type,
      })}`,
      {
        method: "GET",
        baseUrlOverride,
      }
    ),
};
