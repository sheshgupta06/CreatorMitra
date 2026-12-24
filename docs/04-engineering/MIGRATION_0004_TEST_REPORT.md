# CreatorMitra — Migration 0004 Verification Report

- **Migration Revision:** `0004_restore_platform_auth`
- **Down Revision:** `0003_instagram_auth_foundation`
- **Environment Tested:** Isolated Ephemeral Local PostgreSQL `18.4` (`127.0.0.1:55442`, database `creatormitra_test`)
- **Live Supabase Status:** UNTOUCHED (no DDL, DML, or Alembic command executed against Supabase)

---

## 1. Schema, Upgrade & Rollback Verification

Executed via [test_database_integration.py](../../backend/tests/test_database_integration.py) (`test_postgres_connectivity_and_migrations_up_down_roundtrip`):

| Test Case | Outcome | Observed Behavior |
| :--- | :--- | :--- |
| `0004` Head Table Inspection | PASS | Confirmed presence of `alembic_version`, `users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`, `social_accounts`, `oauth_tokens`, `data_deletion_requests`, and `user_verification_tokens`. |
| `0004 -> 0003 -> 0004` Roundtrip | PASS | Alembic downgrade to `0003_instagram_auth_foundation` and re-upgrade to `head` succeeded cleanly on empty `users`. |
| `0004 -> 0001 -> 0004` Full Chain Roundtrip | PASS | Full downgrade through `0002` to `0001_foundation_baseline` and re-upgrade to `head` succeeded cleanly. |
| `alembic check` Model-to-Schema Parity | PASS | Returned exit code `0` confirming exact SQLAlchemy ORM parity with Migration `0004` DDL. |
| Populated-Table Downgrade Fail-Closed Guard | PASS | Attempting `alembic downgrade 0003_instagram_auth_foundation` with an `email` user row present aborted with exit code `1` and `RaiseError: ROLLBACK_BLOCKED: cannot drop email/google credentials from users.` |

---

## 2. Database Constraint & Foreign Key Verification

Executed via `test_model_constraints_and_foreign_key_behaviors` in [test_database_integration.py](../../backend/tests/test_database_integration.py):

| Constraint / Behavior | Outcome | Verified Assertion |
| :--- | :--- | :--- |
| Case-Insensitive Email Uniqueness (`uq_users_email_lower`) | PASS | Inserting uppercase duplicate email raised `IntegrityError`. |
| Allowed `auth_provider` (`IN ('email', 'google')`) | PASS | Inserting `auth_provider="instagram"` raised `IntegrityError`. |
| Credential Anchor (`ck_users_valid_credential_anchor`) | PASS | Inserting `email` user without `password_hash` or `google_sub` raised `IntegrityError`. |
| Allowed Platform Roles (`IN ('creator', 'brand', 'admin')`) | PASS | Inserting legacy `role="user"` raised `IntegrityError`. |
| Single Super Admin (`uq_user_roles_single_admin`) | PASS | Inserting a second `'admin'` role row raised `IntegrityError`. |
| Social Account Uniqueness (`(platform, ig_user_id)`) | PASS | Duplicate `(platform, ig_user_id)` across tenants raised `IntegrityError`. |
| Provenance Deletion Guard (`ON DELETE RESTRICT`) | PASS | Deleting referenced `DataSource` raised `IntegrityError`. |
| User Cascade (`ON DELETE CASCADE`) | PASS | Deleting `User` cascaded removal of `user_roles`, `user_verification_tokens`, `social_accounts`, `oauth_tokens`, and `data_import_jobs`. |

---

## 3. Role & SECURITY DEFINER Helper Verification

Executed via [test_rls_and_runtime_role.py](../../backend/tests/test_rls_and_runtime_role.py):

- `creatormitra_app` verified `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOBYPASSRLS`, zero `alembic_version` read access, zero DDL access, and zero direct table access to `public.user_verification_tokens`.
- Verified `public.register_email_user`, `public.authenticate_or_provision_google_user`, `public.rotate_refresh_session_by_hash` (`'creator'` fallback + reuse detection), and `public.handle_meta_deauthorize` (revoking `social_accounts` + `oauth_tokens` while leaving platform `user_sessions` active).
