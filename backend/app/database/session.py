"""Async SQLAlchemy engine, session factory, and connectivity check."""

import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import Settings, get_settings, parse_database_url


def is_transaction_pooler(settings: Settings, raw_url: str) -> bool:
    """Detect whether runtime configuration targets Supabase Transaction Pooler (:6543)."""
    parsed = parse_database_url(raw_url)
    return settings.database_use_transaction_pooler or parsed.port == 6543


def build_asyncpg_connect_args(settings: Settings, raw_url: str) -> dict[str, Any]:
    """Build driver-safe asyncpg connect_args for SSL and optional Transaction Pooler mode."""
    parsed = parse_database_url(raw_url)
    if parsed.scheme != "postgresql+asyncpg":
        return {}

    connect_args: dict[str, Any] = {}
    if settings.ssl_required_for(raw_url):
        connect_args["ssl"] = "require"

    if is_transaction_pooler(settings, raw_url):
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_cache_size"] = 0

    return connect_args


def build_sqlalchemy_engine_options(
    settings: Settings,
    raw_url: str | None = None,
    *,
    force_null_pool: bool = False,
) -> tuple[str, dict[str, Any]]:
    """Return normalized DSN and engine kwargs for Session Pooler, Direct, or local DB."""
    target_url = raw_url or settings.database_url
    parsed = parse_database_url(target_url)
    kwargs: dict[str, Any] = {
        "echo": settings.database_echo,
        "pool_pre_ping": True,
    }

    if parsed.scheme == "postgresql+asyncpg":
        connect_args = build_asyncpg_connect_args(settings, target_url)
        if connect_args:
            kwargs["connect_args"] = connect_args

        if force_null_pool or is_transaction_pooler(settings, target_url):
            kwargs["poolclass"] = NullPool
        else:
            kwargs["pool_size"] = settings.database_pool_size
            kwargs["max_overflow"] = settings.database_max_overflow
            kwargs["pool_recycle"] = settings.database_pool_recycle

    return parsed.url, kwargs


def create_engine_from_settings(settings: Settings | None = None) -> AsyncEngine:
    """Create configured async SQLAlchemy engine."""
    cfg = settings or get_settings()
    clean_url, kwargs = build_sqlalchemy_engine_options(cfg)
    return create_async_engine(clean_url, **kwargs)


engine: AsyncEngine = create_engine_from_settings()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def set_tenant_context(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Bind transaction-local PostgreSQL tenant ID (`is_local = true`) for RLS enforcement."""
    await db.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": str(user_id)},
    )


async def set_deletion_code_context(db: AsyncSession, confirmation_code: str) -> None:
    """Bind transaction-local deletion confirmation code for non-PII status lookup RLS."""
    await db.execute(
        text("SELECT set_config('app.deletion_confirmation_code', :code, true)"),
        {"code": confirmation_code},
    )


@asynccontextmanager
async def open_tenant_transaction(
    session_factory: async_sessionmaker[AsyncSession],
    user_id: uuid.UUID,
) -> AsyncGenerator[AsyncSession, None]:
    """Open an explicit DB transaction bound strictly to `user_id` via `set_config(..., true)`."""
    async with session_factory() as session:
        async with session.begin():
            await set_tenant_context(session, user_id)
            yield session


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session per request."""
    async with AsyncSessionLocal() as session:
        yield session


async def check_database_health(db_engine: AsyncEngine | None = None) -> bool:
    """Execute lightweight connectivity probe against configured database."""
    target_engine = db_engine or engine
    async with target_engine.connect() as conn:
        result = await conn.execute(text("SELECT 1"))
        return result.scalar() == 1
