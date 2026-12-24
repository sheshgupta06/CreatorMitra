import { apiRequest } from "./api-client";
import type {
  InstagramAccountConnection,
  InstagramConfigStatus,
  InstagramConnectStartResponse,
  InstagramGraphSyncResponse,
} from "./instagram-types";

export const instagramApi = {
  getStatus: (baseUrlOverride?: string) =>
    apiRequest<InstagramConfigStatus>("/auth/instagram/status", {
      method: "GET",
      baseUrlOverride,
    }),

  startConnection: (baseUrlOverride?: string) =>
    apiRequest<InstagramConnectStartResponse>("/auth/instagram/connect", {
      method: "POST",
      baseUrlOverride,
    }),

  listAccounts: (baseUrlOverride?: string) =>
    apiRequest<InstagramAccountConnection[]>("/auth/instagram/accounts", {
      method: "GET",
      baseUrlOverride,
    }),

  disconnectAccount: (instagramUserId: string, baseUrlOverride?: string) =>
    apiRequest<void>(
      `/auth/instagram/accounts/${encodeURIComponent(instagramUserId)}`,
      {
        method: "DELETE",
        baseUrlOverride,
      }
    ),

  syncAccount: (instagramUserId: string, baseUrlOverride?: string) =>
    apiRequest<InstagramGraphSyncResponse>(
      `/auth/instagram/accounts/${encodeURIComponent(instagramUserId)}/sync`,
      {
        method: "POST",
        body: JSON.stringify({}),
        baseUrlOverride,
      }
    ),
};
