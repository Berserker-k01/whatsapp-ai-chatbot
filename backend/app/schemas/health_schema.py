"""
Schema for the /health endpoint payload.
"""

from pydantic import BaseModel, Field


class HealthData(BaseModel):
    """Represents the current health status of the application."""

    status: str = Field(description="Overall health status, e.g. 'healthy'.")
    app_name: str = Field(description="Name of the application.")
    version: str = Field(description="Current application version.")
    environment: str = Field(description="Current running environment (development/production).")
