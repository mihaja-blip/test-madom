"""Base schemas for API responses."""

from datetime import datetime
from typing import Any, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BaseSchema(BaseModel):
    """Base schema with common configuration."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        use_enum_values=True,
        json_encoders={
            datetime: lambda v: v.isoformat(),
            UUID: lambda v: str(v),
        },
    )


class TimestampSchema(BaseSchema):
    """Schema with timestamp fields."""

    created_at: datetime
    updated_at: datetime


class IDSchema(BaseSchema):
    """Schema with ID field."""

    id: UUID


class BaseResponse(BaseSchema):
    """Base API response schema."""

    success: bool = True
    message: str | None = None


class StatusResponse(BaseResponse):
    """Simple status response."""

    status: str


class ErrorResponse(BaseSchema):
    """Error response schema."""

    success: bool = False
    error: str
    error_code: str | None = None
    details: dict[str, Any] | None = None


DataT = TypeVar("DataT")


class PaginatedResponse(BaseSchema, Generic[DataT]):
    """Paginated response schema."""

    items: list[DataT]
    total: int
    page: int
    page_size: int
    pages: int

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def has_prev(self) -> bool:
        return self.page > 1


class PaginationParams(BaseSchema):
    """Pagination query parameters."""

    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class SortParams(BaseSchema):
    """Sorting query parameters."""

    sort_by: str | None = Field(default=None, description="Field to sort by")
    sort_order: str = Field(default="asc", pattern="^(asc|desc)$", description="Sort order")


class FilterParams(BaseSchema):
    """Base filter parameters."""

    search: str | None = Field(default=None, description="Search query")


class BulkOperationResponse(BaseResponse):
    """Response for bulk operations."""

    processed: int
    succeeded: int
    failed: int
    errors: list[dict[str, Any]] | None = None
