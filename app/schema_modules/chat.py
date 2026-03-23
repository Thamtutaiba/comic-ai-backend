"""Chat and conversation schemas."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class MessageRole(str, Enum):
    """Message role enumeration."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ChatRequest(BaseModel):
    """Request to send a chat message."""
    job_id: str
    message: str
    context_comic: Optional[str] = None
    conversation_id: Optional[str] = None
    options: Dict[str, Any] = Field(default_factory=dict)


class ChatMessage(BaseModel):
    """Chat message information."""
    message_id: str
    conversation_id: str
    role: MessageRole
    content: str
    timestamp: datetime
    context_comic: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """Response to a chat message."""
    message: ChatMessage
    processing_time_ms: int
    context_used: List[str] = Field(default_factory=list)
    model_info: Optional[Dict[str, Any]] = None


class ConversationInfo(BaseModel):
    """Conversation information."""
    conversation_id: str
    job_id: str
    device_id: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    title: Optional[str] = None


class ChatHistoryResponse(BaseModel):
    """Chat history response."""
    conversation: ConversationInfo
    messages: List[ChatMessage]
    total_messages: int
    page: int
    page_size: int


class ConversationListResponse(BaseModel):
    """List of conversations."""
    conversations: List[ConversationInfo]
    total: int
    page: int
    page_size: int