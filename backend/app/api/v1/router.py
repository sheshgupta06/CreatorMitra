"""Root API v1 router aggregating domain routers."""

from fastapi import APIRouter

from app.api.v1 import auth, health, ingestion
from app.modules.analytics.router import router as analytics_router
from app.modules.audience.router import router as audience_router
from app.modules.content_calendar.router import router as content_calendar_router
from app.modules.creators.router import router as creators_router
from app.modules.discovery.router import router as discovery_router
from app.modules.growth_strategy.router import router as growth_strategy_router
from app.modules.hikerapi.router import router as hikerapi_router
from app.modules.instagram.router import router as instagram_router
from app.modules.intelligence.router import router as intelligence_router
from app.modules.mcp_integration.router import router as mcp_router
from app.modules.media.router import router as media_router
from app.modules.reel_studio.router import router as reel_studio_router

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(ingestion.router)
api_v1_router.include_router(creators_router)
api_v1_router.include_router(media_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(audience_router)
api_v1_router.include_router(intelligence_router)
api_v1_router.include_router(instagram_router)
api_v1_router.include_router(growth_strategy_router)
api_v1_router.include_router(reel_studio_router)
api_v1_router.include_router(hikerapi_router)
api_v1_router.include_router(content_calendar_router)
api_v1_router.include_router(discovery_router)
api_v1_router.include_router(mcp_router)
