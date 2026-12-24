# CreatorMitra — Meta & Instagram Integration Architecture

**Document ID:** `CM-META-001`  
**Phase:** Phase 2 Specification → **Implemented in Phase 7** (`MASTER_ROADMAP.md`)  
**Primary References:** [`DATA_SOURCE_AUDIT.md`](../02-research/DATA_SOURCE_AUDIT.md), [`PRD.md`](../01-product/PRD.md) (`FR-IG-01`–`05`, `FR-AUD-01`–`02`), [`API_SPEC.md`](../03-architecture/API_SPEC.md)  
**Status:** Phase 2 Architecture Baseline (Gated by Meta App Setup & App Review)

---

## 1. Integration Principles (`BP-S5B`, `BP-S24 #4–5`)

1. **Official Meta APIs Only:** Uses **Instagram API with Instagram Login** (`graph.instagram.com`). No password collection, no unofficial scraping, no shared global Instagram token.
2. **Professional Accounts Only:** Meta's Instagram API supports **Business and Creator** accounts only. Personal accounts are unsupported (the legacy Basic Display API is deprecated).
3. **Never Assume Unverified Permissions:** Features degrade gracefully if scopes are missing, account eligibility fails, or fields are unavailable.

---

## 2. OAuth 2.0 & Token Lifecycle Architecture (`FR-IG-01`–`04`)

```text
1. Authenticated Creator clicks "Connect Instagram"
2. FastAPI generates cryptographic `state` (stored in Redis bound to owner_user_id, short TTL)
3. Browser redirects to Meta Instagram Login authorization screen requesting:
     - instagram_business_basic
     - instagram_business_manage_insights
4. User approves permissions -> Meta returns `code` + `state` to `/api/v1/instagram/connect/callback`
5. Backend validates `state` against Redis (rejects missing/mismatched state with 400/403)
6. Backend exchanges `code` for short-lived token, then exchanges for long-lived token (~60 days)
7. Token encrypted via KMS/Fernet and stored in `oauth_tokens` (`social_accounts.connection_status = 'connected'`)
8. Enqueue rate-limited `meta_sync` Celery job -> fetch profile, media & permitted insights (`source_type = 'meta_api'`)
```

- **Token Expiry & Refresh (`FR-IG-03`, `FR-IG-04`):** Track `expires_at` in `oauth_tokens`; schedule proactive refresh prior to 60-day expiry. If refresh fails or user revokes permissions in Instagram settings, transition `social_accounts.connection_status` to `expired`/`revoked` and prompt reconnection.
- **Disconnect & Data Deletion (`NFR-SEC-02`):** `/api/v1/instagram/disconnect` halts `meta_sync`, clears/revokes stored tokens, and preserves user's right to purge synced account data. `/api/v1/instagram/data-deletion` handles Meta-signed deletion callbacks required for App Review.

---

## 3. Verified Scopes, Metrics & Platform Limits (`DATA_SOURCE_AUDIT.md`)

| Dimension | Verified Behavior (`developers.facebook.com`) | Architecture / UX Impact |
| :--- | :--- | :--- |
| **Required Scopes** | `instagram_business_basic`, `instagram_business_manage_insights` | Store exact `granted_scopes` per account; gate `Module 6` on Insights scope |
| **Rate Limit** | **200 calls / user (token) / hour** (Business Use Case, `X-Business-Use-Case-Usage` header) | Enforce per-account throttling & backoff inside Celery `meta_sync` worker |
| **Media Views Metric** | **`views`** replaces **deprecated** `impressions` and `plays` | Never query deprecated `impressions`/`plays` (fails on post-July 2, 2024 media) |
| **Insights Retention** | Standard Insights retention up to **2 years**; `online_followers` rolling ~30 days | Sync snapshots periodically into `media_performance_history` (`BP-S6B`) |
| **100-Follower Rule** | `follower_count` series, `online_followers`, and `follower_demographics` return empty below **100 followers** | Display `availability_status = 'insufficient_followers'` cleanly (`AC-AUD-01`) |
| **Demographics Cap** | Geographic breakdowns (`country`, `city`) capped at **top 45** entries | Render top locations accurately without asserting full-audience totals |
| **Unverified Read Fields** | `media_product_type` parity on `graph.instagram.com` and `video_duration` on `IG Media` reads remain **unverified** | Treat `video_duration_seconds` and `media_product_type` as nullable; verify empirically in Phase 7 with `Own Test Account` (`UD-10`) |

---

## 4. Development vs. Production Access Gates

- **Development Mode (Phase 7 Testing):** Uses **Standard Access** strictly with accounts holding Admin/Developer/Tester roles on the Meta Developer App (`Own Test Account`).
- **Production Rollout Gate:** External Creator onboarding requires **Meta App Review (Advanced Access)** for `instagram_business_basic` and `instagram_business_manage_insights`, plus Business Verification if required by Meta (`RSK-01`), along with published Privacy Policy, Terms of Service, and working Data Deletion callback (`RSK-10`).
