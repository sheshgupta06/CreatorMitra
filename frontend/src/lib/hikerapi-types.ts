export interface HikerAPIPublicProfile {
  pk: string;
  username: string | null;
  full_name: string | null;
  is_private: boolean | null;
  profile_pic_url: string | null;
  profile_pic_url_hd: string | null;
  is_verified: boolean | null;
  media_count: number | null;
  follower_count: number | null;
  following_count: number | null;
  biography: string | null;
  external_url: string | null;
  account_type: number | null;
  is_business: boolean | null;
  business_category_name: string | null;
  category_name: string | null;
  category: string | null;
}

export interface HikerAPIProvenance {
  source_type: "public_research";
  source_id: string;
  external_source_ref: "HIKERAPI_PUBLIC";
  collected_at: string;
  license_reference: string;
  data_freshness: string;
  is_synthetic: boolean;
  is_public_research: boolean;
}

export interface HikerAPIPublicProfileResponse {
  provider: "hikerapi";
  profile: HikerAPIPublicProfile;
  stored_profile_id: string;
  provenance: HikerAPIProvenance;
}

export interface HikerAPIConnection {
  profile_id: string;
  social_account_id: string;
  username: string;
  full_name: string | null;
  profile_picture_url: string | null;
  follower_count: number | null;
  following_count: number | null;
  media_count: number | null;
  connection_status: "connected" | "disconnected";
  sync_status: "synced" | "pending";
  last_synced_at: string | null;
  provenance: HikerAPIProvenance;
}

export interface HikerAPIConnectionListResponse {
  items: HikerAPIConnection[];
}

export interface HikerAPIDisconnectResponse {
  disconnected: true;
  profile_id: string;
  connection_status: "disconnected";
  historical_data_preserved: true;
}

export interface HikerAPISyncContentResponse {
  profile_id: string;
  username: string;
  synced_count: number;
  last_synced_at: string;
  provenance: HikerAPIProvenance;
}
