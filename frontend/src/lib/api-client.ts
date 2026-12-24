import { getPublicEnv } from "./env";

export interface ApiErrorDetail {
  code: string;
  message: string;
  request_id: string;
  details: Record<string, unknown>;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  environment: string;
}

export interface ReadinessResponse {
  status: "ready" | "degraded";
  checks: {
    database: "ok" | "unavailable";
    redis: "ok" | "unavailable";
  };
}

export class ApiClientError extends Error {
  readonly statusCode: number;
  readonly code: string;
  readonly requestId: string;
  readonly details: Record<string, unknown>;

  constructor(
    message: string,
    statusCode: number,
    code = "REQUEST_FAILED",
    requestId = "unknown",
    details: Record<string, unknown> = {}
  ) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

export interface RequestOptions extends Omit<RequestInit, "headers"> {
  headers?: Record<string, string>;
  baseUrlOverride?: string;
  skipAuthRefresh?: boolean;
}

const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
const AUTH_NO_REFRESH_PATHS = new Set([
  "/auth/login",
  "/auth/signup",
  "/auth/refresh",
  "/auth/logout",
  "/auth/logout-all",
  "/auth/verify-email",
  "/auth/resend-verification",
  "/auth/forgot-password",
  "/auth/reset-password",
]);

let activeRefreshPromise: Promise<boolean> | null = null;
let sessionExpiredHandler: (() => void) | null = null;

export function setSessionExpiredHandler(handler: (() => void) | null): void {
  sessionExpiredHandler = handler;
}

export function readCookieValue(cookieName: string, cookieSource?: string): string | null {
  const source =
    cookieSource ?? (typeof document !== "undefined" ? document.cookie : "");
  if (!source) {
    return null;
  }
  const prefix = `${cookieName}=`;
  const parts = source.split(";");
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      const rawVal = trimmed.slice(prefix.length);
      return rawVal ? decodeURIComponent(rawVal) : null;
    }
  }
  return null;
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const payload: unknown = isJson ? await response.json() : null;

  if (
    payload &&
    typeof payload === "object" &&
    "error" in payload &&
    payload.error &&
    typeof payload.error === "object"
  ) {
    const err = payload.error as Partial<ApiErrorDetail>;
    return new ApiClientError(
      err.message ?? `Request failed with status ${response.status}`,
      response.status,
      err.code ?? `HTTP_${response.status}`,
      err.request_id ?? "unknown",
      err.details ?? {}
    );
  }

  return new ApiClientError(
    `Request failed with status ${response.status}`,
    response.status,
    `HTTP_${response.status}`
  );
}

async function executeRawFetch(
  url: string,
  options: RequestOptions
): Promise<Response> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(options.body && !(options.body instanceof FormData)
      ? { "Content-Type": "application/json" }
      : {}),
    ...(options.headers ?? {}),
  };

  if (MUTATING_METHODS.has(method) && !headers["X-CSRF-Token"]) {
    const csrfCookieName = process.env.NEXT_PUBLIC_CSRF_COOKIE_NAME?.trim() || "cm_csrf_token";
    const csrfValue = readCookieValue(csrfCookieName);
    if (csrfValue) {
      headers["X-CSRF-Token"] = csrfValue;
    }
  }

  return fetch(url, {
    ...options,
    method,
    credentials: "include",
    headers,
  });
}

async function attemptSingleFlightRefresh(baseUrl: string): Promise<boolean> {
  const csrfCookieName = process.env.NEXT_PUBLIC_CSRF_COOKIE_NAME?.trim() || "cm_csrf_token";
  if (typeof document !== "undefined" && !readCookieValue(csrfCookieName)) {
    return false;
  }
  if (activeRefreshPromise) {
    return activeRefreshPromise;
  }
  activeRefreshPromise = (async () => {
    try {
      const res = await executeRawFetch(`${baseUrl}/auth/refresh`, { method: "POST" });
      return res.ok;
    } catch {
      return false;
    } finally {
      activeRefreshPromise = null;
    }
  })();
  return activeRefreshPromise;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { apiBaseUrl } = getPublicEnv();
  const baseUrl = (options.baseUrlOverride ?? apiBaseUrl).replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;

  let response = await executeRawFetch(url, options);

  if (
    response.status === 401 &&
    !options.skipAuthRefresh &&
    !AUTH_NO_REFRESH_PATHS.has(normalizedPath)
  ) {
    const refreshed = await attemptSingleFlightRefresh(baseUrl);
    if (refreshed) {
      response = await executeRawFetch(url, options);
    } else if (sessionExpiredHandler) {
      sessionExpiredHandler();
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const isJson = response.headers.get("content-type")?.includes("application/json");
  const payload: unknown = isJson ? await response.json() : null;
  return payload as T;
}

export const apiClient = {
  getHealth: (baseUrlOverride?: string) =>
    apiRequest<HealthResponse>("/health", { method: "GET", baseUrlOverride, skipAuthRefresh: true }),
  getReadiness: (baseUrlOverride?: string) =>
    apiRequest<ReadinessResponse>("/health/ready", {
      method: "GET",
      baseUrlOverride,
      skipAuthRefresh: true,
    }),
};
