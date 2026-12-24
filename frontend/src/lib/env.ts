/**
 * Centralized frontend environment configuration.
 * Never hardcode production URLs or secret values here.
 */
export interface PublicEnvConfig {
  apiBaseUrl: string;
  appName: string;
}

export function getPublicEnv(): PublicEnvConfig {
  const rawApiUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const rawAppName = process.env.NEXT_PUBLIC_APP_NAME?.trim();

  return {
    apiBaseUrl: (rawApiUrl && rawApiUrl.length > 0 ? rawApiUrl : "/api/v1").replace(
      /\/+$/,
      ""
    ),
    appName: rawAppName && rawAppName.length > 0 ? rawAppName : "CreatorMitra",
  };
}
