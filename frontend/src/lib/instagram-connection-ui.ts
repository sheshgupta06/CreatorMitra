import { ApiClientError } from "./api-client";
import type {
  InstagramCallbackErrorCode,
  InstagramCallbackResult,
  InstagramConnectionStatus,
} from "./instagram-types";

const CALLBACK_ERROR_CODES = new Set<InstagramCallbackErrorCode>([
  "invalid_state",
  "authorization_denied",
  "authorization_failed",
  "missing_code",
  "invalid_code",
  "permission_required",
  "authorization_expired",
  "no_accounts_available",
  "account_conflict",
  "token_exchange_failed",
  "account_discovery_failed",
  "connection_save_failed",
  "connection_failed",
]);

export function parseInstagramCallbackResult(search: string): InstagramCallbackResult | null {
  const params = new URLSearchParams(search);
  const result = params.get("instagram");
  const isInstagramCallback =
    params.has("instagram") ||
    params.has("instagram_error") ||
    params.get("error") === "access_denied" ||
    (params.has("state") &&
      (params.has("code") || params.has("error") || params.has("error_description")));

  if (!isInstagramCallback) {
    return null;
  }

  if (result === "connected") {
    return "connected";
  }
  if (
    result === "denied" ||
    result === "cancelled" ||
    params.get("error") === "access_denied"
  ) {
    return "denied";
  }
  if (
    result === "error" ||
    params.has("error") ||
    params.has("instagram_error") ||
    (params.has("state") && (params.has("code") || params.has("error_reason")))
  ) {
    return "error";
  }
  return "error";
}

export function parseInstagramCallbackErrorCode(
  search: string
): InstagramCallbackErrorCode | null {
  const value = new URLSearchParams(search).get("instagram_error");
  return value && CALLBACK_ERROR_CODES.has(value as InstagramCallbackErrorCode)
    ? (value as InstagramCallbackErrorCode)
    : null;
}

export function getInstagramCallbackMessage(result: InstagramCallbackResult): {
  title: string;
  description: string;
  tone: "success" | "warning" | "error";
  actionLabel?: string;
} {
  switch (result) {
    case "connected":
      return {
        title: "Instagram account connected",
        description: "Your account connection is ready in CreatorMitra.",
        tone: "success",
      };
    case "denied":
      return {
        title: "Instagram authorization was cancelled",
        description: "No account was connected. You can try again whenever you are ready.",
        tone: "warning",
        actionLabel: "Try again",
      };
    case "error":
      return {
        title: "Instagram connection was not completed",
        description: "No account was connected. Please try again or contact support if this continues.",
        tone: "error",
        actionLabel: "Retry connection",
      };
  }
}

export function getInstagramCallbackErrorMessage(
  errorCode: InstagramCallbackErrorCode | null
): { title: string; description: string; tone: "warning" | "error"; actionLabel: string } {
  switch (errorCode) {
    case "invalid_state":
      return {
        title: "Authorization expired",
        description: "This connection attempt is no longer valid. Start a new attempt to continue.",
        tone: "warning",
        actionLabel: "Start again",
      };
    case "permission_required":
      return {
        title: "Meta permission required",
        description: "Meta did not grant a permission required to connect these Instagram accounts.",
        tone: "error",
        actionLabel: "Review and retry",
      };
    case "authorization_expired":
      return {
        title: "Meta authorization expired",
        description: "The Meta authorization is no longer valid. Reconnect your Instagram account.",
        tone: "warning",
        actionLabel: "Reconnect Instagram",
      };
    case "no_accounts_available":
      return {
        title: "No eligible Instagram accounts found",
        description: "No Instagram accounts were available to connect for this Meta business.",
        tone: "warning",
        actionLabel: "Try another account",
      };
    case "account_conflict":
      return {
        title: "Account already connected elsewhere",
        description: "One or more accounts are connected to another CreatorMitra user.",
        tone: "error",
        actionLabel: "Retry connection",
      };
    case "missing_code":
    case "invalid_code":
      return {
        title: "Authorization response was incomplete",
        description: "Meta did not return a usable authorization response. Start a new attempt.",
        tone: "error",
        actionLabel: "Start again",
      };
    case "token_exchange_failed":
    case "account_discovery_failed":
    case "connection_save_failed":
    case "authorization_failed":
    case "authorization_denied":
    case "connection_failed":
    case null:
      return {
        title: "Instagram connection was not completed",
        description: "No account was connected. Please try again or contact support if this continues.",
        tone: "error",
        actionLabel: "Retry connection",
      };
  }
}

export function stripInstagramCallbackParameters(url: URL): string {
  for (const key of [
    "instagram",
    "instagram_error",
    "code",
    "state",
    "error",
    "error_reason",
    "error_description",
  ]) {
    url.searchParams.delete(key);
  }
  return `${url.pathname}${url.search}${url.hash}`;
}

export function getInstagramAccountStatusLabel(status: InstagramConnectionStatus): string {
  switch (status) {
    case "connected":
      return "Connected";
    case "expired":
      return "Reconnect required";
    case "revoked":
      return "Access revoked";
    case "disconnected":
      return "Disconnected";
    default:
      return "Status unavailable";
  }
}

export function getInstagramAccountStatusTone(
  status: InstagramConnectionStatus
): "success" | "warning" | "error" | "neutral" {
  switch (status) {
    case "connected":
      return "success";
    case "expired":
      return "warning";
    case "revoked":
      return "error";
    case "disconnected":
    default:
      return "neutral";
  }
}

export function getInstagramConnectionErrorMessage(error: unknown): string {
  if (!(error instanceof ApiClientError)) {
    return "The Instagram account request could not be completed. Please try again.";
  }

  switch (error.code) {
    case "INSTAGRAM_OAUTH_UNAVAILABLE":
      return "Instagram account connection is not available right now.";
    case "INSTAGRAM_ACCOUNT_CONFLICT":
      return "One or more accounts are already connected to another CreatorMitra user.";
    case "INSTAGRAM_ACCOUNT_NOT_FOUND":
      return "No Instagram accounts are available for this Meta business connection.";
    case "META_PERMISSION_REQUIRED":
      return "Meta did not grant the permissions required to connect these accounts.";
    case "META_TOKEN_EXPIRED":
      return "The Meta authorization expired. Please reconnect your Instagram account.";
    default:
      return "The Instagram account request could not be completed. Please try again.";
  }
}

export function getSafeMetaAuthorizationUrl(value: string): string {
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error("Instagram authorization could not be started. Please try again.");
  }

  if (
    url.protocol !== "https:" ||
    url.hostname !== "www.facebook.com" ||
    url.pathname !== "/dialog/oauth" ||
    url.username ||
    url.password
  ) {
    throw new Error("Instagram authorization could not be started. Please try again.");
  }

  return url.toString();
}
