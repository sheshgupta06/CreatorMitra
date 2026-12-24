import { apiRequest } from "./api-client";
import type {
  HikerAPIConnectionListResponse,
  HikerAPIDisconnectResponse,
  HikerAPIPublicProfileResponse,
  HikerAPISyncContentResponse,
} from "./hikerapi-types";

export const hikerapiApi = {
  lookupPublicProfile: (username: string, baseUrlOverride?: string) =>
    apiRequest<HikerAPIPublicProfileResponse>(
      `/hikerapi/public-profile?username=${encodeURIComponent(username)}`,
      {
        method: "GET",
        baseUrlOverride,
      }
    ),

  listConnections: (baseUrlOverride?: string) =>
    apiRequest<HikerAPIConnectionListResponse>("/hikerapi/connections", {
      method: "GET",
      baseUrlOverride,
    }),

  disconnectConnection: (profileId: string, baseUrlOverride?: string) =>
    apiRequest<HikerAPIDisconnectResponse>(
      `/hikerapi/connections/${encodeURIComponent(profileId)}`,
      {
        method: "DELETE",
        baseUrlOverride,
      }
    ),

  syncContent: (profileId: string, baseUrlOverride?: string) =>
    apiRequest<HikerAPISyncContentResponse>(
      `/hikerapi/connections/${encodeURIComponent(profileId)}/sync-content`,
      {
        method: "POST",
        body: JSON.stringify({}),
        baseUrlOverride,
      }
    ),
};
