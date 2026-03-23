"""WebSocket message schemas."""

from typing import Optional, Dict, Any, Union
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class WebSocketMessageType(str, Enum):
    """WebSocket message types."""
    HELLO = "hello"
    ACK = "ack"
    PING = "ping"
    PONG = "pong"
    JOB_PROGRESS = "job.progress"
    JOB_DONE = "job.done"
    JOB_ERROR = "job.error"
    CHAT_DELTA = "chat.delta"
    CHAT_DONE = "chat.done"
    CHAT_ERROR = "chat.error"
    SYSTEM_STATUS = "system.status"
    ERROR = "error"


class WebSocketMessage(BaseModel):
    """Base WebSocket message."""
    type: WebSocketMessageType
    payload: Optional[Dict[str, Any]] = None
    timestamp: Optional[datetime] = None
    sequence: Optional[int] = None


class HelloMessage(BaseModel):
    """Client hello message for WebSocket handshake."""
    type: WebSocketMessageType = WebSocketMessageType.HELLO
    token: str
    last_ack_seq: int = 0
    client_info: Optional[Dict[str, Any]] = None


class AckMessage(BaseModel):
    """Client acknowledgment message."""
    type: WebSocketMessageType = WebSocketMessageType.ACK
    seq: int


class JobProgressMessage(BaseModel):
    """Job progress update message."""
    type: WebSocketMessageType = WebSocketMessageType.JOB_PROGRESS
    payload: Dict[str, Any]
    sequence: int


class JobDoneMessage(BaseModel):
    """Job completion message."""
    type: WebSocketMessageType = WebSocketMessageType.JOB_DONE
    payload: Dict[str, Any]
    sequence: int


class JobErrorMessage(BaseModel):
    """Job error message."""
    type: WebSocketMessageType = WebSocketMessageType.JOB_ERROR
    payload: Dict[str, Any]
    sequence: int


class ChatDeltaMessage(BaseModel):
    """Chat streaming delta message."""
    type: WebSocketMessageType = WebSocketMessageType.CHAT_DELTA
    payload: Dict[str, Any]
    sequence: int


class SystemStatusMessage(BaseModel):
    """System status update message."""
    type: WebSocketMessageType = WebSocketMessageType.SYSTEM_STATUS
    payload: Dict[str, Any]
    sequence: int


class ErrorMessage(BaseModel):
    """Error message."""
    type: WebSocketMessageType = WebSocketMessageType.ERROR
    payload: Dict[str, Any]
    error_code: Optional[str] = None