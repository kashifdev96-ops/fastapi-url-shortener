"""Pydantic request/response schemas for the public API."""

from __future__ import annotations

from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field


class ShortenRequest(BaseModel):
    """Request body for creating a short link."""

    url: AnyHttpUrl = Field(
        ...,
        description="The absolute http/https URL to shorten.",
        examples=["https://example.com/some/very/long/path?with=query"],
    )


class ShortenResponse(BaseModel):
    """Response returned after successfully creating a short link."""

    code: str = Field(..., description="The generated base62 short code.")
    short_url: str = Field(..., description="The fully-qualified short URL.")
    target_url: str = Field(..., description="The original destination URL.")


class StatsResponse(BaseModel):
    """Statistics for an existing short link."""

    model_config = ConfigDict(from_attributes=True)

    code: str = Field(..., description="The base62 short code.")
    target_url: str = Field(..., description="The original destination URL.")
    hits: int = Field(..., description="Number of times the link has been resolved.")
    created_at: datetime = Field(..., description="UTC creation timestamp.")


class HealthResponse(BaseModel):
    """Liveness probe response."""

    status: str = Field(default="ok", description="Service health status.")
