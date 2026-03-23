"""Authentication and pairing schemas."""

from typing import Optional
from pydantic import BaseModel
from datetime import datetime
from enum import Enum


class ErrorCategory(str, Enum):
    """Error categories for better error handling."""
    AUTHENTICATION = "authentication"
    VALIDATION = "validation"
    NETWORK = "network"
    PROCESSING = "processing"
    SYSTEM = "system"


class ErrorResponse(BaseModel):
    """Standard error response format."""
    error_code: str
    message: str
    category: ErrorCategory
    retriable: bool = False
    recovery_actions: list[str] = []
    details: Optional[str] = None


class PairingRequest(BaseModel):
    """Request to initiate device pairing."""
    device_id: str
    device_name: Optional[str] = "Unknown Device"
    device_type: Optional[str] = "mobile"


class PairingResponse(BaseModel):
    """Response with pairing code and instructions."""
    pairing_code: str
    expires_at: datetime
    instructions: str


class AuthTokenRequest(BaseModel):
    """Request to exchange pairing code for auth token."""
    pairing_code: str
    device_id: str


class AuthTokenResponse(BaseModel):
    """Response with authentication tokens."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: str