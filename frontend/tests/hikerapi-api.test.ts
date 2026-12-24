import { readFileSync } from "node:fs";

import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClientError } from "@/lib/api-client";
import { hikerapiApi } from "@/lib/hikerapi-api";
import {
  getPublicProfileErrorMessage,
  getPublicProfileSourceLabel,
  getPublicProfileState,
  validateInstagramUsername,
} from "@/lib/hikerapi-connection-ui";

describe("HikerAPI public profile client and UI state", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("validates public Instagram usernames without accepting URLs or @ prefixes", () => {
    expect(validateInstagramUsername("")).toContain("Enter");
    expect(validateInstagramUsername("@creator")).toContain("no @");
    expect(validateInstagramUsername("https://instagram.com/creator")).toContain("no @");
    expect(validateInstagramUsername("bad username")).toContain("no @");
    expect(validateInstagramUsername("public.creator_1")).toBeNull();
  });

  it("looks up one public profile through the authenticated backend endpoint", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          provider: "hikerapi",
          profile: {
            pk: "123",
            username: "public.creator",
            full_name: "Public Creator",
            is_private: false,
            profile_pic_url: null,
            profile_pic_url_hd: null,
            is_verified: true,
            media_count: 30,
            follower_count: 100,
            following_count: 20,
            biography: "Public bio",
            external_url: null,
            account_type: null,
            is_business: false,
            business_category_name: null,
            category_name: null,
            category: null,
          },
          stored_profile_id: "11111111-1111-4111-8111-111111111111",
          provenance: {
            source_type: "public_research",
            source_id: "22222222-2222-4222-8222-222222222222",
            external_source_ref: "HIKERAPI_PUBLIC",
            collected_at: "2026-12-19T12:00:00Z",
            license_reference: "hikerapi_public_profile",
            data_freshness: "hikerapi_public_snapshot",
            is_synthetic: false,
            is_public_research: true,
          },
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await hikerapiApi.lookupPublicProfile("public.creator", "/api/v1");

    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      "/api/v1/hikerapi/public-profile?username=public.creator"
    );
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({
      method: "GET",
      credentials: "include",
    });
    expect(response.provider).toBe("hikerapi");
    expect(response.provenance.external_source_ref).toBe("HIKERAPI_PUBLIC");
    expect(response.profile.follower_count).toBe(100);
    expect(JSON.stringify(response)).not.toMatch(/hikerapi_token|x-access-key|access_token/i);
  });

  it("restores saved connections and explicitly disconnects one owner-scoped profile", async () => {
    vi.stubGlobal("document", { cookie: "cm_csrf_token=csrf-public-profile" } as unknown as Document);
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            items: [
              {
                profile_id: "11111111-1111-4111-8111-111111111111",
                social_account_id: "22222222-2222-4222-8222-222222222222",
                username: "public.creator",
                full_name: "Public Creator",
                profile_picture_url: null,
                follower_count: 100,
                following_count: 20,
                media_count: 30,
                connection_status: "connected",
                sync_status: "synced",
                last_synced_at: "2026-12-19T12:00:00Z",
                provenance: {
                  source_type: "public_research",
                  source_id: "33333333-3333-4333-8333-333333333333",
                  external_source_ref: "HIKERAPI_PUBLIC",
                  collected_at: "2026-12-19T12:00:00Z",
                  license_reference: "hikerapi_public_profile",
                  data_freshness: "hikerapi_public_snapshot",
                  is_synthetic: false,
                  is_public_research: true,
                },
              },
            ],
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            disconnected: true,
            profile_id: "11111111-1111-4111-8111-111111111111",
            connection_status: "disconnected",
            historical_data_preserved: true,
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      );
    vi.stubGlobal("fetch", fetchMock);

    const restored = await hikerapiApi.listConnections("/api/v1");
    const disconnected = await hikerapiApi.disconnectConnection(
      "11111111-1111-4111-8111-111111111111",
      "/api/v1"
    );

    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/hikerapi/connections");
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({
      method: "GET",
      credentials: "include",
    });
    expect(restored.items).toHaveLength(1);
    expect(restored.items[0]?.connection_status).toBe("connected");
    expect(restored.items[0]?.sync_status).toBe("synced");
    expect(fetchMock.mock.calls[1]?.[0]).toBe(
      "/api/v1/hikerapi/connections/11111111-1111-4111-8111-111111111111"
    );
    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({
      method: "DELETE",
      credentials: "include",
      headers: { "X-CSRF-Token": "csrf-public-profile" },
    });
    expect(disconnected.historical_data_preserved).toBe(true);
  });

  it("maps quota, missing-profile and provider failures to safe UI states", () => {
    expect(
      getPublicProfileErrorMessage(
        new ApiClientError("provider detail", 503, "HIKERAPI_INSUFFICIENT_BALANCE")
      )
    ).toContain("quota is exhausted");
    expect(
      getPublicProfileErrorMessage(
        new ApiClientError("provider detail", 404, "HIKERAPI_PROFILE_NOT_FOUND")
      )
    ).toContain("not found");
    expect(
      getPublicProfileErrorMessage(
        new ApiClientError("provider detail", 502, "HIKERAPI_PROVIDER_ERROR")
      )
    ).not.toContain("provider detail");
  });

  it("distinguishes public and private profile UI states", () => {
    expect(
      getPublicProfileState({
        pk: "1",
        username: "public.creator",
        full_name: null,
        is_private: false,
        profile_pic_url: null,
        profile_pic_url_hd: null,
        is_verified: null,
        media_count: null,
        follower_count: null,
        following_count: null,
        biography: null,
        external_url: null,
        account_type: null,
        is_business: null,
        business_category_name: null,
        category_name: null,
        category: null,
      })
    ).toBe("public");

    expect(
      getPublicProfileState({
        pk: "1",
        username: "private.creator",
        full_name: null,
        is_private: true,
        profile_pic_url: null,
        profile_pic_url_hd: null,
        is_verified: null,
        media_count: null,
        follower_count: null,
        following_count: null,
        biography: null,
        external_url: null,
        account_type: null,
        is_business: null,
        business_category_name: null,
        category_name: null,
        category: null,
      })
    ).toBe("private");

    expect(getPublicProfileSourceLabel("HIKERAPI_PUBLIC")).toBe("PUBLIC_PROFILE");
  });

  it("keeps provider-specific branding out of user-facing UI strings", () => {
    const messages = [
      getPublicProfileErrorMessage(
        new ApiClientError("provider detail", 503, "HIKERAPI_INSUFFICIENT_BALANCE")
      ),
      getPublicProfileErrorMessage(
        new ApiClientError("provider detail", 502, "HIKERAPI_PROVIDER_ERROR")
      ),
    ];
    expect(messages.join(" ")).not.toMatch(/hikerapi/i);
    expect(messages.join(" ")).not.toContain("HIKERAPI_PUBLIC");

    const userFacingSources = [
      readFileSync("src/components/instagram/InstagramConnectionsPanel.tsx", "utf8"),
      readFileSync("src/app/instagram-connect/page.tsx", "utf8"),
      readFileSync("src/lib/auth-navigation.ts", "utf8"),
    ].join("\n");
    expect(userFacingSources).not.toContain("HikerAPI Public Data");
    expect(userFacingSources).not.toContain("HIKERAPI_PUBLIC");
    expect(userFacingSources).not.toContain("through HikerAPI");
    expect(userFacingSources).not.toContain("HikerAPI quota");
    expect(userFacingSources).not.toContain("HikerAPI authentication");
  });
});
