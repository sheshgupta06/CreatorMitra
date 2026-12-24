# CreatorMitra — Database ER Diagram & Schema Specification

**Document ID:** `CM-ARC-004`  
**Phase:** Phase 2 — Project Foundation  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Section 14), [`DATA_DICTIONARY.md`](../02-research/DATA_DICTIONARY.md), [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md)  
**Status:** Phase 2 Logical-to-Physical Schema Design (Pre-Migration)

---

## 1. Schema Design Rules (`BP-S14`)

1. **Primary Keys:** UUIDv4 (`uuid`) for all core entities to prevent enumerable ID guessing (`NFR-SEC-02`).
2. **Timestamps:** `created_at` and `updated_at` (`TIMESTAMPTZ`, UTC) on all mutable tables.
3. **User Isolation:** Every user-owned entity carries `owner_user_id` (`FK -> users.id ON DELETE CASCADE`) indexed for fast single-tenant scoping (`FR-AUTH-06`).
4. **Provenance Enforcement:** `creator_profiles`, `media`, `media_insights`, `media_performance_history`, and `audience_insights` carry `source_type`, `source_id`, `collected_at`, `license_reference`, and `data_freshness`.
5. **Migrations:** Managed exclusively via **Alembic**; zero manual ad-hoc production DDL.

---

## 2. Entity-Relationship Diagram (Active MVP Entities)

```mermaid
erDiagram
    users ||--o{ user_roles : has
    users ||--o{ user_sessions : maintains
    user_sessions ||--o| user_sessions : rotates_to
    users ||--o{ social_accounts : owns
    social_accounts ||--o| oauth_tokens : stores
    users ||--o{ data_import_jobs : initiates
    data_sources ||--o{ data_import_jobs : tracks
    users ||--o{ creator_profiles : owns
    social_accounts ||--o{ creator_profiles : feeds
    creator_profiles ||--o{ media : publishes
    media ||--o| media_insights : latest_metrics
    media ||--o{ media_performance_history : snapshots
    social_accounts ||--o{ audience_insights : demographics
    creator_profiles ||--o{ analysis_reports : analyzed_in
    analysis_reports ||--o{ ai_recommendations : informs
    analysis_reports ||--o{ content_ideas : grounds
    users ||--o{ ai_usage_logs : incurs
    users ||--o{ mcp_audit_logs : invokes
    data_deletion_requests {
        uuid id PK
        string confirmation_code UK
        string ig_user_id_hash
        string status
    }
```

---

## 3. Active MVP Tables (16 Blueprint Entities + `user_sessions` + `ai_usage_logs`)

> **Migration Progression:**
> - **Phase 3.1 Baseline (`0002_core_auth_and_ingestion_foundation`):** Applied to Supabase PostgreSQL `17.12` (`public` schema). Created initial 5 application tables (`users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`) under the prior email/Google auth model, plus Stage 3B RLS lockdown (`relrowsecurity = true`, `0` permissive policies, `PUBLIC`/`anon`/`authenticated`/`service_role` revoked).
> - **Phase 4 Instagram-Exclusive Auth (`0003_instagram_exclusive_auth` — Planned / Not Yet Created):**
>   1. **Alter `users`:** `ALTER COLUMN email DROP NOT NULL`, drop legacy global `email` unique constraint/index and replace with partial unique index `ix_users_email_non_null` (`UNIQUE (email) WHERE email IS NOT NULL`), drop legacy columns (`password_hash`, `google_sub`, `is_email_verified`), set `auth_provider` default to `'instagram'`, and replace `ck_users_valid_auth_provider` with `CHECK (auth_provider = 'instagram')`.
>   2. **Single Super Admin Guard & Role Model (`AD-015` — Confirmed Phase 4.1.2):** Enforce at most one Super Admin (`role = 'admin'`) at database level via `CREATE UNIQUE INDEX uq_user_roles_single_admin ON public.user_roles (role) WHERE role = 'admin';` and update the normal internal role constraint from `'creator'` (`0002`) to **`'user'`** (`CHECK (role IN ('user', 'admin'))`) inside migration `0003` *(not yet created; `0002` / `core.py` unchanged until Phase 4.2)*. Meta App Admin/Developer/Tester accounts not matching the single owner `ig_user_id` receive strictly `'user'`.
>   3. **Create `social_accounts`:** Linked to `users.id` (`ON DELETE CASCADE`), anchored by `UNIQUE (platform, ig_user_id)`, indexed on `owner_user_id`, with `CHECK (connection_status IN ('connected', 'expired', 'revoked', 'disconnected'))`. For MVP (`AD-011`), each user links one primary Instagram account (`1:1` service invariant).
>   4. **Create `oauth_tokens`:** `social_account_id UNIQUE FK -> social_accounts.id ON DELETE CASCADE`, storing `encrypted_access_token`, `encryption_key_version VARCHAR(32) NOT NULL DEFAULT 'v1'`, `token_type`, `expires_at`, and `revoked_at`.
>   5. **Create `data_deletion_requests`:** Non-PII deletion receipt tracking (`confirmation_code UNIQUE NOT NULL`, `ig_user_id_hash VARCHAR(64) NOT NULL`, `status VARCHAR(32) NOT NULL` with `CHECK (status IN ('pending', 'completed', 'already_deleted'))`, `requested_at`, `completed_at`, `created_at`) without any foreign key to `users` so confirmation checks survive `users` row deletion (`SECURITY INVOKER` RLS via `app.deletion_confirmation_code`).
>   6. **Mandatory Inline RLS (`REV-04`):** Execute `ALTER TABLE public.social_accounts ENABLE ROW LEVEL SECURITY;`, `ALTER TABLE public.oauth_tokens ENABLE ROW LEVEL SECURITY;`, and `ALTER TABLE public.data_deletion_requests ENABLE ROW LEVEL SECURITY;` directly inside `0003` with zero permissive policies for `PUBLIC`/`anon`/`authenticated`/`service_role`.
> - **Planned Runtime Role & RLS Separation (`AD-013` Option B — Not Yet Executed):** Currently `postgres` owns all `public` tables (`rolbypassrls = true`, `rolcreaterole = true`), so application-user RLS isolation is **not active yet**. In Phase 4.2, `creatormitra_app` (`LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`) will be provisioned with `USAGE ON SCHEMA public`, `SELECT` ONLY on `user_roles` & `data_sources`, scoped DML on tenant tables (**excluding `alembic_version`**), `USAGE, SELECT` on sequences, `TO creatormitra_app` RLS policies evaluating `NULLIF(current_setting('app.current_user_id', true), '')::uuid`, and 3 tightened `SECURITY DEFINER` pre-auth functions (`postgres` owned) while `postgres` (`DIRECT_DATABASE_URL`) remains strictly for migrations.

### 3.1 Identity, Auth, Sessions & Instagram OAuth (`AD-011`)

#### `users`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `email` | `VARCHAR(320)` | `NULL` *(partial unique index `WHERE email IS NOT NULL`)* | Optional non-auth contact metadata (`0003` drops `NOT NULL`; Meta Instagram Login does **not** guarantee email) |
| `password_hash` | `TEXT` | *(Removed in `0003`)* | Legacy column from `0002` dropped by `0003`; password auth is permanently disabled (`AD-011`) |
| `auth_provider` | `VARCHAR(32)` | `NOT NULL, DEFAULT 'instagram'` | `CHECK (auth_provider = 'instagram')` (`AD-011`; `0003` replaces `0002` `ck_users_valid_auth_provider` `('email', 'google')`) |
| `google_sub` | `VARCHAR(255)` | *(Removed in `0003`)* | Legacy column from `0002` dropped by `0003`; Google OAuth removed (`AD-011`) |
| `is_email_verified` | `BOOLEAN` | *(Removed in `0003`)* | Legacy column from `0002` dropped by `0003` (`AD-011`) |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Account soft-disable flag |
| `deleted_at` | `TIMESTAMPTZ` | `NULL` | Supports retention/deletion workflow |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | UTC |

#### `user_roles`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `user_id` | `UUID` | `FK -> users.id ON DELETE CASCADE, NOT NULL` | Indexed |
| `role` | `VARCHAR(32)` | `NOT NULL` | `0002` current: `CHECK (role IN ('creator', 'admin'))`. **Confirmed for `0003` (Phase 4.1.2, Not Yet Created):** `CHECK (role IN ('user', 'admin'))` where `'user'` is all normal accounts (including non-owner Meta App Admin/Developer/Tester accounts & public users) and `'admin'` is strictly the single Super Admin (`uq_user_roles_single_admin` `WHERE role = 'admin'` per `AD-015`); `brand` deferred Phase 11 |
| `assigned_at` | `TIMESTAMPTZ` | `NOT NULL` | `UNIQUE(user_id, role)` |

#### `user_sessions` *(Refresh Token Rotation & Revocation — `AD-009`)*
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `user_id` | `UUID` | `FK -> users.id ON DELETE CASCADE, NOT NULL` | Indexed (`ix_user_sessions_user_id`) |
| `token_family_id` | `UUID` | `NOT NULL` | Indexed (`ix_user_sessions_token_family_id`); groups rotated tokens from one login |
| `refresh_token_hash` | `VARCHAR(64)` | `UNIQUE, NOT NULL` | SHA-256 hex digest of opaque refresh token (**plaintext never stored**) |
| `replaced_by_session_id` | `UUID` | `FK -> user_sessions.id ON DELETE SET NULL, NULL` | Links rotated predecessor to successor session |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Indexed (`ix_user_sessions_expires_at`); absolute refresh TTL |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Non-null once rotated, logged out, or invalidated |
| `revoked_reason` | `VARCHAR(64)` | `NULL` | E.g., `rotated`, `logout`, `logout_all`, `reuse_detected`, `instagram_disconnected`, `meta_deauthorize`, `account_deleted` |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | UTC |

- **Rotation & Reuse Detection Rules (`AD-009`):**
  1. Each `POST /api/v1/auth/refresh` looks up `SHA-256(refresh_token)` and checks `revoked_at IS NULL` and `expires_at > NOW()`.
  2. On valid refresh: old row sets `revoked_at = NOW()`, `revoked_reason = 'rotated'`, and `replaced_by_session_id = new_session.id`; new row keeps the same `token_family_id`.
  3. **Reuse Detection:** If a token with `revoked_at IS NOT NULL` is re-presented, **all active sessions sharing its `token_family_id` are immediately revoked** (`revoked_reason = 'reuse_detected'`) and the request fails with `401`.
  4. Logout sets `revoked_at = NOW()`, `revoked_reason = 'logout'` (and clears HttpOnly cookies).

#### `social_accounts`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `owner_user_id` | `UUID` | `FK -> users.id ON DELETE CASCADE, NOT NULL` | Indexed |
| `platform` | `VARCHAR(32)` | `NOT NULL, DEFAULT 'instagram'` | — |
| `ig_user_id` | `VARCHAR(128)` | `NOT NULL` | Meta professional IG User ID |
| `username` | `VARCHAR(128)` | `NOT NULL` | — |
| `account_type` | `VARCHAR(32)` | `NULL` | `business` \| `creator` |
| `connection_status` | `VARCHAR(32)` | `NOT NULL` | `connected`, `expired`, `revoked`, `disconnected` |
| `granted_scopes` | `JSONB` | `NOT NULL, DEFAULT '[]'` | Exact scopes approved by user |
| `last_synced_at` | `TIMESTAMPTZ` | `NULL` | — |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | `UNIQUE(platform, ig_user_id)` (1:1 identity anchor ensuring returning IG logins never duplicate `users`) |

#### `oauth_tokens`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `social_account_id` | `UUID` | `FK -> social_accounts.id ON DELETE CASCADE, UNIQUE, NOT NULL` | 1:1 active token vault |
| `encrypted_access_token` | `BYTEA` / `TEXT` | `NOT NULL` | `Fernet` / `MultiFernet` encrypted at rest (`AC-IG-02`) |
| `encryption_key_version` | `VARCHAR(32)` | `NOT NULL, DEFAULT 'v1'` | Tracks active `OAUTH_TOKEN_ENCRYPTION_KEY` version for zero-downtime key rotation |
| `token_type` | `VARCHAR(32)` | `NOT NULL` | e.g., `bearer` |
| `expires_at` | `TIMESTAMPTZ` | `NULL` | Meta long-lived ~60 days |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Set on disconnect/revocation |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | — |

#### `data_deletion_requests` *(Non-PII Meta Deletion Status Tracking)*
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `confirmation_code` | `VARCHAR(64)` | `UNIQUE, NOT NULL` | Non-PII code returned to Meta `signed_request` and queried via `GET /api/v1/instagram/data-deletion/{confirmation_code}` |
| `ig_user_id_hash` | `VARCHAR(64)` | `NOT NULL` | Salted/keyed hash of `ig_user_id` for audit correlation without retaining PII after erasure |
| `status` | `VARCHAR(32)` | `NOT NULL` | `pending`, `completed`, `already_deleted` |
| `requested_at`, `completed_at` | `TIMESTAMPTZ` | `NOT NULL` / `NULL` | UTC lifecycle timestamps |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | UTC |

---

### 3.2 Data Governance & Ingestion

#### `data_sources`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `name` | `VARCHAR(160)` | `NOT NULL` | E.g., `Creator CSV Upload`, `Meta IG API`, `Onboarding Demo` |
| `source_type` | `VARCHAR(32)` | `NOT NULL` | Enum: `meta_api`, `user_upload`, `synthetic_demo` (plus future `public_dataset`, `paid_provider`) |
| `origin_url` | `TEXT` | `NULL` | Optional source reference |
| `license_reference` | `VARCHAR(255)` | `NOT NULL` | E.g., `meta_platform_terms`, `user_authorized_export`, `internal_demo` |
| `audit_status` | `VARCHAR(32)` | `NOT NULL` | `pending`, `verified`, `rejected` |
| `notes` | `TEXT` | `NULL` | — |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | — |

#### `data_import_jobs`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | — |
| `owner_user_id` | `UUID` | `FK -> users.id ON DELETE CASCADE, NOT NULL` | Indexed |
| `data_source_id` | `UUID` | `FK -> data_sources.id, NOT NULL` | — |
| `file_format` | `VARCHAR(16)` | `NOT NULL` | `csv`, `json`, `api_sync` |
| `s3_object_key` | `TEXT` | `NULL` | Private S3 key for user upload |
| `status` | `VARCHAR(24)` | `NOT NULL` | `queued`, `processing`, `completed`, `failed` |
| `rows_total`, `rows_accepted`, `rows_rejected` | `INTEGER` | `NOT NULL, DEFAULT 0` | — |
| `error_summary_json` | `JSONB` | `NULL` | Sanitized row/schema errors |
| `started_at`, `completed_at`, `created_at` | `TIMESTAMPTZ` | `NULL` / `NOT NULL` | — |

---

### 3.3 Profiles, Media & Insights (Strict Provenance Columns on All 5 Tables)

> **Shared Provenance Block:** `source_type VARCHAR(32) NOT NULL`, `source_id UUID FK -> data_sources.id NOT NULL`, `collected_at TIMESTAMPTZ NOT NULL`, `license_reference VARCHAR(255) NOT NULL`, `data_freshness VARCHAR(64) NOT NULL`.

#### `creator_profiles`
- `id (UUID PK)`, `owner_user_id (UUID FK -> users.id, NULLABLE only for shared synthetic_demo)`, `social_account_id (UUID FK -> social_accounts.id, NULL)`, `username (VARCHAR 128 NOT NULL)`, `display_name (VARCHAR 255 NULL)`, `bio (TEXT NULL)`, `followers_count (BIGINT NULL)`, `following_count (BIGINT NULL)`, `media_count (INTEGER NULL)`, `detected_niche (VARCHAR 128 NULL)`, `detected_category (VARCHAR 128 NULL)`, **+ Provenance Block**, `created_at`, `updated_at`.
- **Indexes:** `(owner_user_id, source_type)`, `(social_account_id)`.

#### `media`
- `id (UUID PK)`, `owner_user_id (UUID FK -> users.id, NULLABLE only for synthetic_demo)`, `creator_profile_id (UUID FK -> creator_profiles.id ON DELETE CASCADE, NOT NULL)`, `external_media_id (VARCHAR 128 NULL)`, `shortcode (VARCHAR 64 NULL)`, `media_type (VARCHAR 32 NOT NULL)` (`IMAGE`, `VIDEO`, `CAROUSEL_ALBUM`), `media_product_type (VARCHAR 32 NULL)` (`FEED`, `REELS`, `STORY`, `AD`), `caption (TEXT NULL)`, `hashtags (JSONB NOT NULL DEFAULT '[]')`, `permalink (TEXT NULL)`, `video_duration_seconds (NUMERIC(10,2) NULL)`, `published_at (TIMESTAMPTZ NOT NULL)`, **+ Provenance Block**, `created_at`, `updated_at`.
- **Indexes & Uniqueness:** Partial unique index `(owner_user_id, source_type, external_media_id) WHERE external_media_id IS NOT NULL`; index `(creator_profile_id, published_at DESC)`.

#### `media_insights`
- `id (UUID PK)`, `media_id (UUID FK -> media.id ON DELETE CASCADE, UNIQUE, NOT NULL)`, `owner_user_id (UUID FK -> users.id, NULLABLE only for synthetic_demo)`, `views (BIGINT NULL)`, `reach (BIGINT NULL)`, `likes (BIGINT NULL)`, `comments (BIGINT NULL)`, `shares (BIGINT NULL)`, `saves (BIGINT NULL)`, `total_interactions (BIGINT NULL)`, `engagement_rate_by_reach (NUMERIC(8,4) NULL)`, `save_rate (NUMERIC(8,4) NULL)`, `metric_source_notes (JSONB NULL)`, **+ Provenance Block**, `created_at`, `updated_at`.
- **Check Constraints:** All count fields `>= 0 OR IS NULL`.

#### `media_performance_history`
- `id (UUID PK)`, `media_id (UUID FK -> media.id ON DELETE CASCADE, NOT NULL)`, `owner_user_id (UUID FK -> users.id, NULLABLE only for synthetic_demo)`, `snapshot_date (DATE NOT NULL)`, `views`, `reach`, `likes`, `comments`, `shares`, `saves`, `total_interactions` (all `BIGINT NULL`), **+ Provenance Block**, `created_at`.
- **Uniqueness:** `UNIQUE(media_id, snapshot_date, source_type)`.

#### `audience_insights`
- `id (UUID PK)`, `social_account_id (UUID FK -> social_accounts.id ON DELETE CASCADE, NOT NULL)`, `owner_user_id (UUID FK -> users.id ON DELETE CASCADE, NOT NULL)`, `metric_name (VARCHAR 64 NOT NULL)`, `breakdown_type (VARCHAR 32 NOT NULL)`, `breakdown_json (JSONB NOT NULL DEFAULT '{}')`, `availability_status (VARCHAR 32 NOT NULL)` (`available`, `insufficient_followers`, `permission_missing`), `period (VARCHAR 32 NOT NULL)`, **+ Provenance Block**, `created_at`, `updated_at`.
- **Index:** `(social_account_id, metric_name, breakdown_type)`.

---

### 3.4 Intelligence, AI Outputs, Cost Telemetry & MCP Audit

#### `analysis_reports`
- `id (UUID PK)`, `owner_user_id (UUID FK -> users.id, NULLABLE only for synthetic_demo)`, `creator_profile_id (UUID FK -> creator_profiles.id ON DELETE CASCADE, NOT NULL)`, `source_scope (VARCHAR 32 NOT NULL)` (`meta_api`, `user_upload`, `synthetic_demo`), `profile_analysis_json (JSONB NOT NULL)`, `content_patterns_json (JSONB NOT NULL)`, `performance_summary_json (JSONB NOT NULL)`, `data_completeness_flags (JSONB NOT NULL)`, `generated_at (TIMESTAMPTZ NOT NULL)`, `created_at`.

#### `ai_recommendations`
- `id (UUID PK)`, `owner_user_id (UUID FK -> users.id ON DELETE CASCADE, NOT NULL)`, `analysis_report_id (UUID FK -> analysis_reports.id ON DELETE CASCADE, NOT NULL)`, `provider (VARCHAR 32 NOT NULL)`, `model_name (VARCHAR 64 NOT NULL)`, `content_gaps_json (JSONB NOT NULL)`, `recommendations_json (JSONB NOT NULL)`, `weekly_plan_json (JSONB NOT NULL)`, `status (VARCHAR 24) NOT NULL`, `created_at`.

#### `content_ideas`
- `id (UUID PK)`, `owner_user_id (UUID FK -> users.id ON DELETE CASCADE, NOT NULL)`, `analysis_report_id (UUID FK -> analysis_reports.id ON DELETE SET NULL, NULL)`, `topic_prompt (TEXT NOT NULL)`, `idea_title (VARCHAR 255 NOT NULL)`, `hook_text (TEXT NOT NULL)`, `script_text (TEXT NOT NULL)`, `caption_text (TEXT NOT NULL)`, `hashtags (JSONB NOT NULL DEFAULT '[]')`, `cta_text (TEXT NOT NULL)`, `voiceover_instructions (TEXT NOT NULL)`, `format_suggestion (VARCHAR 128 NOT NULL)`, `provider (VARCHAR 32 NOT NULL)`, `model_name (VARCHAR 64 NOT NULL)`, `created_at`, `updated_at`.

#### `ai_usage_logs` *(Supports `FR-AI-04` Cost/Latency Tracking across Providers)*
- `id (UUID PK)`, `owner_user_id (UUID FK -> users.id ON DELETE SET NULL, NULL)`, `feature_name (VARCHAR 64 NOT NULL)` (`growth_strategy`, `reel_studio`, `profile_intel`), `provider (VARCHAR 32 NOT NULL)`, `model_name (VARCHAR 64 NOT NULL)`, `input_tokens (INTEGER NOT NULL DEFAULT 0)`, `output_tokens (INTEGER NOT NULL DEFAULT 0)`, `estimated_cost_usd (NUMERIC(10,6) NOT NULL DEFAULT 0)`, `latency_ms (INTEGER NOT NULL)`, `status (VARCHAR 24) NOT NULL` (`success`, `fallback_success`, `failed`), `error_code (VARCHAR 64 NULL)`, `created_at (TIMESTAMPTZ NOT NULL)`.

#### `mcp_audit_logs` *(Phase 9)*
- `id (UUID PK)`, `owner_user_id (UUID FK -> users.id ON DELETE SET NULL, NULL)`, `tool_name (VARCHAR 64 NOT NULL)`, `client_identifier (VARCHAR 128 NULL)`, `request_status (VARCHAR 24 NOT NULL)` (`allowed`, `denied`, `error`), `latency_ms (INTEGER NOT NULL)`, `error_code (VARCHAR 64 NULL)`, `invoked_at (TIMESTAMPTZ NOT NULL)`.

---

## 4. Deferred Tables (`BP-S14` — Not Created in MVP Migrations)

- `video_analysis` — Deferred with FFmpeg/Whisper (`PD-004`).
- `content_calendar` — Deferred to Phase 11 (`PD-001`).
- `model_registry`, `model_predictions` — Deferred to Phase 10 ML Integration (`PD-008`).
