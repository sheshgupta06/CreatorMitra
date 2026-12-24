"""Alembic async environment configuration preferring DIRECT_DATABASE_URL over DATABASE_URL.

Note for Supabase Direct Connection:
- ``db.<project-ref>.supabase.co:5432`` is IPv6-native.
- On IPv4-only CI or local hosts without IPv6 (or without Supabase IPv4 add-on),
  safely point ``DIRECT_DATABASE_URL`` to Supabase **Session Pooler** (``:5432``).
  Never point ``DIRECT_DATABASE_URL`` to Transaction Pooler (``:6543``).
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import get_settings
from app.database.base import Base
from app.database.session import build_sqlalchemy_engine_options
from app.models import core as _models_core  # noqa: F401
from app.modules.analytics import models as _models_analytics  # noqa: F401
from app.modules.audience import models as _models_audience  # noqa: F401
from app.modules.content_calendar import models as _models_content_calendar  # noqa: F401
from app.modules.creators import models as _models_creators  # noqa: F401
from app.modules.discovery import models as _models_discovery  # noqa: F401
from app.modules.growth_strategy import models as _models_growth_strategy  # noqa: F401
from app.modules.media import models as _models_media  # noqa: F401
from app.modules.reel_studio import models as _models_reel_studio  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    """Resolve clean migration URL preferring DIRECT_DATABASE_URL from Pydantic settings."""
    cfg = get_settings()
    clean_url, _ = build_sqlalchemy_engine_options(
        cfg,
        cfg.effective_migrations_url,
        force_null_pool=True,
    )
    return clean_url


def run_migrations_offline() -> None:
    """Run migrations in offline mode."""
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Execute migrations within synchronous Alembic connection wrapper."""
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create async engine and execute migrations with NullPool and explicit SSL support."""
    cfg = get_settings()
    clean_url, engine_options = build_sqlalchemy_engine_options(
        cfg,
        cfg.effective_migrations_url,
        force_null_pool=True,
    )
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = clean_url
    connect_kwargs: dict[str, object] = {"poolclass": engine_options["poolclass"]}
    if "connect_args" in engine_options:
        connect_kwargs["connect_args"] = engine_options["connect_args"]
    connectable = async_engine_from_config(
        section,
        prefix="sqlalchemy.",
        **connect_kwargs,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in online async mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
