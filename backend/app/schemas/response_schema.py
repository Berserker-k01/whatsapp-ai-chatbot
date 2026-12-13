"""
Generic response schemas.

Every endpoint in this API returns responses shaped like these
models, so API consumers can rely on one consistent envelope
(success flag, message, data, and -- on errors -- details) instead
of each route inventing its own response shape.
"""

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, Field

DataT = TypeVar("DataT")


class SuccessResponse(BaseModel, Generic[DataT]):
    """Standard envelope for successful responses."""

    success: bool = Field(default=True, description="Indicates the request succeeded.")
    message: str = Field(description="Human-readable summary of the result.")
    data: Optional[DataT] = Field(default=None, description="The actual response payload.")


class ErrorResponse(BaseModel):
    """Standard envelope for error responses."""

    success: bool = Field(default=False, description="Indicates the request failed.")
    message: str = Field(description="Human-readable error summary.")
    details: Optional[Any] = Field(default=None, description="Optional extra error context.")
