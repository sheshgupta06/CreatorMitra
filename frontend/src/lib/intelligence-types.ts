import type { PaginationMeta, ProvenanceMetadata, ProvenanceSource } from "./creator-data-types";

export type ConfidenceLevel = "insufficient" | "low" | "medium" | "high";

export type TrendDirection =
  | "improving"
  | "increasing"
  | "stable"
  | "decreasing"
  | "declining"
  | "insufficient_data";

export interface IntelligenceExplainability {
  analysis_period_start: string | null;
  analysis_period_end: string | null;
  analysis_days: number | null;
  sample_size_total: number;
  sample_size_evaluated: number;
  missing_metrics_summary: Record<string, number>;
  calculation_methods: Record<string, string>;
  coverage_ratio: number;
  confidence_level: ConfidenceLevel;
  confidence_score: number;
  limitations: string[];
}

export interface FormatEngagementStats {
  item_count: number;
  measurable_count: number;
  avg_likes: number | null;
  avg_comments: number | null;
  avg_shares: number | null;
  avg_saves: number | null;
  avg_views: number | null;
  avg_reach: number | null;
  avg_engagement_rate_by_followers: number | null;
  avg_engagement_rate_by_reach: number | null;
}

export interface MediaEngagementItem {
  media_id: string;
  external_media_id: string | null;
  media_type: string;
  media_product_type: string | null;
  published_at: string;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  saves: number | null;
  views: number | null;
  reach: number | null;
  engagement_rate_by_followers: number | null;
  engagement_rate_by_reach: number | null;
}

export interface EngagementAnalysisResponse {
  creator_profile_id: string;
  username: string;
  followers_count: number | null;
  overall: FormatEngagementStats;
  posts: FormatEngagementStats;
  reels: FormatEngagementStats;
  engagement_consistency_score: number | null;
  consistency_basis: string | null;
  items: MediaEngagementItem[];
  provenance: ProvenanceMetadata;
  explainability: IntelligenceExplainability;
}

export interface RankedMediaPerformanceItem {
  rank: number | null;
  media_id: string;
  external_media_id: string | null;
  media_type: string;
  media_product_type: string | null;
  caption_preview: string | null;
  matched_category: string;
  published_at: string;
  performance_index: number | null;
  tier: "top" | "average" | "underperforming" | "unmeasurable";
  likes: number | null;
  comments: number | null;
  views: number | null;
  reach: number | null;
  saves: number | null;
  engagement_rate_by_followers: number | null;
  engagement_rate_by_reach: number | null;
  signals_used: string[];
}

export interface CategoryPerformanceBucket {
  category_slug: string;
  category_name: string;
  item_count: number;
  share_ratio: number;
  avg_likes: number | null;
  avg_comments: number | null;
  avg_views: number | null;
  avg_performance_index: number | null;
  avg_engagement_rate_by_followers: number | null;
}

export interface FormatPerformanceSummary {
  format_key: string;
  item_count: number;
  avg_performance_index: number | null;
  avg_likes: number | null;
  avg_comments: number | null;
  avg_views: number | null;
  avg_engagement_rate_by_followers: number | null;
}

export interface PerformanceDistributionSummary {
  measurable_count: number;
  unmeasurable_count: number;
  min_score: number | null;
  p25_score: number | null;
  median_score: number | null;
  p75_score: number | null;
  max_score: number | null;
  top_count: number;
  average_count: number;
  underperforming_count: number;
}

export interface ContentPerformanceResponse {
  creator_profile_id: string;
  best_posts: RankedMediaPerformanceItem[];
  best_reels: RankedMediaPerformanceItem[];
  underperforming_content: RankedMediaPerformanceItem[];
  top_categories: CategoryPerformanceBucket[];
  format_performance: FormatPerformanceSummary[];
  distribution: PerformanceDistributionSummary;
  ranked_items: RankedMediaPerformanceItem[];
  pagination: PaginationMeta;
  provenance: ProvenanceMetadata;
  explainability: IntelligenceExplainability;
}

export interface GrowthTrajectoryPoint {
  snapshot_date: string;
  followers_count: number | null;
  views: number | null;
  reach: number | null;
  likes: number | null;
  comments: number | null;
  engagement_rate_by_reach: number | null;
}

export interface GrowthAnalysisResponse {
  creator_profile_id: string;
  follower_history_available: boolean;
  follower_snapshot_count: number;
  starting_followers: number | null;
  latest_followers: number | null;
  net_follower_change: number | null;
  follower_growth_rate_pct: number | null;
  avg_daily_follower_change: number | null;
  posts_per_week_overall: number | null;
  previous_posts_per_week: number | null;
  recent_posts_per_week: number | null;
  posting_frequency_trend: TrendDirection;
  engagement_trend: TrendDirection;
  engagement_change_pct: number | null;
  performance_trend: TrendDirection;
  performance_change_pct: number | null;
  growth_consistency_score: number | null;
  trajectory: GrowthTrajectoryPoint[];
  pagination: PaginationMeta;
  provenance: ProvenanceMetadata;
  explainability: IntelligenceExplainability;
}

export interface ContentCategoriesResponse {
  creator_profile_id: string;
  declared_niche: string | null;
  declared_category: string | null;
  dominant_categories: CategoryPerformanceBucket[];
  category_engagement: CategoryPerformanceBucket[];
  niche_consistency_score: number | null;
  herfindahl_concentration: number | null;
  categorized_media_count: number;
  uncategorized_media_count: number;
  pagination: PaginationMeta;
  provenance: ProvenanceMetadata;
  explainability: IntelligenceExplainability;
}

export interface DayPatternStats {
  day_index: number;
  day_name: string;
  post_count: number;
  share_ratio: number;
  avg_likes: number | null;
  avg_engagement_rate: number | null;
}

export interface HourBucketStats {
  bucket_label: string;
  post_count: number;
  share_ratio: number;
  avg_likes: number | null;
  avg_engagement_rate: number | null;
}

export interface RecommendedPostingWindow {
  day_name: string;
  utc_hour_bucket: string;
  supporting_posts: number;
  avg_engagement_signal: number;
}

export interface PostingPatternsResponse {
  creator_profile_id: string;
  total_posts_analyzed: number;
  posts_per_week: number | null;
  avg_days_between_posts: number | null;
  min_gap_days: number | null;
  max_gap_days: number | null;
  cadence_consistency_score: number | null;
  timestamp_granularity: "timestamp" | "date_only" | "none";
  day_wise_patterns: DayPatternStats[];
  time_wise_patterns: HourBucketStats[];
  recommendation_eligible: boolean;
  recommendation_blocked_reason: string | null;
  recommended_posting_window: RecommendedPostingWindow | null;
  provenance: ProvenanceMetadata;
  explainability: IntelligenceExplainability;
}

export interface ScoreDimensionDetail {
  dimension_key: string;
  label: string;
  configured_weight: number;
  effective_weight: number;
  available: boolean;
  subscore: number | null;
  formula: string;
  rationale: string;
}

export interface CreatorScoreResponse {
  creator_profile_id: string;
  overall_score: number | null;
  score_band: "excellent" | "strong" | "developing" | "early" | "insufficient_data";
  insufficient_data: boolean;
  official_metric_disclaimer: string;
  data_coverage_pct: number;
  dimensions: ScoreDimensionDetail[];
  provenance: ProvenanceMetadata;
  explainability: IntelligenceExplainability;
}

export interface IntelligenceOverviewResponse {
  creator_profile_id: string;
  username: string;
  display_name: string | null;
  followers_count: number | null;
  engagement: EngagementAnalysisResponse;
  content_performance: ContentPerformanceResponse;
  growth: GrowthAnalysisResponse;
  categories: ContentCategoriesResponse;
  posting_patterns: PostingPatternsResponse;
  creator_score: CreatorScoreResponse;
  provenance: ProvenanceMetadata;
  explainability: IntelligenceExplainability;
}

export interface IntelligenceQueryParams {
  creator_id?: string;
  source_type?: ProvenanceSource;
  start_date?: string;
  end_date?: string;
  page?: number;
  page_size?: number;
}
