"""
Health check service.

Business logic for determining application health lives here,
separate from the route (transport layer). This keeps routes/
thin and makes the logic independently testable and reusable
(e.g. later reused by a Kubernetes readiness probe route).
"""

from app.config.settings import get_settings
from app.schemas.health_schema import HealthData

settings = get_settings()


class HealthService:
    """Encapsulates logic for reporting application health."""

    @staticmethod
    def get_health_status() -> HealthData:
        """
        Returns the current health status of the application.

        Phase 1 only reports static application info since there
        are no external dependencies (DB, cache, etc.) to check yet.
        Future phases will extend this to verify DB/Redis/WhatsApp
        connectivity as well.
        """
        return HealthData(
            status="healthy",
            app_name=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
        )
