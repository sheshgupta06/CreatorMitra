export type UserRole = "creator" | "brand" | "admin";

export type AuthProviderType = "email" | "google";

export type EmailDeliveryStatus = "external_dispatched" | "in_memory_captured";

export interface AuthenticatedUserSummary {
  user_id: string;
  email: string;
  role: UserRole;
  auth_provider: AuthProviderType;
  is_email_verified: boolean;
  display_name: string | null;
}

export interface InstagramConnectionSummary {
  platform: "instagram";
  ig_user_id: string;
  username: string | null;
  account_type: string | null;
  connection_status: string;
  granted_scopes: string[];
  last_synced_at: string | null;
}

export interface AuthMeResponse {
  user: AuthenticatedUserSummary;
  instagram_connection: InstagramConnectionSummary | null;
}

export interface SignupRequestPayload {
  email: string;
  password: string;
  display_name?: string | null;
}

export interface SignupResponse {
  user_id: string;
  email_verification_required: boolean;
  email_delivered_externally: boolean;
  delivery_status: EmailDeliveryStatus | null;
  message: string;
}

export interface LoginRequestPayload {
  email: string;
  password: string;
}

export interface LoginResponse {
  authenticated: boolean;
  user: AuthenticatedUserSummary;
}

export interface RefreshResponse {
  refreshed: boolean;
}

export interface VerifyEmailResponse {
  verified: boolean;
  user_id: string;
  message: string;
}

export interface AntiEnumerationEmailResponse {
  accepted: boolean;
  email_delivered_externally: boolean;
  delivery_status: EmailDeliveryStatus;
  message: string;
}

export interface ResetPasswordResponse {
  password_reset: boolean;
  message: string;
}

export interface GoogleLinkConfirmPayload {
  id_token: string;
  current_password: string;
}

export interface GoogleLinkResponse {
  linked: boolean;
  user_id: string;
  message: string;
}
