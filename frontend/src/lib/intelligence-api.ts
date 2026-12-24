import { apiRequest } from "./api-client";
import type {
  ContentCategoriesResponse,
  ContentPerformanceResponse,
  CreatorScoreResponse,
  EngagementAnalysisResponse,
  GrowthAnalysisResponse,
  IntelligenceOverviewResponse,
  IntelligenceQueryParams,
  PostingPatternsResponse,
} from "./intelligence-types";

function buildIntelligenceQuery(params: IntelligenceQueryParams = {}): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export const intelligenceApi = {
  getOverview: (params: IntelligenceQueryParams = {}, baseUrlOverride?: string) =>
    apiRequest<IntelligenceOverviewResponse>(
      `/intelligence/overview${buildIntelligenceQuery(params)}`,
      { method: "GET", baseUrlOverride }
    ),

  getEngagement: (params: IntelligenceQueryParams = {}, baseUrlOverride?: string) =>
    apiRequest<EngagementAnalysisResponse>(
      `/intelligence/engagement${buildIntelligenceQuery(params)}`,
      { method: "GET", baseUrlOverride }
    ),

  getContentPerformance: (params: IntelligenceQueryParams = {}, baseUrlOverride?: string) =>
    apiRequest<ContentPerformanceResponse>(
      `/intelligence/content-performance${buildIntelligenceQuery(params)}`,
      { method: "GET", baseUrlOverride }
    ),

  getGrowth: (params: IntelligenceQueryParams = {}, baseUrlOverride?: string) =>
    apiRequest<GrowthAnalysisResponse>(
      `/intelligence/growth${buildIntelligenceQuery(params)}`,
      { method: "GET", baseUrlOverride }
    ),

  getContentCategories: (params: IntelligenceQueryParams = {}, baseUrlOverride?: string) =>
    apiRequest<ContentCategoriesResponse>(
      `/intelligence/content-categories${buildIntelligenceQuery(params)}`,
      { method: "GET", baseUrlOverride }
    ),

  getPostingPatterns: (params: IntelligenceQueryParams = {}, baseUrlOverride?: string) =>
    apiRequest<PostingPatternsResponse>(
      `/intelligence/posting-patterns${buildIntelligenceQuery(params)}`,
      { method: "GET", baseUrlOverride }
    ),

  getCreatorScore: (params: IntelligenceQueryParams = {}, baseUrlOverride?: string) =>
    apiRequest<CreatorScoreResponse>(
      `/intelligence/creator-score${buildIntelligenceQuery(params)}`,
      { method: "GET", baseUrlOverride }
    ),
};
