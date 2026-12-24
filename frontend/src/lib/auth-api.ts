import { apiRequest } from "./api-client";
import { sanitizeNextPath } from "./auth-navigation";
import type {
  AntiEnumerationEmailResponse,
  AuthMeResponse,
  GoogleLinkConfirmPayload,
  GoogleLinkResponse,
  LoginRequestPayload,
  LoginResponse,
  RefreshResponse,
  ResetPasswordResponse,
  SignupRequestPayload,
  SignupResponse,
  VerifyEmailResponse,
} from "./auth-types";
import { getPublicEnv } from "./env";

export const authApi = {
  signup: (payload: SignupRequestPayload, baseUrlOverride?: string) =>
    apiRequest<SignupResponse>("/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  login: (payload: LoginRequestPayload, baseUrlOverride?: string) =>
    apiRequest<LoginResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  logout: (baseUrlOverride?: string) =>
    apiRequest<void>("/auth/logout", {
      method: "POST",
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  logoutAll: (baseUrlOverride?: string) =>
    apiRequest<void>("/auth/logout-all", {
      method: "POST",
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  refresh: (baseUrlOverride?: string) =>
    apiRequest<RefreshResponse>("/auth/refresh", {
      method: "POST",
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  getMe: (baseUrlOverride?: string) =>
    apiRequest<AuthMeResponse>("/auth/me", {
      method: "GET",
      baseUrlOverride,
    }),

  verifyEmail: (token: string, baseUrlOverride?: string) =>
    apiRequest<VerifyEmailResponse>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  resendVerification: (email: string, baseUrlOverride?: string) =>
    apiRequest<AntiEnumerationEmailResponse>("/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify({ email }),
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  forgotPassword: (email: string, baseUrlOverride?: string) =>
    apiRequest<AntiEnumerationEmailResponse>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  resetPassword: (token: string, newPassword: string, baseUrlOverride?: string) =>
    apiRequest<ResetPasswordResponse>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
      baseUrlOverride,
      skipAuthRefresh: true,
    }),

  linkGoogle: (payload: GoogleLinkConfirmPayload, baseUrlOverride?: string) =>
    apiRequest<GoogleLinkResponse>("/auth/link/google", {
      method: "POST",
      body: JSON.stringify(payload),
      baseUrlOverride,
    }),

  buildGoogleStartUrl: (nextPath?: string | null): string => {
    const { apiBaseUrl } = getPublicEnv();
    const safeNext = sanitizeNextPath(nextPath);
    const params = new URLSearchParams({ next: safeNext });
    // Prefer same-origin Next.js proxy when apiBaseUrl uses /api/v1 so cm_google_oauth_state
    // cookie matches GOOGLE_REDIRECT_URI origin cleanly.
    const base = apiBaseUrl.startsWith("/") ? apiBaseUrl : "/api/v1";
    return `${base.replace(/\/+$/, "")}/auth/google/start?${params.toString()}`;
  },
};
