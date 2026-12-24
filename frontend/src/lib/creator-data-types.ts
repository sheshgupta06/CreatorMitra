export type ProvenanceSource =
  | "user_upload"
  | "synthetic_demo"
  | "instagram_api"
  | "public_research";

export type CreatorAccountType = "creator" | "business" | "personal" | "unknown";

export type CreatorMediaType = "IMAGE" | "VIDEO" | "CAROUSEL_ALBUM";

export type CreatorMediaProductType = "FEED" | "REELS" | "STORY" | "AD";

export type AudienceBreakdownType =
  | "age_gender"
  | "country"
  | "city"
  | "online_followers"
  | "locale";

export type AudienceAvailabilityStatus =
  | "available"
  | "insufficient_followers"
  | "permission_missing"
  | "unavailable";

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface ProvenanceMetadata {
  source_type: ProvenanceSource;
  source_id: string;
  external_source_ref: string | null;
  collected_at: string;
  license_reference: string;
  data_freshness: string;
  is_synthetic: boolean;
  is_public_research: boolean;
}

export interface ContentCategoryItem {
  id: string;
  slug: string;
  name: string;
  parent_category_id: string | null;
  description: string | null;
  is_active: boolean;
}

export interface ContentCategoryListResponse {
  items: ContentCategoryItem[];
}

export interface CreatorCategoryAssignment {
  id: string;
  category_id: string;
  slug: string;
  name: string;
  is_primary: boolean;
  confidence_score: number | null;
  provenance: ProvenanceMetadata;
}

export interface CreatorCategoryAssignmentInput {
  category_id: string;
  is_primary?: boolean;
  confidence_score?: number | null;
}

export interface CreatorProfileSummary {
  id: string;
  social_account_id: string | null;
  import_job_id: string | null;
  username: string;
  display_name: string | null;
  bio: string | null;
  profile_picture_url: string | null;
  account_type: CreatorAccountType | null;
  followers_count: number | null;
  following_count: number | null;
  media_count: number | null;
  detected_niche: string | null;
  detected_category: string | null;
  provenance: ProvenanceMetadata;
  created_at: string;
  updated_at: string;
}

export interface CreatorProfileDetail extends CreatorProfileSummary {
  categories: CreatorCategoryAssignment[];
}

export interface CreatorProfileListResponse {
  items: CreatorProfileSummary[];
  pagination: PaginationMeta;
}

export interface CreatorProfileUpdatePayload {
  creator_id?: string | null;
  source_type?: ProvenanceSource | null;
  display_name?: string | null;
  bio?: string | null;
  account_type?: CreatorAccountType | null;
  detected_niche?: string | null;
  detected_category?: string | null;
  category_assignments?: CreatorCategoryAssignmentInput[] | null;
}

export interface MediaMetrics {
  id: string;
  media_id: string;
  views: number | null;
  reach: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  saves: number | null;
  total_interactions: number | null;
  engagement_rate_by_reach: number | null;
  save_rate: number | null;
  availability_notes: Record<string, string>;
  provenance: ProvenanceMetadata;
  created_at: string;
  updated_at: string;
}

export interface CreatorMediaItem {
  id: string;
  creator_profile_id: string;
  import_job_id: string | null;
  external_media_id: string | null;
  shortcode: string | null;
  dedup_key: string;
  media_type: CreatorMediaType;
  media_product_type: CreatorMediaProductType | null;
  caption: string | null;
  hashtags: string[];
  permalink: string | null;
  video_duration_seconds: number | null;
  published_at: string;
  metrics: MediaMetrics | null;
  provenance: ProvenanceMetadata;
  created_at: string;
  updated_at: string;
}

export interface CreatorMediaListResponse {
  creator_profile_id: string;
  source_type: ProvenanceSource;
  items: CreatorMediaItem[];
  pagination: PaginationMeta;
}

export interface MediaMetricsDetailResponse {
  media_id: string;
  creator_profile_id: string;
  external_media_id: string | null;
  media_type: CreatorMediaType;
  media_product_type: CreatorMediaProductType | null;
  published_at: string;
  metrics: MediaMetrics;
}

export interface PerformanceSnapshotItem {
  id: string;
  creator_profile_id: string;
  media_id: string | null;
  snapshot_date: string;
  followers_count: number | null;
  views: number | null;
  reach: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  saves: number | null;
  total_interactions: number | null;
  engagement_rate_by_reach: number | null;
  provenance: ProvenanceMetadata;
  created_at: string;
  updated_at: string;
}

export interface PerformanceSummaryMetrics {
  snapshots_count: number;
  total_views: number | null;
  total_reach: number | null;
  total_likes: number | null;
  total_comments: number | null;
  total_shares: number | null;
  total_saves: number | null;
  avg_engagement_rate_by_reach: number | null;
}

export interface PerformanceHistoryResponse {
  creator_profile_id: string;
  source_type: ProvenanceSource;
  summary: PerformanceSummaryMetrics;
  items: PerformanceSnapshotItem[];
  pagination: PaginationMeta;
}

export interface AudienceInsightItem {
  id: string;
  creator_profile_id: string;
  social_account_id: string | null;
  metric_name: string;
  breakdown_type: AudienceBreakdownType;
  breakdown_json: Record<string, unknown>;
  availability_status: AudienceAvailabilityStatus;
  period: string;
  provenance: ProvenanceMetadata;
  created_at: string;
  updated_at: string;
}

export interface AudienceInsightsListResponse {
  creator_profile_id: string;
  source_type: ProvenanceSource;
  items: AudienceInsightItem[];
  pagination: PaginationMeta;
}

export interface CreatorMediaQueryParams {
  page?: number;
  page_size?: number;
  media_type?: CreatorMediaType;
  media_product_type?: CreatorMediaProductType;
  source_type?: ProvenanceSource;
  published_after?: string;
  published_before?: string;
}

export interface PerformanceQueryParams {
  page?: number;
  page_size?: number;
  start_date?: string;
  end_date?: string;
  media_id?: string;
  source_type?: ProvenanceSource;
}

export interface AudienceInsightsQueryParams {
  page?: number;
  page_size?: number;
  breakdown_type?: AudienceBreakdownType;
  metric_name?: string;
  period?: string;
  source_type?: ProvenanceSource;
}
