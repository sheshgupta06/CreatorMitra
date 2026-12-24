import { afterEach, describe, expect, it, vi } from "vitest";

import { instagramApi } from "@/lib/instagram-api";
import {
  getInstagramAccountStatusLabel,
  getInstagramCallbackErrorMessage,
  getInstagramCallbackMessage,
  getInstagramConnectionErrorMessage,
  getSafeMetaAuthorizationUrl,
  parseInstagramCallbackErrorCode,
  parseInstagramCallbackResult,
  stripInstagramCallbackParameters,
} from "@/lib/instagram-connection-ui";
import type { InstagramAccountConnection } from "@/lib/instagram-types";

const accounts: InstagramAccountConnection[] = [
  {
    account_id: "account-a",
    instagram_user_id: "17841000000001",
    username: "creator_one",
    connection_status: "connected",
  },
  {
    account_id: "account-b",
    instagram_user_id: "17841000000002",
    username: "creator_two",
    connection_status: "expired",
  },
];

describe("instagramApi", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("starts Meta authorization through the authenticated API and includes CSRF protection", async () => {
    vi.stubGlobal("document", { cookie: "cm_csrf_token=csrf-instagram" } as unknown as Document);
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          authorization_url: "https://www.facebook.com/dialog/oauth?state=opaque",
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await instagramApi.startConnection("/api/v1");
    const [, options] = fetchMock.mock.calls[0] as [string, RequestInit];

    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/auth/instagram/connect");
    expect(options.method).toBe("POST");
    expect(options.credentials).toBe("include");
    expect(options.headers).toMatchObject({ "X-CSRF-Token": "csrf-instagram" });
    expect(response.authorization_url).toContain("facebook.com/dialog/oauth");
    expect(JSON.stringify(response)).not.toMatch(/access_token|app_secret/i);
  });

  it("lists multiple real account summaries including expired status without token fields", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(accounts), {
        status: 200,
        headers: { "content-type": "application/json" },
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await instagramApi.listAccounts("/api/v1");

    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/auth/instagram/accounts");
    expect(result).toHaveLength(2);
    expect(result.map((account) => account.connection_status)).toEqual(["connected", "expired"]);
    expect(JSON.stringify(result)).not.toMatch(/access_token|encrypted_access_token/i);
    expect(getInstagramAccountStatusLabel(result[1]!.connection_status)).toBe(
      "Reconnect required"
    );
  });

  it("disconnects only the requested account using the authenticated DELETE endpoint", async () => {
    vi.stubGlobal("document", { cookie: "cm_csrf_token=csrf-disconnect" } as unknown as Document);
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    await instagramApi.disconnectAccount("ig/id with spaces", "/api/v1");

    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/auth/instagram/accounts/ig%2Fid%20with%20spaces");
    expect(options.method).toBe("DELETE");
    expect(options.credentials).toBe("include");
    expect(options.headers).toMatchObject({ "X-CSRF-Token": "csrf-disconnect" });
  });
});

describe("Instagram OAuth UI state", () => {
  it("maps callback success and authorization denial to safe user-facing states", () => {
    expect(parseInstagramCallbackResult("?instagram=connected")).toBe("connected");
    expect(parseInstagramCallbackResult("?instagram=denied&error_description=private")).toBe(
      "denied"
    );
    expect(parseInstagramCallbackResult("?instagram=cancelled")).toBe("denied");
    expect(parseInstagramCallbackResult("?error=access_denied")).toBe("denied");
    expect(parseInstagramCallbackResult("?instagram=error&error_description=private")).toBe(
      "error"
    );
    expect(parseInstagramCallbackResult("?error=unrelated-feature-error")).toBeNull();
    expect(parseInstagramCallbackResult("?state=oauth-state&error=access_denied")).toBe("denied");
    expect(parseInstagramCallbackResult("?unrelated=1")).toBeNull();
    expect(getInstagramCallbackMessage("denied").description).not.toContain("private");
  });

  it("uses only allowlisted callback error codes and presents a retry action", () => {
    const search =
      "?instagram=error&instagram_error=permission_required&error_description=private-provider-text";

    expect(parseInstagramCallbackErrorCode(search)).toBe("permission_required");
    expect(getInstagramCallbackErrorMessage("permission_required")).toMatchObject({
      title: "Meta permission required",
      actionLabel: "Review and retry",
    });
    expect(parseInstagramCallbackErrorCode("?instagram_error=private-provider-text")).toBeNull();
    expect(getInstagramCallbackErrorMessage(null).description).not.toContain(
      "private-provider-text"
    );
  });

  it("removes OAuth parameters from the browser URL while preserving unrelated query and hash", () => {
    const url = new URL(
      "https://unit.test/reel-studio?tab=ideas&instagram=error&instagram_error=invalid_state&code=private-code&state=private-state&error_description=private-error#editor"
    );

    expect(stripInstagramCallbackParameters(url)).toBe("/reel-studio?tab=ideas#editor");
  });

  it("allows only Meta's HTTPS OAuth dialog as a redirect destination", () => {
    expect(
      getSafeMetaAuthorizationUrl("https://www.facebook.com/dialog/oauth?state=opaque")
    ).toBe("https://www.facebook.com/dialog/oauth?state=opaque");
    expect(() => getSafeMetaAuthorizationUrl("https://evil.example/dialog/oauth")).toThrow();
    expect(() => getSafeMetaAuthorizationUrl("http://www.facebook.com/dialog/oauth")).toThrow();
  });

  it("returns a sanitized permission message for known provider failures", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "META_PERMISSION_REQUIRED",
            message: "provider detail should not be shown",
            request_id: "req-instagram",
            details: {},
          },
        }),
        { status: 403, headers: { "content-type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const error = await instagramApi
      .startConnection("/api/v1")
      .catch((reason: unknown) => reason);
    expect(error).toMatchObject({ code: "META_PERMISSION_REQUIRED" });
    const message = getInstagramConnectionErrorMessage(error);
    expect(message).toContain("permissions required");
    expect(message).not.toContain("provider detail");
  });
});
