"""Job management schemas."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    """Job status enumeration."""
    QUEUED = "queued"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(str, Enum):
    """Job type enumeration."""
    VISION = "vision"
    CHAT = "chat"


class LegacyJobCreateRequest(BaseModel):
    """Legacy request to create a new job (deprecated - use app.schemas.JobCreateRequest)."""
    comic_folders: List[str]
    job_type: JobType = JobType.VISION
    options: Dict[str, Any] = {}
    idempotency_key: Optional[str] = None


class JobResponse(BaseModel):
    """Job information response."""
    job_id: str
    status: JobStatus
    job_type: JobType
    comic_folders: List[str]
    progress: float = 0.0
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


class JobListResponse(BaseModel):
    """List of jobs response."""
    jobs: List[JobResponse]
    total: int
    page: int
    page_size: int


class JobProgressUpdate(BaseModel):
    """Job progress update for WebSocket."""
    job_id: str
    status: JobStatus
    progress: float
    message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None