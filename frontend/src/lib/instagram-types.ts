export type InstagramConnectionStatus =
  | "connected"
  | "expired"
  | "revoked"
  | "disconnected"
  | (string & {});

export interface InstagramAccountConnection {
  account_id: string;
  instagram_user_id: string;
  username: string;
  connection_status: InstagramConnectionStatus;
}

export interface InstagramConnectStartResponse {
  authorization_url: string;
}

export interface InstagramConfigStatus {
  flow: string;
  app_id_configured: boolean;
  app_secret_configured: boolean;
  config_id_configured: boolean;
  redirect_uri_configured: boolean;
  token_vault_configured: boolean;
  oauth_ready: boolean;
  api_version: string;
  callback_path: string;
}

export interface InstagramGraphSyncResponse {
  instagram_user_id: string;
  username: string;
  creator_profile_id: string;
  media_synced_count: number;
  account_insights_available: boolean;
  media_insights_synced_count: number;
  last_synced_at: string;
  source_type: "instagram_api";
}

export type InstagramCallbackResult = "connected" | "denied" | "error";

export type InstagramCallbackErrorCode =
  | "invalid_state"
  | "authorization_denied"
  | "authorization_failed"
  | "missing_code"
  | "invalid_code"
  | "permission_required"
  | "authorization_expired"
  | "no_accounts_available"
  | "account_conflict"
  | "token_exchange_failed"
  | "account_discovery_failed"
  | "connection_save_failed"
  | "connection_failed";
