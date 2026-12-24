"""Controlled server-side CLI to bootstrap the single CreatorMitra Super Admin."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.exceptions import AppException  # noqa: E402
from app.core.logging import get_logger  # noqa: E402
from app.database.session import create_engine_from_settings  # noqa: E402
from app.modules.auth.password_service import PasswordService  # noqa: E402
from app.modules.auth.schemas import normalize_and_validate_email  # noqa: E402

logger = get_logger(__name__)


async def bootstrap_super_admin_with_engine(
    *,
    engine: AsyncEngine,
    email: str,
    password: str,
    display_name: str | None = "CreatorMitra Super Admin",
    password_service: PasswordService | None = None,
) -> uuid.UUID:
    """Provision the sole Super Admin via privileged migration-owner connection."""
    normalized_email = normalize_and_validate_email(email)
    pw_service = password_service or PasswordService()
    pw_service.validate_password_policy(password, email=normalized_email)
    password_hash = pw_service.hash_password(password)
    cleaned_display = display_name.strip() if display_name and display_name.strip() else None

    async with AsyncSession(engine, expire_on_commit=False) as session:
        async with session.begin():
            # Serialize concurrent bootstrap invocations and enforce single-admin policy.
            admin_count = int(
                (
                    await session.execute(
                        text("SELECT COUNT(*) FROM public.user_roles WHERE role = 'admin'")
                    )
                ).scalar_one()
            )
            if admin_count > 0:
                raise AppException(
                    code="ADMIN_ALREADY_EXISTS",
                    message="Single Super Admin already exists. Additional admins are prohibited.",
                    status_code=409,
                )

            existing_user = (
                await session.execute(
                    text("SELECT id FROM public.users WHERE lower(email) = :email LIMIT 1"),
                    {"email": normalized_email},
                )
            ).one_or_none()
            if existing_user is not None:
                raise AppException(
                    code="ADMIN_EMAIL_CONFLICT",
                    message="An account with that email already exists.",
                    status_code=409,
                )

            user_id = uuid.uuid4()
            now = datetime.now(UTC)
            try:
                await session.execute(
                    text(
                        """
                        INSERT INTO public.users (
                            id, email, password_hash, auth_provider, google_sub,
                            is_email_verified, email_verified_at, display_name,
                            is_active, deleted_at, created_at, updated_at
                        )
                        VALUES (
                            :id, :email, :password_hash, 'email', NULL,
                            TRUE, :now, :display_name,
                            TRUE, NULL, :now, :now
                        )
                        """
                    ),
                    {
                        "id": user_id,
                        "email": normalized_email,
                        "password_hash": password_hash,
                        "now": now,
                        "display_name": cleaned_display,
                    },
                )
                await session.execute(
                    text(
                        """
                        INSERT INTO public.user_roles (id, user_id, role, assigned_at)
                        VALUES (:role_id, :user_id, 'admin', :now)
                        """
                    ),
                    {"role_id": uuid.uuid4(), "user_id": user_id, "now": now},
                )
            except IntegrityError as exc:
                raise AppException(
                    code="ADMIN_BOOTSTRAP_CONFLICT",
                    message="Super Admin bootstrap conflicted with existing database constraints.",
                    status_code=409,
                ) from exc

    logger.info("super_admin_bootstrapped", user_id=str(user_id))
    return user_id


async def _run_cli(args: argparse.Namespace, settings: Settings) -> int:
    password = args.password
    if not password:
        password = getpass.getpass("Super Admin password (min 10 chars): ")
        confirm = getpass.getpass("Confirm Super Admin password: ")
        if password != confirm:
            print("ERROR: Passwords do not match.", file=sys.stderr)
            return 2

    migration_settings = settings.model_copy(
        update={"database_url": settings.effective_migrations_url}
    )
    engine = create_engine_from_settings(migration_settings)
    try:
        user_id = await bootstrap_super_admin_with_engine(
            engine=engine,
            email=args.email,
            password=password,
            display_name=args.display_name,
        )
        print(f"OK: Single Super Admin provisioned (user_id={user_id}).")
        return 0
    except (AppException, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for provisioning CreatorMitra's sole Super Admin."""
    parser = argparse.ArgumentParser(
        description="Bootstrap CreatorMitra's single Super Admin account cleanly."
    )
    parser.add_argument("--email", required=True, help="Super Admin login email address.")
    parser.add_argument(
        "--password",
        default=None,
        help="Super Admin password (omit to enter interactively via prompt).",
    )
    parser.add_argument(
        "--display-name",
        default="CreatorMitra Super Admin",
        help="Optional display name.",
    )
    parsed = parser.parse_args(argv)
    settings = get_settings()
    return asyncio.run(_run_cli(parsed, settings))


if __name__ == "__main__":
    raise SystemExit(main())
