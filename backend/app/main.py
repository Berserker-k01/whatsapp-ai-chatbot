"""
Application entry point.

Creates and configures the FastAPI application instance: settings,
logging, middleware, CORS, exception handlers, routers, and
startup/shutdown lifecycle events. This file stays intentionally
thin -- it wires components together but contains no business logic.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.core.logging_config import configure_logging
from app.middleware.error_handler_middleware import register_exception_handlers
from app.middleware.logging_middleware import LoggingMiddleware
from app.routes.api_v1 import api_v1_router
from app.routes.root_routes import router as root_router
from app.services.bootstrap import ensure_super_admin
from app.services.marketing_service import CampaignRunner
from app.services.subscription_service import SubscriptionRunner
from app.payments.webhook import router as tchin_webhook_router
from app.whatsapp.evolution_webhook import router as evolution_webhook_router
from app.whatsapp.webhook import router as whatsapp_webhook_router

settings = get_settings()

# Logging must be configured before anything else logs a message.
configure_logging()
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages application startup and shutdown events.

    Code before `yield` runs on startup; code after `yield` runs
    on shutdown. Currently just logs -- future phases will open/close
    DB connection pools, Redis clients, etc. here.
    """
    logger.info("Starting up %s (env=%s, version=%s)", settings.app_name, settings.app_env, settings.app_version)
    await ensure_super_admin()
    CampaignRunner.start()
    SubscriptionRunner.start()
    yield
    await SubscriptionRunner.stop()
    await CampaignRunner.stop()
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    """
    Application factory.

    Building the app inside a function (rather than at module import
    time) makes it easy to create fresh app instances for testing.
    """
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )

    # ---- CORS ----
    # Restricts which frontend origins may call this API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ---- Request logging ----
    app.add_middleware(LoggingMiddleware)

    # ---- Global exception handlers ----
    register_exception_handlers(app)

    # ---- Routers ----
    # Root endpoint stays unversioned.
    app.include_router(root_router)
    # WhatsApp webhook stays at a fixed, unversioned URL -- this is
    # what gets configured once in the Meta App Dashboard and should
    # never change even if /api/v1 becomes /api/v2 later.
    app.include_router(whatsapp_webhook_router)
    # Numbers linked by QR code (Evolution API) post their events here.
    app.include_router(evolution_webhook_router)
    app.include_router(tchin_webhook_router)
    # All API resources are versioned under /api/v1.
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
