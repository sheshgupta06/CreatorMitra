"""Authenticated API v1 router for MCP Integration status, tools, and health tests."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.redis_client import ping_redis
from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.database.session import check_database_health
from app.modules.mcp_integration.schemas import (
    MCPStatusResponse,
    MCPTestConnectionResponse,
    MCPToolItem,
    MCPToolsListResponse,
)

router = APIRouter(prefix="/mcp", tags=["mcp-integration"])

_REGISTERED_MCP_TOOLS: tuple[MCPToolItem, ...] = (
    MCPToolItem(
        name="get_creator_profile",
        description=(
            "Fetch public Instagram profile details and saved metadata "
            "for the authenticated user."
        ),
        category="profile",
        availability="ready",
        input_schema={
            "type": "object",
            "properties": {
                "creator_id": {"type": "string", "format": "uuid"},
                "source_type": {"type": "string"},
            },
        },
    ),
    MCPToolItem(
        name="analyze_content",
        description=(
            "Analyze a synced post or Reel caption, hashtags, "
            "and available engagement signals."
        ),
        category="content",
        availability="ready",
        input_schema={
            "type": "object",
            "properties": {
                "media_id": {"type": "string", "format": "uuid"},
                "caption": {"type": "string"},
                "url": {"type": "string"},
            },
        },
    ),
    MCPToolItem(
        name="get_performance_metrics",
        description="Retrieve stored time-series reach, likes, comments, and views snapshots.",
        category="analytics",
        availability="ready",
        input_schema={
            "type": "object",
            "properties": {
                "creator_id": {"type": "string", "format": "uuid"},
                "start_date": {"type": "string", "format": "date"},
                "end_date": {"type": "string", "format": "date"},
            },
            "required": ["creator_id"],
        },
    ),
    MCPToolItem(
        name="audience_insights",
        description=(
            "Retrieve available audience engagement patterns "
            "and explicit public-data limitations."
        ),
        category="audience",
        availability="ready",
        input_schema={
            "type": "object",
            "properties": {
                "creator_id": {"type": "string", "format": "uuid"},
            },
            "required": ["creator_id"],
        },
    ),
    MCPToolItem(
        name="generate_growth_strategy",
        description="Generate an evidence-backed AI growth strategy and 7/30-day action plan.",
        category="strategy",
        availability="ready",
        input_schema={
            "type": "object",
            "properties": {
                "creator_id": {"type": "string", "format": "uuid"},
                "focus_goal": {"type": "string"},
            },
        },
    ),
    MCPToolItem(
        name="generate_reel_ideas",
        description="Create niche-specific Reel ideas, hooks, scripts, captions, and hashtags.",
        category="reel_studio",
        availability="ready",
        input_schema={
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "target_audience": {"type": "string"},
                "count": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["topic"],
        },
    ),
    MCPToolItem(
        name="list_available_tools",
        description="List all implemented CreatorMitra MCP tools and their input schemas.",
        category="system",
        availability="system",
        input_schema={"type": "object", "properties": {}},
    ),
)


async def _probe_dependencies(settings: Settings) -> tuple[bool, bool]:
    db_ok = False
    try:
        db_ok = await check_database_health()
    except Exception:
        db_ok = False

    redis_ok = False
    try:
        redis_ok = await ping_redis(settings.redis_url)
    except Exception:
        redis_ok = False

    return db_ok, redis_ok


@router.get(
    "/status",
    response_model=MCPStatusResponse,
    summary="Retrieve real MCP server health and metadata",
)
async def get_mcp_status(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> MCPStatusResponse:
    _principal, _db = auth_ctx
    db_ok, redis_ok = await _probe_dependencies(settings)
    is_healthy = db_ok and redis_ok
    return MCPStatusResponse(
        server_name="CreatorMitra MCP",
        status="healthy" if is_healthy else "degraded",
        protocol_version="2025-03-26",
        transport="Streamable HTTP (FastAPI /api/v1/mcp)",
        last_checked_at=datetime.now(UTC),
        database_status="ok" if db_ok else "unavailable",
        redis_status="ok" if redis_ok else "unavailable",
        registered_tools_count=len(_REGISTERED_MCP_TOOLS),
        endpoint_url="/api/v1/mcp",
    )


@router.get(
    "/tools",
    response_model=MCPToolsListResponse,
    summary="List implemented and registered MCP tools",
)
async def list_mcp_tools(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> MCPToolsListResponse:
    _principal, _db = auth_ctx
    return MCPToolsListResponse(
        items=list(_REGISTERED_MCP_TOOLS),
        total=len(_REGISTERED_MCP_TOOLS),
    )


@router.post(
    "/test-connection",
    response_model=MCPTestConnectionResponse,
    summary="Run an actual MCP dependency and tool-registry health test",
)
async def test_mcp_connection(
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> MCPTestConnectionResponse:
    _principal, _db = auth_ctx
    started = time.perf_counter()
    db_ok, redis_ok = await _probe_dependencies(settings)
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    is_healthy = db_ok and redis_ok
    return MCPTestConnectionResponse(
        success=is_healthy,
        status="healthy" if is_healthy else "degraded",
        latency_ms=latency_ms,
        checked_at=datetime.now(UTC),
        checks={
            "database": "ok" if db_ok else "unavailable",
            "redis": "ok" if redis_ok else "unavailable",
            "tool_registry": f"ok ({len(_REGISTERED_MCP_TOOLS)} tools)",
        },
        message=(
            "MCP dependencies and tool registry responded normally."
            if is_healthy
            else "One or more backing dependencies (database or Redis) are currently unavailable."
        ),
    )
