"""API models for REST endpoints."""

from pydantic import BaseModel, Field


class ReconcileRequest(BaseModel):
    """Request for reconciliation."""

    strategy: str = Field(default="strict", description="Matching strategy: strict or fuzzy")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str


class PaginatedMismatchesResponse(BaseModel):
    """Paginated mismatches response."""

    total: int
    page: int
    page_size: int
    items: list[dict]
