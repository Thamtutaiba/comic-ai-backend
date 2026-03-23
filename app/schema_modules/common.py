"""Common schemas used across the application."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class PaginatedRequest(BaseModel):
    """Request with pagination parameters."""
    page: int = Field(default=1, ge=1, description="Page number (1-based)")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")
    sort_by: Optional[str] = Field(default=None, description="Field to sort by")
    sort_order: Optional[str] = Field(default="desc", pattern="^(asc|desc)$", description="Sort order")


class BulkOperationRequest(BaseModel):
    """Request for bulk operations."""
    ids: List[str] = Field(..., min_items=1, description="List of IDs to operate on")
    operation: str = Field(..., description="Operation to perform")
    options: Dict[str, Any] = Field(default_factory=dict, description="Operation options")


class BulkOperationResponse(BaseModel):
    """Response for bulk operations."""
    success_count: int = Field(..., description="Number of successful operations")
    failure_count: int = Field(..., description="Number of failed operations")
    errors: List[Dict[str, Any]] = Field(default_factory=list, description="List of errors")
    results: List[Dict[str, Any]] = Field(default_factory=list, description="Operation results")


class StatusResponse(BaseModel):
    """Generic status response."""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


# Alias for backward compatibility
BaseResponse = StatusResponse