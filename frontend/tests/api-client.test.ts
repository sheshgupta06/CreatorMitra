import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient, apiRequest } from "@/lib/api-client";
import { getPublicEnv } from "@/lib/env";

describe("getPublicEnv", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("returns default same-origin proxy /api/v1 URL when unset", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");
    vi.stubEnv("NEXT_PUBLIC_APP_NAME", "");
    const env = getPublicEnv();
    expect(env.apiBaseUrl).toBe("/api/v1");
    expect(env.appName).toBe("CreatorMitra");
  });

  it("strips trailing slash from NEXT_PUBLIC_API_BASE_URL", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.example.com/api/v1/");
    expect(getPublicEnv().apiBaseUrl).toBe("https://api.example.com/api/v1");
  });
});

describe("apiClient", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("parses health response and sends credentials include", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({ status: "ok", service: "creatormitra-api", environment: "test" }),
        { status: 200, headers: { "content-type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const res = await apiClient.getHealth("http://localhost:8000/api/v1");
    expect(res.status).toBe("ok");
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/v1/health",
      expect.objectContaining({ credentials: "include", method: "GET" })
    );
  });

  it("parses standard backend ErrorEnvelope into ApiClientError", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "VALIDATION_ERROR",
            message: "Invalid input",
            request_id: "req_abc123",
            details: {},
          },
        }),
        { status: 422, headers: { "content-type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      apiRequest("/probe", { baseUrlOverride: "http://localhost:8000/api/v1" })
    ).rejects.toMatchObject({
      statusCode: 422,
      code: "VALIDATION_ERROR",
      requestId: "req_abc123",
    });
  });
});
