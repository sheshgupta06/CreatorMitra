import type { PaginationMeta, ProvenanceMetadata, ProvenanceSource } from "./creator-data-types";
import type { ConfidenceLevel } from "./intelligence-types";

export type RecommendationCategory =
  | "engagement_improvement"
  | "content_quality"
  | "content_consistency"
  | "niche_clarity"
  | "reel_optimization"
  | "audience_engagement"
  | "content_diversification"
  | "posting_strategy";

export type PriorityLevel = "critical" | "high" | "medium" | "low";
export type ImpactLevel = "high" | "medium" | "low";
export type EffortLevel = "low" | "medium" | "high";
export type GenerationMode = "ai_generated" | "deterministic_fallback";
export type AIProviderName = "deterministic" | "gemini" | "openai";
export type ContentIdeaFormat = "REEL" | "CAROUSEL" | "POST";
export type TaskStatus = "pending" | "in_progress" | "completed" | "skipped";
export type PlanHorizon = "7_day" | "30_day";
export type FeedbackStatus = "helpful" | "applied" | "planned" | "dismissed" | "not_relevant";

export interface RecommendationEvidenceItem {
  metric_key: string;
  observed_value: string;
  source_analyzer: string;
  note: string | null;
}

export interface KPIBenchmarkItem {
  kpi_name: string;
  current_value: string;
  target_direction: string;
  measurement_window: string;
  measurement_method: string;
}

export interface RoadmapPhaseItem {
  week_number: number;
  theme: string;
  objectives: string[];
  deliverables: string[];
}

export interface StrategyNarrativeDocument {
  creator_profile_summary: string;
  current_performance_assessment: string;
  strengths: string[];
  weaknesses: string[];
  growth_opportunities: string[];
  content_strategy: string[];
  engagement_improvement_strategy: string[];
  posting_consistency_recommendations: string[];
  priority_actions: string[];
  measurable_kpis: KPIBenchmarkItem[];
  roadmap_phases: RoadmapPhaseItem[];
  limitations: string[];
}

export interface RecommendationFeedbackSummary {
  id: string;
  helpful: boolean;
  status: FeedbackStatus;
  comment: string | null;
  updated_at: string;
}

export interface GrowthRecommendationItem {
  id: string;
  strategy_version_id: string;
  creator_profile_id: string;
  category: RecommendationCategory;
  title: string;
  priority: PriorityLevel;
  priority_score: number;
  impact_level: ImpactLevel;
  effort_level: EffortLevel;
  confidence_level: ConfidenceLevel;
  evidence: RecommendationEvidenceItem[];
  reasoning: string;
  expected_direction: string;
  required_action: string;
  measurement_method: string;
  source_type: ProvenanceSource;
  feedback: RecommendationFeedbackSummary | null;
  created_at: string;
}

export interface GeneratedContentIdeaItem {
  id: string;
  strategy_version_id: string | null;
  creator_profile_id: string;
  title: string;
  format_type: ContentIdeaFormat;
  opening_hook: string;
  video_outline: string[];
  caption_draft: string;
  cta_suggestion: string;
  content_category: string;
  intended_audience: string;
  content_objective: string;
  supporting_evidence: string;
  generation_mode: GenerationMode;
  ai_provider: AIProviderName;
  source_type: ProvenanceSource;
  created_at: string;
}

export interface ActionPlanTaskItem {
  id: string;
  action_plan_id: string;
  day_number: number;
  week_number: number | null;
  title: string;
  description: string;
  priority: PriorityLevel;
  estimated_effort_minutes: number;
  status: TaskStatus;
  expected_outcome: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ActionPlanItem {
  id: string;
  strategy_version_id: string;
  creator_profile_id: string;
  plan_horizon: PlanHorizon;
  title: string;
  summary: string;
  target_kpis: KPIBenchmarkItem[];
  roadmap_phases: RoadmapPhaseItem[];
  tasks: ActionPlanTaskItem[];
  source_type: ProvenanceSource;
  created_at: string;
}

export interface GrowthStrategyResponse {
  strategy_id: string;
  version_id: string;
  version_number: number;
  creator_profile_id: string;
  generation_mode: GenerationMode;
  ai_provider: AIProviderName;
  ai_model: string | null;
  fallback_reason: string | null;
  sample_size: number;
  confidence_level: ConfidenceLevel;
  coverage_ratio: number;
  analysis_period_start: string | null;
  analysis_period_end: string | null;
  narrative: StrategyNarrativeDocument;
  recommendations: GrowthRecommendationItem[];
  content_ideas: GeneratedContentIdeaItem[];
  action_plan_7_day: ActionPlanItem | null;
  action_plan_30_day: ActionPlanItem | null;
  provenance: ProvenanceMetadata;
  created_at: string;
}

export interface GenerateGrowthStrategyPayload {
  creator_id?: string | null;
  source_type?: ProvenanceSource | null;
  start_date?: string | null;
  end_date?: string | null;
  focus_goal?: string | null;
  idea_count?: number;
}

export interface GenerateContentIdeasPayload {
  creator_id?: string | null;
  source_type?: ProvenanceSource | null;
  count?: number;
  focus_topic?: string | null;
  format_preference?: ContentIdeaFormat | null;
}

export interface RecommendationFeedbackPayload {
  helpful: boolean;
  status: FeedbackStatus;
  comment?: string | null;
}

export interface RecommendationsListResponse {
  strategy_id: string;
  version_id: string;
  creator_profile_id: string;
  items: GrowthRecommendationItem[];
  pagination: PaginationMeta;
  provenance: ProvenanceMetadata;
}

export interface ContentIdeasListResponse {
  creator_profile_id: string;
  items: GeneratedContentIdeaItem[];
  pagination: PaginationMeta;
  provenance: ProvenanceMetadata;
}

export interface ActionPlanBundleResponse {
  strategy_id: string;
  version_id: string;
  creator_profile_id: string;
  plans: ActionPlanItem[];
  provenance: ProvenanceMetadata;
}
