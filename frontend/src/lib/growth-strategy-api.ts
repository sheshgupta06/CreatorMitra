import { apiRequest } from "./api-client";
import type { ProvenanceSource } from "./creator-data-types";
import type {
  ActionPlanBundleResponse,
  ActionPlanTaskItem,
  ContentIdeaFormat,
  ContentIdeasListResponse,
  GenerateContentIdeasPayload,
  GenerateGrowthStrategyPayload,
  GrowthRecommendationItem,
  GrowthStrategyResponse,
  PlanHorizon,
  PriorityLevel,
  RecommendationCategory,
  RecommendationFeedbackPayload,
  RecommendationsListResponse,
  TaskStatus,
} from "./growth-strategy-types";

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

export const growthStrategyApi = {
  generateStrategy: (payload: GenerateGrowthStrategyPayload = {}, baseUrlOverride?: string) =>
    apiRequest<GrowthStrategyResponse>("/growth-strategy/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  getLatestStrategy: (
    params: { creator_id?: string; source_type?: ProvenanceSource } = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<GrowthStrategyResponse>(
      `/growth-strategy${buildQueryString({
        creator_id: params.creator_id,
        source_type: params.source_type,
      })}`,
      { method: "GET", baseUrlOverride }
    ),

  getStrategyById: (strategyId: string, versionNumber?: number, baseUrlOverride?: string) =>
    apiRequest<GrowthStrategyResponse>(
      `/growth-strategy/${encodeURIComponent(strategyId)}${buildQueryString({
        version_number: versionNumber,
      })}`,
      { method: "GET", baseUrlOverride }
    ),

  listRecommendations: (
    params: {
      strategy_id?: string;
      creator_id?: string;
      source_type?: ProvenanceSource;
      category?: RecommendationCategory;
      priority?: PriorityLevel;
      page?: number;
      page_size?: number;
    } = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<RecommendationsListResponse>(
      `/growth-strategy/recommendations${buildQueryString({
        strategy_id: params.strategy_id,
        creator_id: params.creator_id,
        source_type: params.source_type,
        category: params.category,
        priority: params.priority,
        page: params.page,
        page_size: params.page_size,
      })}`,
      { method: "GET", baseUrlOverride }
    ),

  listContentIdeas: (
    params: {
      creator_id?: string;
      source_type?: ProvenanceSource;
      format_type?: ContentIdeaFormat;
      content_category?: string;
      page?: number;
      page_size?: number;
    } = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<ContentIdeasListResponse>(
      `/growth-strategy/content-ideas${buildQueryString({
        creator_id: params.creator_id,
        source_type: params.source_type,
        format_type: params.format_type,
        content_category: params.content_category,
        page: params.page,
        page_size: params.page_size,
      })}`,
      { method: "GET", baseUrlOverride }
    ),

  generateContentIdeas: (
    payload: GenerateContentIdeasPayload = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<ContentIdeasListResponse>("/growth-strategy/content-ideas/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  getActionPlan: (
    params: {
      strategy_id?: string;
      creator_id?: string;
      source_type?: ProvenanceSource;
      plan_horizon?: PlanHorizon;
    } = {},
    baseUrlOverride?: string
  ) =>
    apiRequest<ActionPlanBundleResponse>(
      `/growth-strategy/action-plan${buildQueryString({
        strategy_id: params.strategy_id,
        creator_id: params.creator_id,
        source_type: params.source_type,
        plan_horizon: params.plan_horizon,
      })}`,
      { method: "GET", baseUrlOverride }
    ),

  updateTaskStatus: (taskId: string, status: TaskStatus, baseUrlOverride?: string) =>
    apiRequest<ActionPlanTaskItem>(`/growth-strategy/tasks/${encodeURIComponent(taskId)}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
      baseUrlOverride,
    }),

  submitRecommendationFeedback: (
    recommendationId: string,
    payload: RecommendationFeedbackPayload,
    baseUrlOverride?: string
  ) =>
    apiRequest<GrowthRecommendationItem>(
      `/growth-strategy/recommendations/${encodeURIComponent(recommendationId)}/feedback`,
      {
        method: "POST",
        body: JSON.stringify(payload),
        baseUrlOverride,
      }
    ),
};
