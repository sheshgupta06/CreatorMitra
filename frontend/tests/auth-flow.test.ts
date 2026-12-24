import fs from "node:fs";
import path from "node:path";
import { Fragment, createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthShell } from "@/components/auth/AuthShell";
import { GoogleOAuthButton } from "@/components/auth/GoogleOAuthButton";
import { StatusAlert, TextField } from "@/components/ui";
import {
  apiRequest,
  readCookieValue,
  setSessionExpiredHandler,
} from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";
import {
  BLUEPRINT_NAV_ITEMS,
  canUserAccessRoute,
  getNavigationForRole,
  sanitizeNextPath,
} from "@/lib/auth-navigation";
import type { AuthenticatedUserSummary } from "@/lib/auth-types";

function stubBrowserCsrfCookie(value: string): void {
  vi.stubGlobal("document", { cookie: value } as unknown as Document);
}

describe("frontend security & CSRF api-client", () => {
  afterEach(() => {
    setSessionExpiredHandler(null);
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("extracts cm_csrf_token safely and injects X-CSRF-Token only on mutations", async () => {
    expect(readCookieValue("cm_csrf_token", "other=1; cm_csrf_token=tok_abc%3D1")).toBe(
      "tok_abc=1"
    );

    stubBrowserCsrfCookie("cm_csrf_token=csrf_secret_123");
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    await apiRequest("/auth/me", { method: "GET", baseUrlOverride: "/api/v1" });
    await authApi.logout("/api/v1");

    const getHeaders = fetchMock.mock.calls[0]?.[1]?.headers as Record<string, string>;
    const postHeaders = fetchMock.mock.calls[1]?.[1]?.headers as Record<string, string>;
    expect(getHeaders["X-CSRF-Token"]).toBeUndefined();
    expect(postHeaders["X-CSRF-Token"]).toBe("csrf_secret_123");
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/v1/auth/logout");
  });

  it("handles 401 expiry via single-flight refresh + retry and notifies on failed refresh", async () => {
    stubBrowserCsrfCookie("cm_csrf_token=csrf_tok_1");
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            error: {
              code: "UNAUTHORIZED",
              message: "Expired",
              request_id: "r1",
              details: {},
            },
          }),
          { status: 401, headers: { "content-type": "application/json" } }
        )
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ refreshed: true }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            user: {
              user_id: "u1",
              email: "creator@example.com",
              role: "creator",
              auth_provider: "email",
              is_email_verified: true,
              display_name: "Maya",
            },
            instagram_connection: null,
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      );
    vi.stubGlobal("fetch", fetchMock);

    const me = await authApi.getMe("/api/v1");
    expect(me.user.email).toBe("creator@example.com");
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/v1/auth/refresh");

    // Failed refresh triggers sessionExpiredHandler
    const onExpired = vi.fn();
    setSessionExpiredHandler(onExpired);
    const failFetch = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(null, { status: 401 }));
    vi.stubGlobal("fetch", failFetch);

    await expect(authApi.getMe("/api/v1")).rejects.toMatchObject({ statusCode: 401 });
    expect(onExpired).toHaveBeenCalledTimes(1);
  });

  it("calls all auth endpoints cleanly and never touches localStorage or sessionStorage", async () => {
    const srcDir = path.resolve(__dirname, "../src");
    const collectFiles = (dir: string): string[] => {
      const entries = fs.readdirSync(dir, { withFileTypes: true });
      return entries.flatMap((entry) => {
        const full = path.join(dir, entry.name);
        return entry.isDirectory() ? collectFiles(full) : [full];
      });
    };
    for (const file of collectFiles(srcDir)) {
      const content = fs.readFileSync(file, "utf-8");
      expect(content).not.toMatch(/localStorage|sessionStorage/);
    }

    stubBrowserCsrfCookie("cm_csrf_token=csrf_tok_2");
    const fetchMock = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    await authApi.signup({ email: "a@example.com", password: "StrongPassword!99" }, "/api/v1");
    await authApi.login({ email: "a@example.com", password: "StrongPassword!99" }, "/api/v1");
    await authApi.verifyEmail("ver_token_1234567890", "/api/v1");
    await authApi.resendVerification("a@example.com", "/api/v1");
    await authApi.forgotPassword("a@example.com", "/api/v1");
    await authApi.resetPassword("rst_token_1234567890", "NewStrongPass!99", "/api/v1");
    await authApi.linkGoogle(
      { id_token: "a".repeat(40), current_password: "StrongPassword!99" },
      "/api/v1"
    );
    await authApi.logoutAll("/api/v1");

    const calledUrls = fetchMock.mock.calls.map((c) => c[0]);
    expect(calledUrls).toEqual([
      "/api/v1/auth/signup",
      "/api/v1/auth/login",
      "/api/v1/auth/verify-email",
      "/api/v1/auth/resend-verification",
      "/api/v1/auth/forgot-password",
      "/api/v1/auth/reset-password",
      "/api/v1/auth/link/google",
      "/api/v1/auth/logout-all",
    ]);
  });

  it("builds safe Google OAuth start URLs rejecting open redirects", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "/api/v1");
    expect(authApi.buildGoogleStartUrl("/dashboard")).toBe(
      "/api/v1/auth/google/start?next=%2Fdashboard"
    );
    expect(authApi.buildGoogleStartUrl("//evil.com")).toBe(
      "/api/v1/auth/google/start?next=%2Fdashboard"
    );
    expect(sanitizeNextPath("https://evil.com")).toBe("/dashboard");
    expect(sanitizeNextPath("/settings/security")).toBe("/settings/security");
  });
});

describe("role-aware navigation & protected route guards", () => {
  const verifiedCreator: AuthenticatedUserSummary = {
    user_id: "u-creator",
    email: "creator@example.com",
    role: "creator",
    auth_provider: "email",
    is_email_verified: true,
    display_name: "Creator",
  };
  const verifiedBrand: AuthenticatedUserSummary = {
    ...verifiedCreator,
    user_id: "u-brand",
    role: "brand",
  };
  const verifiedAdmin: AuthenticatedUserSummary = {
    ...verifiedCreator,
    user_id: "u-admin",
    role: "admin",
  };

  it("preserves all 12 original Blueprint modules and scopes navigation per role", () => {
    expect(BLUEPRINT_NAV_ITEMS.map((item) => item.moduleNumber)).toEqual([
      1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12,
    ]);

    const creatorIds = getNavigationForRole("creator").map((i) => i.id);
    expect(creatorIds).toContain("dashboard");
    expect(creatorIds).toContain("instagram-connect");
    expect(creatorIds).not.toContain("creator-discovery");
    expect(creatorIds).not.toContain("admin-governance");

    const brandIds = getNavigationForRole("brand").map((i) => i.id);
    expect(brandIds).toContain("creator-discovery");
    expect(brandIds).not.toContain("admin-governance");

    const adminIds = getNavigationForRole("admin").map((i) => i.id);
    expect(adminIds).toHaveLength(12);
    expect(adminIds).toContain("admin-governance");
  });

  it("enforces authentication, verification gate, and role restrictions on routes", () => {
    expect(canUserAccessRoute(null)).toEqual({
      allowed: false,
      reason: "unauthenticated",
    });
    expect(
      canUserAccessRoute({ ...verifiedCreator, is_email_verified: false })
    ).toEqual({
      allowed: false,
      reason: "unverified",
    });
    expect(canUserAccessRoute(verifiedCreator, ["admin"])).toEqual({
      allowed: false,
      reason: "forbidden",
    });
    expect(canUserAccessRoute(verifiedBrand, ["brand", "admin"])).toEqual({
      allowed: true,
      reason: null,
    });
    expect(canUserAccessRoute(verifiedAdmin, ["admin"])).toEqual({
      allowed: true,
      reason: null,
    });
  });

  it("renders accessible auth shell, form controls, status alerts, and Google button", () => {
    const html = renderToStaticMarkup(
      createElement(AuthShell, {
        title: "Sign in",
        subtitle: "Access CreatorMitra",
        children: createElement(
          Fragment,
          null,
          createElement(StatusAlert, {
            tone: "error",
            title: "Invalid credentials",
            description: "Invalid email or password.",
          }),
          createElement(TextField, {
            label: "Email address",
            name: "email",
            type: "email",
            error: "Enter a valid email",
          }),
          createElement(GoogleOAuthButton, { nextPath: "/dashboard" })
        ),
      })
    );
    expect(html).toContain("Sign in");
    expect(html).toContain('role="alert"');
    expect(html).toContain('aria-invalid="true"');
    expect(html).toContain("Continue with Google");
    expect(html).toContain("/api/v1/auth/google/start?next=%2Fdashboard");
  });
});
