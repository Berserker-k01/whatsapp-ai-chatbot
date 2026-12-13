"""
Application-wide logging configuration.

Uses Python's built-in `logging` module (per the specified tech stack)
configured once at startup, so every module can simply call
`logging.getLogger(__name__)` and get consistent formatting.
"""

import logging
import sys

from app.config.settings import get_settings

settings = get_settings()


def configure_logging() -> None:
    """
    Configures the root logger with a consistent format and the
    log level from application settings.

    Called once from main.py during application startup.
    """
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Stream logs to stdout -- container-friendly, works well with
    # Docker/Kubernetes log collectors in later phases.
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Avoid duplicate handlers if configure_logging() is called
    # more than once (e.g. during tests or reloads).
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)

    # Quiet down noisy third-party loggers so our own logs stay readable.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
