"""API schemas and data models for PC Backend AI System."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer


# ============================================================================
# Enums
# ============================================================================

class JobStatus(str, Enum):
    """Job processing status."""
    QUEUED = "queued"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MessageRole(str, Enum):
    """Chat message role."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class AnalysisDepth(str, Enum):
    """Analysis depth level."""
    BASIC = "basic"
    DETAILED = "detailed"
    COMPREHENSIVE = "comprehensive"


class ContentRating(str, Enum):
    """Content rating."""
    GENERAL = "general"
    TEEN = "teen"
    MATURE = "mature"
    ADULT = "adult"


class ErrorCategory(str, Enum):
    """Error categories."""
    NETWORK = "network"
    PROCESSING = "processing"
    AUTHENTICATION = "authentication"
    VALIDATION = "validation"
    RESOURCE = "resource"
    SYSTEM = "system"


class WebSocketEventType(str, Enum):
    """WebSocket event types."""
    JOB_PROGRESS = "job.progress"
    JOB_DONE = "job.done"
    JOB_ERROR = "job.error"
    CHAT_DELTA = "chat.delta"
    SYSTEM_STATUS = "system.status"


# ============================================================================
# Base Models
# ============================================================================

class BaseResponse(BaseModel):
    """Base response model."""
    success: bool = True
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorResponse(BaseModel):
    """Standardized error response."""
    success: bool = False
    error_code: str = Field(..., description="Unique error identifier")
    message: str = Field(..., description="Human-readable error description")
    category: ErrorCategory = Field(..., description="Error category")
    retriable: bool = Field(..., description="Whether operation can be retried")
    details: Optional[str] = Field(None, description="Technical debugging information")
    recovery_actions: List[str] = Field(default_factory=list, description="Suggested user actions")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    request_id: Optional[str] = Field(None, description="Associated request identifier")
    
    @field_serializer('timestamp')
    def serialize_timestamp(self, value: datetime) -> str:
        """Serialize datetime to ISO format string."""
        return value.isoformat()


# ============================================================================
# Health and Status Models
# ============================================================================

class HealthResponse(BaseResponse):
    """Health check response."""
    status: str = "healthy"
    version: str
    uptime_seconds: float
    capabilities: Dict[str, Any] = Field(default_factory=dict)


class SystemCapabilities(BaseModel):
    """System capabilities information."""
    cuda_available: bool
    gpu_name: Optional[str] = None
    vram_total_mb: int
    vram_available_mb: int
    cpu_cores: int
    ram_total_gb: float
    supported_models: List[str] = Field(default_factory=list)
    max_concurrent_jobs: int = 1


class SystemStatus(BaseModel):
    """System status information."""
    status: str
    version: str
    host: str
    port: int
    uptime_seconds: float
    active_jobs: int
    queued_jobs: int
    capabilities: SystemCapabilities


# ============================================================================
# Authentication Models
# ============================================================================

class PairingRequest(BaseModel):
    """Device pairing request."""
    device_name: str = Field(..., min_length=1, max_length=100)
    device_id: str = Field(..., min_length=1, max_length=100)
    app_version: str = Field(..., min_length=1, max_length=50)


class PairingResponse(BaseResponse):
    """Device pairing response."""
    pairing_code: str = Field(..., description="6-digit pairing code")
    expires_at: datetime = Field(..., description="Pairing code expiration time")
    instructions: str = Field(..., description="Pairing instructions for user")


class AuthTokenRequest(BaseModel):
    """Authentication token request."""
    pairing_code: str = Field(..., min_length=6, max_length=6)
    device_id: str = Field(..., min_length=1, max_length=100)


class AuthTokenResponse(BaseResponse):
    """Authentication token response."""
    access_token: str = Field(..., description="JWT access token")
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Token expiration in seconds")
    refresh_token: str = Field(..., description="Refresh token")


# ============================================================================
# Job Management Models
# ============================================================================

class ProcessingOptions(BaseModel):
    """Job processing options."""
    analysis_depth: AnalysisDepth = AnalysisDepth.DETAILED
    language: str = Field(default="en", min_length=2, max_length=5)
    include_nsfw: bool = False
    max_characters: int = Field(default=10, ge=1, le=50)
    generate_embeddings: bool = True
    custom_prompt: Optional[str] = Field(None, max_length=1000)


class ComicFolderInfo(BaseModel):
    """Comic folder information."""
    name: str = Field(..., min_length=1, max_length=255)
    image_count: int = Field(..., ge=1)
    total_size_bytes: int = Field(..., ge=0)
    folder_hash: Optional[str] = Field(None, description="Hash for deduplication")


class JobCreateRequest(BaseModel):
    """Job creation request."""
    comic_folders: List[Union[str, ComicFolderInfo]] = Field(..., min_length=1, max_length=50)
    processing_options: ProcessingOptions = Field(default_factory=ProcessingOptions)
    idempotency_key: Optional[str] = Field(None, description="Idempotency key for duplicate prevention")
    priority: int = Field(default=0, ge=0, le=10, description="Job priority (0=lowest, 10=highest)")


class JobResponse(BaseResponse):
    """Job response."""
    job_id: str = Field(..., description="Unique job identifier")
    status: JobStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = Field(default=0.0, ge=0.0, le=100.0)
    comic_folders: List[ComicFolderInfo]
    processing_options: ProcessingOptions
    error_message: Optional[str] = None
    estimated_completion: Optional[datetime] = None


class JobListResponse(BaseResponse):
    """Job list response."""
    jobs: List[JobResponse]
    total_count: int
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


# ============================================================================
# File Upload Models
# ============================================================================

class UploadSession(BaseModel):
    """File upload session."""
    upload_id: str = Field(..., description="Unique upload session identifier")
    job_id: str = Field(..., description="Associated job identifier")
    folder_name: str = Field(..., description="Comic folder name")
    total_files: int = Field(..., ge=1)
    total_size_bytes: int = Field(..., ge=0)
    uploaded_files: int = Field(default=0, ge=0)
    uploaded_bytes: int = Field(default=0, ge=0)
    status: str = Field(default="active")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime


class UploadProgressResponse(BaseResponse):
    """Upload progress response."""
    upload_id: str
    progress_percent: float = Field(..., ge=0.0, le=100.0)
    uploaded_files: int
    total_files: int
    uploaded_bytes: int
    total_bytes: int
    transfer_rate_mbps: float = Field(default=0.0, ge=0.0)
    estimated_completion: Optional[datetime] = None


class FileUploadResponse(BaseResponse):
    """Individual file upload response."""
    filename: str
    size_bytes: int
    checksum: str = Field(..., description="File integrity checksum")
    upload_path: str = Field(..., description="Server storage path")


# ============================================================================
# AI Model Management Models
# ============================================================================

class ModelInfo(BaseModel):
    """AI model information."""
    model_id: str = Field(..., description="Unique model identifier")
    name: str = Field(..., description="Human-readable model name")
    version: str = Field(..., description="Model version")
    type: str = Field(..., description="Model type (llava, clip, etc.)")
    quantization: str = Field(..., description="Quantization level")
    size_mb: int = Field(..., ge=0, description="Model size in MB")
    vram_required_mb: int = Field(..., ge=0, description="Required VRAM in MB")
    parameters: int = Field(..., ge=0, description="Model parameter count")
    capabilities: List[str] = Field(default_factory=list)
    is_loaded: bool = False
    load_time_seconds: Optional[float] = None


class ModelListResponse(BaseResponse):
    """Available models list response."""
    models: List[ModelInfo]
    current_model: Optional[str] = Field(None, description="Currently loaded model ID")
    total_vram_mb: int = Field(..., description="Total available VRAM")
    used_vram_mb: int = Field(..., description="Currently used VRAM")


class ModelSwitchRequest(BaseModel):
    """Model switching request."""
    model_id: str = Field(..., description="Target model identifier")
    force_reload: bool = Field(default=False, description="Force reload if already loaded")


class ModelSwitchResponse(BaseResponse):
    """Model switching response."""
    model_id: str
    previous_model: Optional[str] = None
    load_time_seconds: float
    vram_usage_mb: int


# ============================================================================
# Chat System Models
# ============================================================================

class ChatMessage(BaseModel):
    """Chat message."""
    id: str = Field(..., description="Message identifier")
    role: MessageRole
    content: str = Field(..., min_length=1, max_length=10000)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    context_comic: Optional[str] = Field(None, description="Associated comic context")
    attachments: List[str] = Field(default_factory=list, description="Referenced files")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    """Chat message request."""
    message: str = Field(..., min_length=1, max_length=10000)
    job_id: Optional[str] = Field(None, description="Job context for response")
    comic_context: Optional[str] = Field(None, description="Specific comic context")
    stream: bool = Field(default=False, description="Enable streaming response")
    max_tokens: int = Field(default=1000, ge=1, le=4000)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)


class ChatResponse(BaseResponse):
    """Chat response."""
    message: ChatMessage
    processing_time_seconds: float
    model_info: Optional[ModelInfo] = None
    context_used: List[str] = Field(default_factory=list, description="Context sources")
    token_count: int = Field(default=0, ge=0)


class ChatHistoryResponse(BaseResponse):
    """Chat history response."""
    messages: List[ChatMessage]
    total_count: int
    job_id: Optional[str] = None
    comic_context: Optional[str] = None


# ============================================================================
# Analysis Results Models
# ============================================================================

class Character(BaseModel):
    """Detected character information."""
    name: str = Field(..., description="Character name or description")
    appearances: List[int] = Field(default_factory=list, description="Page numbers")
    description: str = Field(..., description="Physical description")
    role: str = Field(..., description="Character role in story")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")


class Scene(BaseModel):
    """Scene analysis information."""
    page_number: int = Field(..., ge=1)
    description: str = Field(..., description="Scene description")
    setting: str = Field(..., description="Scene location/setting")
    mood: str = Field(..., description="Scene mood/atmosphere")
    characters_present: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)


class ComicAnalysis(BaseModel):
    """Comic analysis results."""
    folder_name: str
    characters: List[Character] = Field(default_factory=list)
    scenes: List[Scene] = Field(default_factory=list)
    story_summary: str = Field(..., description="Overall story summary")
    tags: List[str] = Field(default_factory=list, description="Content tags")
    rating: ContentRating = ContentRating.GENERAL
    embeddings: Optional[List[float]] = Field(None, description="Vector embeddings")
    processing_time_seconds: float = Field(..., ge=0.0)


class AnalysisResult(BaseModel):
    """Complete analysis results."""
    job_id: str
    comics: List[ComicAnalysis] = Field(default_factory=list)
    summary: str = Field(..., description="Overall batch summary")
    total_processing_time_seconds: float = Field(..., ge=0.0)
    model_info: ModelInfo
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# WebSocket Message Models
# ============================================================================

class WebSocketMessage(BaseModel):
    """Base WebSocket message."""
    event_type: WebSocketEventType = Field(..., alias="type")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    sequence_number: Optional[int] = Field(None, description="Message sequence for ordering")
    
    class Config:
        populate_by_name = True  # Allow both 'type' and 'event_type'
    
    def _snake_to_camel(self, name: str) -> str:
        """Convert snake_case to camelCase."""
        components = name.split('_')
        return components[0] + ''.join(x.title() for x in components[1:])
    
    def to_client_format(self) -> dict:
        """Convert to client-expected format with type and payload."""
        d = super().dict()
        # Extract type
        msg_type = d.pop('event_type', None)
        timestamp = d.pop('timestamp', None)
        sequence = d.pop('sequence_number', None)
        
        # Convert snake_case keys to camelCase for client compatibility
        payload = {}
        for key, value in d.items():
            camel_key = self._snake_to_camel(key)
            payload[camel_key] = value
        
        return {
            'type': msg_type,
            'payload': payload,
            'timestamp': timestamp.isoformat() if timestamp else None,
            'sequence': sequence
        }
    
    def dict(self, **kwargs):
        """Override dict to use client format."""
        return self.to_client_format()


class JobProgressMessage(WebSocketMessage):
    """Job progress update message."""
    event_type: WebSocketEventType = WebSocketEventType.JOB_PROGRESS
    job_id: str
    progress: float = Field(..., ge=0.0, le=100.0)
    status: JobStatus
    current_task: str = Field(..., description="Current processing task")
    estimated_completion: Optional[datetime] = None
    processing_speed: Optional[float] = Field(None, description="Images per second")


class JobDoneMessage(WebSocketMessage):
    """Job completion message."""
    event_type: WebSocketEventType = WebSocketEventType.JOB_DONE
    job_id: str
    status: JobStatus
    results: Optional[AnalysisResult] = None
    processing_time_seconds: float = Field(..., ge=0.0)


class JobErrorMessage(WebSocketMessage):
    """Job error message."""
    event_type: WebSocketEventType = WebSocketEventType.JOB_ERROR
    job_id: str
    error: ErrorResponse
    recovery_possible: bool = Field(..., description="Whether job can be retried")


class ChatDeltaMessage(WebSocketMessage):
    """Streaming chat response delta."""
    event_type: WebSocketEventType = WebSocketEventType.CHAT_DELTA
    chat_id: str
    delta: str = Field(..., description="Incremental response content")
    is_complete: bool = Field(default=False, description="Whether response is complete")
    token_count: int = Field(default=0, ge=0)


class SystemStatusMessage(WebSocketMessage):
    """System status change message."""
    event_type: WebSocketEventType = WebSocketEventType.SYSTEM_STATUS
    status: SystemStatus
    change_reason: str = Field(..., description="Reason for status change")


# ============================================================================
# Request/Response Wrappers
# ============================================================================

class PaginatedRequest(BaseModel):
    """Paginated request parameters."""
    page: int = Field(default=1, ge=1, description="Page number")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")
    sort_by: Optional[str] = Field(None, description="Sort field")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")


class BulkOperationRequest(BaseModel):
    """Bulk operation request."""
    job_ids: List[str] = Field(..., min_length=1, max_length=100)
    operation: str = Field(..., description="Operation to perform")
    parameters: Dict[str, Any] = Field(default_factory=dict)


class BulkOperationResponse(BaseResponse):
    """Bulk operation response."""
    successful: List[str] = Field(default_factory=list, description="Successful job IDs")
    failed: List[Dict[str, str]] = Field(default_factory=list, description="Failed operations with errors")
    total_processed: int = Field(..., ge=0)