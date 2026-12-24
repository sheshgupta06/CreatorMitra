"""Shared Pytest fixtures for backend foundation tests."""

from collections.abc import AsyncGenerator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


def build_isolated_settings(**overrides: Any) -> Settings:
    """Create a validated Settings instance without reading workspace .env files."""
    # Pydantic's dataclass_transform omits BaseSettings._env_file from synthesized __init__ stubs.
    return Settings(_env_file=None, **overrides)  # type: ignore[call-arg]


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated test settings independent of local .env and external network calls."""
    return build_isolated_settings(
        app_env="test",
        app_debug=False,
        log_level="WARNING",
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/15",
        cors_origins="http://localhost:3000",
    )


@pytest.fixture
async def client(test_settings: Settings) -> AsyncGenerator[AsyncClient, None]:
    """Yield an AsyncClient wired to the FastAPI app factory."""
    app = create_app(settings_override=test_settings)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
