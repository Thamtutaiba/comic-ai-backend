"""File upload schemas."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class UploadStatus(str, Enum):
    """Upload status enumeration."""
    PENDING = "pending"
    UPLOADING = "uploading"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class UploadSession(BaseModel):
    """Upload session information."""
    session_id: str
    job_id: str
    status: UploadStatus
    total_files: int
    uploaded_files: int = 0
    total_size: int
    uploaded_size: int = 0
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


class FileUploadRequest(BaseModel):
    """File upload request."""
    filename: str
    file_size: int
    checksum: str
    chunk_index: Optional[int] = None
    total_chunks: Optional[int] = None


class FileUploadResponse(BaseModel):
    """File upload response."""
    file_id: str
    filename: str
    status: UploadStatus
    uploaded_size: int
    total_size: int
    checksum_verified: bool = False


class UploadProgressResponse(BaseModel):
    """Upload progress response."""
    session_id: str
    progress: float = Field(..., ge=0.0, le=100.0)
    uploaded_files: int
    total_files: int
    uploaded_size: int
    total_size: int
    current_file: Optional[str] = None
    estimated_time_remaining: Optional[int] = None