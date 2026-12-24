"""Pydantic schemas for MCP Integration endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class MCPToolItem(BaseModel):
    """Registered MCP tool metadata."""

    name: str
    description: str
    category: str
    availability: Literal["ready", "system", "planned"]
    input_schema: dict[str, Any]


class MCPStatusResponse(BaseModel):
    """Actual MCP server readiness and metadata (no fabricated uptime/counts)."""

    server_name: str
    status: Literal["healthy", "degraded"]
    protocol_version: str
    transport: str
    last_checked_at: datetime
    database_status: Literal["ok", "unavailable"]
    redis_status: Literal["ok", "unavailable"]
    registered_tools_count: int
    endpoint_url: str


class MCPToolsListResponse(BaseModel):
    """List of implemented and registered MCP tools."""

    items: list[MCPToolItem]
    total: int


class MCPTestConnectionResponse(BaseModel):
    """Result of an actual MCP connection & dependency readiness probe."""

    success: bool
    status: Literal["healthy", "degraded"]
    latency_ms: float
    checked_at: datetime
    checks: dict[str, str]
    message: str
