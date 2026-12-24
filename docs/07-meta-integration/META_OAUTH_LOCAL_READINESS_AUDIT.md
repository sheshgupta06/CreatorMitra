# Meta Instagram Unified Login — Local OAuth Readiness Audit

## 1. Executive summary

## Milestone 7 Part F update — December 18, 2026

**Part F final decision: READY AFTER CONFIGURATION**

| Area | Status | Evidence |
|---|---|---|
| Unified Login backend implementation | PASS | Uses Facebook Login for Business `config_id`, `graph.facebook.com`, BISU code exchange, and `me/assigned_instagram_accounts` |
| OAuth state, callback, CSRF and tenant isolation | PASS | Single-use Redis `GETDEL`, 10-minute expiry, user binding, CSRF protection, owner-scoped persistence |
| Server-side token encryption | PASS | `TokenVaultService` with Fernet/MultiFernet; frontend response types contain no token fields |
| Frontend connect/disconnect and callback UI | PASS | Connect, multiple accounts, expired status, disconnect confirmation and sanitized callback notices |
| Local HTTPS and callback reachability | PASS | mkcert trust, Next.js HTTPS listener, browser load, proxy health and callback route verified |
| Active runtime Meta configuration | NOT VERIFIED | No `backend/.env` value or live environment was inspected; no live provider call was made |
| Dashboard configuration and redirect registration | NOT VERIFIED | Dashboard was not accessed or changed |
| Real test-user OAuth login | BLOCKED externally | Requires manual Dashboard setup and a test Instagram professional account |
| Webhook receiver and verification | BLOCKED | No webhook route or HTTPS webhook receiver was found in backend source |
| App Review / Advanced Access | NOT VERIFIED | May be required to connect users outside the app-role/tester set |

CreatorMitra's software implementation and local HTTPS setup are ready for a controlled test. The app is **not** ready for a real Meta test-user login yet because the active Meta app/configuration and runtime configuration are not verified. It must not use a static, manually generated SUAT as the OAuth credential source.

### Exact next manual action

Open the Meta App Dashboard for the app that owns the Instagram integration. In **Use cases > Manage messaging & content on Instagram > Customize > API setup with Unified login**, verify or create an **Instagram Login Compatible** Facebook Login for Business configuration, set its redirect URL to exactly:

```text
https://localhost:3000/api/v1/auth/instagram/callback
```

Then add `instagram_basic` and any additional permissions actually needed by the intended feature; set the configuration to the desired non-expiring or expiring SUAT mode; copy the generated `config_id`; and verify the configuration's live Login URL. Do not proceed to a real OAuth test until `META_APP_ID`, `META_APP_SECRET`, `META_LOGIN_CONFIG_ID`, and `META_REDIRECT_URI` are safely configured in the deployment/environment. The Dashboard should not be modified during automated tooling; perform this manual action yourself.

This is a read-only audit. It did not open or print `backend/.env`, contact Supabase, run migrations, change environment variables, access the Meta Dashboard, initiate OAuth, or stage/commit files.

## 1. Executive summary

**Final decision: READY AFTER CONFIGURATION**

The existing Milestone 7 implementation is structurally compatible with Meta's current Instagram API with Unified Login flow: it uses Facebook Login for Business with a `config_id`, the authorization-code grant, the `graph.facebook.com` token endpoint, and the documented client-business/account discovery requests. OAuth state, user binding, server-side token encryption, and tenant-scoped persistence are present in the inspected code.

A real local Meta connection has **not** been verified and should not be attempted yet. No active Meta Dashboard configuration or runtime redirect URI was inspected. Local HTTPS is now pass-verified, but no Instagram webhook receiver was found even though Meta's current Unified Login setup guide lists an HTTPS webhook endpoint as a prerequisite. External configuration and live provider behavior remain unverified.

This is a read-only audit. It did not inspect `backend/.env`, contact Supabase, run migrations, change environment variables, edit application code, or access the Meta Dashboard. The only requested file change is this report.

### Status summary

| Area | Status | Evidence boundary |
|---|---|---|
| Backend route registration and same-origin API proxy | PASS | Static source inspection |
| Unified Login authorization and account discovery flow | PASS | Source matches current official guide |
| Code-exchange request parameters | PARTIAL | Correct endpoint and documented core parameters; source adds `redirect_uri`, which the official example omits; no live exchange |
| OAuth state, callback sanitization, and tenant ownership | PASS | Static source and test inspection; not exercised against Meta |
| Encrypted server-side token storage | PASS | Static source inspection |
| Local HTTPS callback availability | PASS | Trusted mkcert certificate, HTTPS Next.js listener, browser load and proxy/callback reachability verified |
| Active Meta configuration, redirect registration, and granted access | NOT VERIFIED | Dashboard not accessed; only dated project notes exist |
| Meta webhook prerequisite | BLOCKED | No webhook receiver found in `backend/app` |
| Production callback origin | NOT VERIFIED | Actual deployed origin and runtime settings were not inspected |

## 2. Existing architecture verification

### Backend and frontend path

The API router includes the Instagram router under the configured `/api/v1` prefix. The Instagram router adds `/auth/instagram`, so the backend callback route is:

```text
GET /api/v1/auth/instagram/callback
```

The other implemented routes are:

| Method and route | Authentication and request | Response |
|---|---|---|
| `POST /api/v1/auth/instagram/connect` | Active CreatorMitra session; CSRF header; no body | `200` with `authorization_url`; configuration, rate-limit, session, or CSRF errors are returned through the API error handler |
| `GET /api/v1/auth/instagram/callback` | Active CreatorMitra session; Meta query parameters `state`, and either `code` or provider error | `303` to the configured frontend path with allowlisted status/error codes; provider failures do not return raw provider details |
| `GET /api/v1/auth/instagram/accounts` | Active CreatorMitra session | Account summaries containing local/account IDs, username, and connection status |
| `DELETE /api/v1/auth/instagram/accounts/{instagram_user_id}` | Active CreatorMitra session; CSRF header | `204` after local unlink; `404` for invalid or inaccessible account |

The Next.js catch-all route at `/api/v1/*` forwards requests to the backend, forwards browser cookies, and uses `redirect: "manual"` so it can return the backend's redirect response and `Location` header to the browser. The frontend client defaults to same-origin `/api/v1`, uses `credentials: "include"`, and adds CSRF headers for mutations.

The connection start and callback are separate from CreatorMitra platform login. Start is authenticated and CSRF-protected; callback is also authenticated and validates the server-held state against the same user. The callback's final destination is built from configured `FRONTEND_BASE_URL` plus a sanitized app-relative path, not from a user-controlled redirect parameter.

### Reusable implementation and current scope

- [`router.py`](../../backend/app/modules/instagram/router.py) implements initiation, callback, listing, disconnect, audit events, and safe callback redirects.
- [`provider.py`](../../backend/app/modules/instagram/provider.py) owns the Unified Login authorization, exchange, and account discovery requests.
- [`service.py`](../../backend/app/modules/instagram/service.py) encrypts/persists tokens, computes finite-expiry status, and performs local disconnect.
- [`oauth_state.py`](../../backend/app/modules/auth/oauth_state.py) provides expiring, single-use state storage using Redis `GETDEL` in production.
- [`token_vault.py`](../../backend/app/modules/auth/token_vault.py) uses a `MultiFernet` key ring for server-side token encryption.
- [`InstagramConnectionsPanel.tsx`](../../frontend/src/components/instagram/InstagramConnectionsPanel.tsx), [`InstagramCallbackNotice.tsx`](../../frontend/src/components/instagram/InstagramCallbackNotice.tsx), and [`instagram-api.ts`](../../frontend/src/lib/instagram-api.ts) provide connect, account listing, disconnect, and callback messaging.

The connection implementation does not synchronize Instagram profile details, media, or Insights. It does not fabricate those data. There is no Instagram webhook route in the inspected `backend/app` tree.

## 3. Unified Login compatibility

### Official Meta flow checked

Current official documentation reviewed:

- [Instagram API with Unified Login — overview](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login)
- [Get started](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started)
- [Authentication and access tokens](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/authentication)
- [Permissions](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/permissions)
- [Business onboarding](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/business-onboarding)
- [Eligibility and troubleshooting](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/eligibility-and-troubleshooting)
- [App Review](https://developers.facebook.com/documentation/instagram-platform/app-review)
- [Facebook Login for Business](https://developers.facebook.com/documentation/facebook-login/facebook-login-for-business)

The Unified Login documentation identifies Facebook Login for Business as the underlying login product. It requires a Meta app associated with a business portfolio, a Unified Login configuration, an HTTPS redirect URL, and an Instagram professional account. For the System-user/BISU configuration, the client business portfolio is required.

### Implementation comparison

| Flow step | Official Unified Login documentation | Inspected implementation | Assessment |
|---|---|---|---|
| Authorization | `GET https://www.facebook.com/dialog/oauth` with `client_id`, `config_id`, `redirect_uri`, `response_type=code`; `state` is an additional CSRF control | Uses the same host/path and required parameters, plus opaque `state` | PASS |
| Token exchange | Server-side `GET https://graph.facebook.com/v27.0/oauth/access_token` with Meta app ID, app secret, and authorization code | Uses `graph.facebook.com/{instagram_api_version}/oauth/access_token` with those parameters and `redirect_uri` | PARTIAL: endpoint and documented parameters match; current Meta examples omit the extra `redirect_uri`. Its acceptance is not established by source inspection or mocked tests |
| Client business ID | `GET /v27.0/me?fields=client_business_id` with the BISU token | Same request | PASS |
| Instagram account discovery | `GET /v27.0/me/assigned_instagram_accounts?fields=id,username`; requires `instagram_basic` | Same edge/fields; paginates via `after` cursor and accepts multiple accounts | PASS |
| API host/version | `graph.facebook.com`, versioned Graph API | `graph.facebook.com`, configured version defaulting to `v27.0` | PASS for source default; active runtime version is not verified |

The implementation does **not** use the legacy Instagram Login authorization or token endpoints. The Unified Login configuration ID replaces individually requested scopes in the authorization URL; the app does not send its legacy `INSTAGRAM_SCOPES` there.

`instagram_basic` is the documented permission required by the assigned-Instagram-accounts edge. Current official permission documentation says `business_management` is required for the separate BISU token-management API, not as a prerequisite for the documented account-discovery request. Older project-audit prose suggesting otherwise conflicts with that current guide; the correction in [`META_SUAT_FINAL_COMPATIBILITY_AUDIT.md`](./META_SUAT_FINAL_COMPATIBILITY_AUDIT.md) is consistent with the official documentation. Do not add `business_management` solely for account discovery.

Meta documents Instagram **Business and Creator professional accounts** as supported; Personal accounts are not eligible. It also documents that a client may share multiple Instagram accounts, and one BISU token can cover all accounts shared from a selected business portfolio. A client with separate portfolios may need separate connections.

The project configuration snapshot dated 2026-12-13 records a Unified Login setup with a generated configuration ID, System-user access token, and selected permissions `instagram_basic`, `instagram_manage_messages`, `instagram_manage_comments`, and `instagram_manage_insights`. This is historical owner-reported evidence only. It does not establish that the current Dashboard still has that configuration, that permissions are granted, or that any permission has Advanced Access.

### Token lifecycle and disconnect

The provider records `expires_in` when Meta returns it; account status becomes `expired` at that timestamp. If no expiry is returned, the connection is treated as non-expiring. The UI offers reconnect, and this implementation does not automatically refresh BISU tokens. Meta documents a BISU token-management API for refresh/manage operations, but the inspected implementation does not call it. If the selected configuration expires, reconnection is the implemented recovery.

An external uninstall, account move to another business portfolio, or other Meta-side invalidation may make a token unusable before a locally stored expiry. Without provider calls, webhooks, or a background health check, the local list can continue to show `connected` until a later API operation detects the invalid token.

Disconnect removes CreatorMitra's local account/token material; it does not remotely revoke the Meta integration. Meta's documented client-side invalidation path is for the client to remove the app from its Business Settings connected-apps/integrations list. The frontend correctly says its disconnect action does not revoke the Meta-side app authorization.

## 4. OAuth redirect URI findings

### Exact route and origin pattern

The exact callback **path** is verified:

```text
/api/v1/auth/instagram/callback
```

The intended local HTTPS example appears in backend configuration examples and automated test fixtures:

```text
https://localhost:3000/api/v1/auth/instagram/callback
```

This is an example, **not evidence that HTTPS is listening on port 3000**. The frontend's `dev` script is `next dev`, with no HTTPS flag or local TLS proxy configured in the inspected files. Its example `FRONTEND_BASE_URL` is `http://localhost:3000`. The Meta redirect setting is separate and the backend validates `META_REDIRECT_URI` as HTTPS. No active `META_REDIRECT_URI` value or local certificate/tunnel status was inspected. Therefore the exact working local callback URL is **NOT VERIFIED**, and local HTTPS is a blocker.

For production, the route pattern is:

```text
https://<deployed CreatorMitra frontend origin>/api/v1/auth/instagram/callback
```

No current production origin was verified. Older project documents mention `app.creatormitra.com`, but do not establish that it is the active deployment; this report does not treat it as the production URL.

### Origin and proxy requirements

For the intended browser-cookie flow, Meta should return to the public frontend origin at the callback path, where the Next.js `/api/v1/*` proxy forwards the request and authentication cookie to FastAPI. A callback pointed directly at a separate backend host would not use the frontend's same-origin proxy and may not carry the CreatorMitra browser session cookie required by the authenticated callback.

`META_REDIRECT_URI` is used in the authorization URL and the server-side exchange. Meta's Unified Login setup requires the HTTPS redirect URL to match the URL saved in the selected configuration. The route is registered in the API and handled by the frontend proxy, but exact equality with the active Dashboard configuration cannot be established without inspecting the Dashboard and runtime setting.

Register the exact HTTPS callback in **Instagram > API setup with Unified login > Configure your app > Redirect URL** (the selected `config_id` configuration). Use that exact URL in `META_REDIRECT_URI`; do not use a wildcard or a different host/port/path. The current official guide describes this configuration-level redirect setting. If the Dashboard also requires an allowed OAuth redirect entry in Facebook Login settings, keep that entry byte-for-byte identical.

## 5. Security findings

| Control | Status | Finding |
|---|---|---|
| State entropy | PASS | State is generated with Python `secrets.token_urlsafe(32)` and validated as a URL-safe opaque value. |
| Single use and expiry | PASS | Production Redis storage uses an expiring key and atomic `GETDEL`; bundle expiry is checked as well. |
| Authenticated-user binding | PASS | State stores the CreatorMitra user ID; callback requires an active principal and compares the bound ID before exchanging a code. |
| CSRF | PASS | Start and disconnect mutations use the existing CSRF dependency. Callback is a top-level GET and relies on state validation plus the authenticated session. |
| Token storage | PASS | Meta token is encrypted server-side through `TokenVaultService`; frontend account response types do not include tokens. |
| Logging and redirect leakage | PASS (static) | Callback redirects use fixed allowlisted result/error codes; raw provider errors, codes, and tokens are not placed in the redirect. Logging records endpoint names and provider error codes, not raw provider messages. `httpx`/`httpcore` request logging is set to WARNING. |
| Open redirects | PASS | The return path is sanitized to an app-relative path, and the frontend destination comes from configured `FRONTEND_BASE_URL`, not callback input. |
| Tenant isolation | PASS (static) | Queries filter by authenticated owner; `social_accounts` has a global unique `(platform, ig_user_id)` constraint; the business-connection foreign key binds account and owner. Migration `0008` grants the runtime role access and enables owner RLS; it rejects a privileged/BYPASSRLS runtime role. This audit did not connect to a database or execute RLS tests. |
| Session loss during Meta consent | PARTIAL | Callback itself requires the CreatorMitra session. If the session is missing/expired, the auth dependency returns the normal API `401` before callback redirect handling, so the browser may see an API error rather than the callback notice. This fails closed but needs a live browser/session test and a user-friendly expiry path. |
| Remote revocation | PARTIAL | Local disconnect is accurately distinguished from Meta-side removal. No deauthorization/uninstall webhook handler was found to promptly mark externally removed connections. |
| URL/query handling | PARTIAL | The authorization code and Graph API token parameters are transported in URLs as required by the documented GET flow. Application logs do not intentionally log those URLs; operational proxies/APM/egress logs must also avoid recording query strings. |

The callback's unauthenticated/expired-session behavior does not allow cross-user linking, but it is a usability and observability gap. No access token, App Secret, password, or private credential was requested or displayed during this audit.

## 6. Meta Dashboard checklist

The Dashboard itself was **not accessed**. The following reflects the repository's dated owner-reported snapshot, official Meta documentation, and items still needing owner verification.

| Item | Status | Required confirmation |
|---|---|---|
| App product/use case | PARTIAL | Project notes report Instagram API with Unified Login / Facebook Login for Business, Login variation `General`. Owner must verify the live app is owned by a business portfolio and has **Manage messaging & content on Instagram** with **API setup with Unified login** enabled. |
| Configuration ID and token type | PARTIAL | Notes say a configuration ID was generated and the token type was System-user/BISU with `Never` expiry. The actual current configuration and ID were not inspected; keep the ID private to deployment configuration (Meta says it is not itself a secret). |
| Redirect URL | NOT VERIFIED | Local callback is known and HTTPS-reachable. Dashboard registration and exact runtime `META_REDIRECT_URI` value remain unverified. |
| Permission selection | PARTIAL | Dated notes list `instagram_basic`, `instagram_manage_messages`, `instagram_manage_comments`, and `instagram_manage_insights` as selected, not approved or live-API verified. Confirm current selection and user-granted scopes in the Dashboard. Account discovery needs `instagram_basic`; other permissions are not used by this connection-only implementation. |
| Standard vs Advanced Access | PARTIAL | Official docs say saving the configuration grants Standard Access for testing people with an app role. Connecting clients without an app role requires Advanced Access for each permission and the app in Live mode. |
| App Review | NOT VERIFIED | No review status was inspected. A multi-business Tech Provider needs App Review/Advanced Access for production clients outside the app-role set. Meta's review may require successful API calls, screencasts, and reviewer instructions. |
| Business verification | NOT VERIFIED | Do not assume it is already complete or universally required. Follow the Dashboard/App Review requirements for this app; project notes correctly mark it as potentially requested. |
| Tester accounts | NOT VERIFIED | Current Unified Login instructions say to add a real Instagram professional account as an Instagram Tester and accept the invitation; Meta test users are not supported. The BISU test flow also requires an app role and full control of the client business. Confirm both as applicable to the selected configuration. |
| Webhook callback | BLOCKED | Current Unified Login setup guide lists an HTTPS endpoint able to receive and verify webhooks as a prerequisite. No Instagram webhook receiver was found in the inspected backend source. |
| Account type and asset ownership | NOT VERIFIED | Use a Business or Creator professional account and confirm it belongs to a business portfolio the tester can access. Personal accounts are unsupported. |

## 7. Local testing prerequisites

Before attempting the real OAuth handshake:

1. Use the verified local HTTPS origin `https://localhost:3000` and the existing Next.js proxy. The certificate is trusted in the Windows Current User root store and Next.js/Front-end browser loading passed. No production origin is established.
2. Set `META_REDIRECT_URI` to the exact callback URL `https://localhost:3000/api/v1/auth/instagram/callback` and register the same URL on the active Unified Login configuration. Keep it aligned with the host receiving browser cookies and the Next.js proxy.
3. Ensure the proxy's `BACKEND_INTERNAL_URL` reaches the local FastAPI service. In the inspected code its fallback is `http://127.0.0.1:8000`; Docker Compose uses the backend service name.
4. Confirm the app's active Unified Login configuration, token type, expiry, and `instagram_basic` permission in Meta Dashboard. Do not share the App Secret or any access token.
5. Add an eligible Instagram professional test account, accept its Instagram Tester invitation, and satisfy the app-role/client-business control requirements for the BISU test.
6. Resolve the HTTPS webhook endpoint prerequisite in the current Meta setup guide. Do not subscribe to fields or claim webhook behavior until a receiver is implemented and verified.
7. Keep the CreatorMitra session active in the same browser through the Meta round trip. The callback is user-bound and requires the authenticated session cookie.
8. Use a disposable development/test account and confirm multi-account selection, cancellation, missing permissions, and account discovery. Inspect only sanitized application logs; do not log raw callback query strings or outbound request URLs.

Automated tests reviewed use mocked Meta responses and demonstrate the URL shape, token exchange endpoint, account pagination, state tampering/replay/expiry, user mismatch, denial, missing code, provider failures, and safe redirect output. The focused backend suite passed **10/10** and the frontend Instagram suite passed **8/8** during this Part F audit. They cannot establish Dashboard configuration, granted scopes, actual response behavior, or a real Meta OAuth round trip. No live provider call or live database migration was performed.

## 8. Blockers and risks

1. **No active Dashboard/runtime values inspected:** The real `META_REDIRECT_URI`, selected `config_id`, permission grants, app mode, tester roles, and app review state are unknown.
2. **Webhook prerequisite not met in source:** Official Unified Login setup documentation lists an HTTPS webhook endpoint as a prerequisite, but no Instagram webhook receiver was found. This is a blocker for claiming full Meta setup readiness.
3. **No live code-exchange test:** The code exchange includes an extra `redirect_uri` parameter beyond the official Unified Login example. The endpoint and core parameters match; the additional parameter should be confirmed in a real development-mode test before claiming the request is verified.
4. **Token storage length:** The provider enforces a 8192-character maximum for exchanged access tokens. Official Unified Login documentation warns that access-token length changes and recommends variable-length storage without a specific maximum; live responses should verify this guard is not too restrictive.
5. **Session-expiry UX:** An unauthenticated callback is rejected before the route can return a sanitized frontend notice. The state remains fail-closed, but the browser experience may be a raw API `401`.
6. **External invalidation detection:** There is no webhook/background validation to notice business-app removal or a moved account promptly. Stored status can be stale until a later provider call.
7. **Business/Creator labeling:** The connection panel says “business account” in its descriptive/empty-state copy. Unified Login also supports Creator professional accounts; this is a copy mismatch, not a provider-flow incompatibility.
8. **Documentation drift:** Several older Meta integration documents describe Instagram Login endpoints/scopes or outdated account-discovery assumptions. Use the current Unified Login docs and the later correction in the SUAT audit when operating this implementation.
9. **Git baseline risk:** At audit start the working tree showed top-level project trees/files as untracked. The root `.gitignore` currently ignores `.env` and `.env.*` except `.env.example`, and `git check-ignore` confirmed backend/frontend `.env` paths match those rules. However, `.gitignore` itself is untracked, so these protections are not yet part of a tracked baseline. No staged paths were present. This audit did not stage anything.

## 9. Exact next steps

1. **Owner-only Dashboard check:** Confirm the current app/use case, Unified Login configuration, BISU token type/expiry, `instagram_basic`, app mode, and Instagram Tester/app-role/business-control status. Do not send credentials or tokens.
2. **Verify the HTTPS callback origin:** The existing local HTTPS listener and Next.js proxy are verified. Set the exact callback path in the active Unified Login configuration and `META_REDIRECT_URI`. Do not use a docs-only production domain as evidence of deployment.
3. **Meet Meta's setup prerequisites:** Implement/configure a verifiable HTTPS webhook receiver, or obtain confirmation from the Dashboard that the OAuth-only test can proceed without it. Do not claim webhook/deauthorization behavior before implementation and signature testing.
4. **Run one controlled real development-mode OAuth test:** Use an authorized professional test account, retain the same CreatorMitra session, and verify consent, callback state, code exchange, `/me`, assigned accounts, persistence, and account listing. Confirm whether the extra token-exchange `redirect_uri` is accepted. Record only sanitized status and request IDs.
5. **Exercise user-visible failures:** Test denial, expired/missing state, revoked/expired token handling, permission omission, and session expiry. Verify no raw code, token, secret, or provider message appears in browser URLs, logs, or frontend responses.
6. **Confirm account lifecycle:** Test two shared accounts and a second client business portfolio, cross-tenant duplicate rejection, local disconnect, and Meta-side removal separately. Treat local disconnect as local cleanup only.
7. **Before public clients:** Complete App Review/Advanced Access for each permission actually used and switch the app to Live mode as required. Confirm Business Verification and legal/reviewer requirements in Meta's current Dashboard workflow. Leave media/Insights synchronization disabled until its permissions and endpoint behavior are verified.
8. **Resolve repository tracking separately:** Review the untracked project baseline and ensure `.gitignore` is tracked before any future staging/commit. This audit did not stage or commit files.

## 10. Final readiness decision

**READY AFTER CONFIGURATION**

The implementation is a credible Unified Login foundation, and its documented authorization and account-discovery flow matches current official Meta guidance. Local HTTPS, callback reachability, state protection, encrypted storage, frontend integration and mocked OAuth behavior are evidenced. The integration is ready for configuration and a future controlled test, but is not ready for a real test-user login until the active Dashboard configuration, runtime environment, redirect registration, tester account, and applicable webhook/App Review prerequisites are verified. No real OAuth round trip has been performed.

### Audit scope and change confirmation

- **Files inspected:** backend Instagram router/provider/service/schemas and API registration; auth state/security/token-vault/config/logging; migration `0008_instagram_unified_login` and relevant models; frontend Instagram API/client/panel/callback notice/proxy/environment example/package script; relevant tests; root `.gitignore`; Meta Unified Login architecture, configuration status, permission, and compatibility documents.
- **Report created:** `docs/07-meta-integration/META_OAUTH_LOCAL_READINESS_AUDIT.md`.
- **Not inspected:** `backend/.env` and all secret values; live Supabase; active Meta Dashboard configuration; production environment values.
- **No application source, database, migrations, environment variables, or Meta Dashboard settings were changed. No files were staged or committed.**
