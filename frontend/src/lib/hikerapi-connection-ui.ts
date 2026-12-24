import { ApiClientError } from "./api-client";
import type { HikerAPIPublicProfile } from "./hikerapi-types";

export const INSTAGRAM_USERNAME_PATTERN =
  /^[A-Za-z0-9](?:[A-Za-z0-9._]{0,28}[A-Za-z0-9])?$/;

export function validateInstagramUsername(value: string): string | null {
  const username = value.trim();
  if (!username) {
    return "Enter a public Instagram username.";
  }
  if (username.length > 30) {
    return "Instagram usernames can be at most 30 characters.";
  }
  if (!INSTAGRAM_USERNAME_PATTERN.test(username)) {
    return "Use letters, numbers, periods or underscores; no @, URL or spaces.";
  }
  return null;
}

export function getPublicProfileErrorMessage(error: unknown): string {
  if (!(error instanceof ApiClientError)) {
    return "Data Fetch Failed. Please try again.";
  }

  switch (error.code) {
    case "HIKERAPI_PROFILE_NOT_FOUND":
      return "That public Instagram profile was not found.";
    case "HIKERAPI_INSUFFICIENT_BALANCE":
      return "Public data quota is exhausted. Try again later.";
    case "HIKERAPI_RATE_LIMITED":
      return "The public data service is temporarily rate limited. Please try again shortly.";
    case "HIKERAPI_AUTHENTICATION_FAILED":
      return "Data service authentication failed. Please contact support.";
    case "HIKERAPI_PERMISSION_DENIED":
      return "The data service denied this public profile request.";
    case "HIKERAPI_NOT_CONFIGURED":
      return "Public profile data service is not configured.";
    case "HIKERAPI_TIMEOUT":
      return "The public data service timed out. Please try again.";
    case "HIKERAPI_UNAVAILABLE":
    case "HIKERAPI_PROVIDER_ERROR":
    case "HIKERAPI_INVALID_RESPONSE":
    default:
      return "Data Fetch Failed. Please try again.";
  }
}

export function getPublicProfileState(profile: HikerAPIPublicProfile): "public" | "private" {
  return profile.is_private === true ? "private" : "public";
}

export function getPublicProfileSourceLabel(sourceRef: string): string {
  return sourceRef === "HIKERAPI_PUBLIC" ? "PUBLIC_PROFILE" : "PUBLIC_PROFILE";
}
