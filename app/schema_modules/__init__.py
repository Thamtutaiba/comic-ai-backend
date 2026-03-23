"""Schema modules."""

from .health import HealthResponse, SystemStatus, SystemCapabilities, CapabilitiesWithProvenance
from .engine_provenance import EngineProvenance
from .auth import (
    ErrorCategory, ErrorResponse, PairingRequest, PairingResponse, 
    AuthTokenRequest, AuthTokenResponse
)
from .jobs import (
    JobStatus, JobType, JobResponse, 
    JobListResponse, JobProgressUpdate
)
from .common import (
    PaginatedRequest, BulkOperationRequest, BulkOperationResponse, StatusResponse, BaseResponse
)
from .uploads import (
    UploadStatus, UploadSession, FileUploadRequest, 
    FileUploadResponse, UploadProgressResponse
)
from .models import (
    ModelType, ModelStatus, ModelInfo, ModelListResponse,
    ModelLoadRequest, ModelLoadResponse, ModelSwitchRequest, ModelSwitchResponse
)
from .chat import (
    MessageRole, ChatRequest, ChatMessage, ChatResponse,
    ConversationInfo, ChatHistoryResponse, ConversationListResponse
)
from .websocket import (
    WebSocketMessageType, WebSocketMessage, HelloMessage, AckMessage,
    JobProgressMessage, JobDoneMessage, JobErrorMessage, ChatDeltaMessage, 
    SystemStatusMessage, ErrorMessage
)
from .analysis import (
    ContentRating, AnalysisDepth, Character, Scene, ComicAnalysis,
    AnalysisRequest, AnalysisProgress, AnalysisResult, ProcessingOptions
)

# Alias for backward compatibility
WebSocketEventType = WebSocketMessageType

__all__ = [
    "HealthResponse",
    "SystemStatus", 
    "SystemCapabilities",
    "CapabilitiesWithProvenance",
    "EngineProvenance",
    "ErrorCategory",
    "ErrorResponse", 
    "PairingRequest",
    "PairingResponse",
    "AuthTokenRequest", 
    "AuthTokenResponse",
    "JobStatus",
    "JobType", 
    "JobCreateRequest",
    "JobResponse",
    "JobListResponse",
    "JobProgressUpdate",
    "PaginatedRequest",
    "BulkOperationRequest", 
    "BulkOperationResponse",
    "StatusResponse",
    "BaseResponse",
    "UploadStatus",
    "UploadSession",
    "FileUploadRequest",
    "FileUploadResponse", 
    "UploadProgressResponse",
    "ModelType",
    "ModelStatus", 
    "ModelInfo",
    "ModelListResponse",
    "ModelLoadRequest",
    "ModelLoadResponse",
    "ModelSwitchRequest",
    "ModelSwitchResponse",
    "MessageRole",
    "ChatRequest",
    "ChatMessage", 
    "ChatResponse",
    "ConversationInfo",
    "ChatHistoryResponse",
    "ConversationListResponse",
    "WebSocketMessageType",
    "WebSocketEventType",
    "WebSocketMessage",
    "HelloMessage",
    "AckMessage",
    "JobProgressMessage",
    "JobDoneMessage",
    "JobErrorMessage", 
    "ChatDeltaMessage",
    "SystemStatusMessage",
    "ErrorMessage",
    "ContentRating",
    "AnalysisDepth",
    "Character",
    "Scene", 
    "ComicAnalysis",
    "AnalysisRequest",
    "AnalysisProgress",
    "AnalysisResult",
    "ProcessingOptions"
]