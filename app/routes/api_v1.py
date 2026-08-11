"""
API v1 router aggregator.

Combines all individual route modules under a single versioned
router. main.py only needs to include this one router -- adding
a new route module later means registering it here, not in main.py.
This is what gives us clean API versioning (/api/v1/...).
"""

from fastapi import APIRouter

from app.auth.routes import router as auth_router
from app.routes.analytics_routes import router as analytics_router
from app.routes.conversation_routes import router as conversation_router
from app.routes.health_routes import router as health_router
from app.routes.message_routes import router as message_router
from app.routes.settings_routes import router as settings_router
from app.routes.user_routes import router as user_router

api_v1_router = APIRouter()

api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(user_router)
api_v1_router.include_router(conversation_router)
api_v1_router.include_router(message_router)
api_v1_router.include_router(settings_router)
api_v1_router.include_router(analytics_router)
