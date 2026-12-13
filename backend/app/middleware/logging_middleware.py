"""
Request logging middleware.

Logs every incoming request and its outcome (status code, duration).
This is essential for production debugging -- without it, there is
no record of what requests hit the server or how long they took.
"""

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("app.request")


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Wraps every request/response cycle with structured log lines,
    including method, path, status code, and processing time.
    """

    async def dispatch(self, request: Request, call_next):
        start_time = time.perf_counter()

        response = await call_next(request)

        duration_ms = (time.perf_counter() - start_time) * 1000

        logger.info(
            "%s %s -> %s (%.2fms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )

        return response
