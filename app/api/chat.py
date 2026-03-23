"""AI chat and conversation endpoints with WebSocket streaming support."""

import uuid
import logging
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, status
from app.schemas import (
    ChatRequest, ChatResponse, ChatMessage, ChatHistoryResponse, MessageRole,
    ErrorResponse, ErrorCategory, ModelInfo
)
from app.api.auth import verify_token
from app.chat_service import get_chat_service

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger(__name__)


def get_mock_model_info() -> ModelInfo:
    """Get mock model info for responses."""
    return ModelInfo(
        model_id="llava-7b-q4",
        name="LLaVA 7B (Q4 Quantized)",
        version="1.5",
        type="llava",
        quantization="Q4_K_M",
        size_mb=4096,
        vram_required_mb=4096,
        parameters=7000000000,
        capabilities=["vision", "text", "conversation"],
        is_loaded=True,
        load_time_seconds=2.5
    )


def get_model_info_from_service() -> Optional[dict]:
    """Get model info from the chat service's model manager."""
    try:
        from app.chat_service import get_chat_service
        
        chat_service = get_chat_service()
        
        if hasattr(chat_service, 'model_manager') and chat_service.model_manager:
            model_manager = chat_service.model_manager
            if model_manager.is_model_loaded():
                model_info = model_manager.get_current_model_info()
                backend_config = getattr(model_manager, '_backend_config', None)
                
                hardware_type = "CPU"
                gpu_name = None
                
                if backend_config:
                    if backend_config.backend_type.value == "cuda":
                        hardware_type = "CUDA"
                        # Try to get GPU info from hardware capabilities
                        try:
                            from app.hardware.fallback import get_hardware_detector
                            hardware_detector = get_hardware_detector()
                            capabilities = hardware_detector.detect_hardware_capabilities()
                            gpu_name = capabilities.gpus[0].name if capabilities.gpus else "Unknown GPU"
                        except Exception:
                            gpu_name = "NVIDIA GPU"
                    elif backend_config.backend_type.value == "vulkan":
                        hardware_type = "VULKAN"
                        gpu_name = "Vulkan GPU"
                    elif backend_config.backend_type.value == "metal":
                        hardware_type = "METAL"
                        gpu_name = "Apple GPU"
                
                if model_info:
                    return {
                        "name": model_info.name,
                        "version": "1.0",
                        "quantization": model_info.quantization,
                        "hardware": hardware_type,
                        "gpuName": gpu_name,
                        "isMock": False
                    }
        
        # Fallback to mock if no real model available
        return {
            "name": "Mock AI Model",
            "version": "1.0",
            "quantization": "Q4_K_M",
            "hardware": "CPU",
            "gpuName": None,
            "isMock": True
        }
        
    except Exception as e:
        logger.warning(f"Failed to get model info from service: {e}")
        return {
            "name": "Unknown Model",
            "version": "1.0",
            "quantization": "Unknown",
            "hardware": "CPU",
            "gpuName": None,
            "isMock": True
        }


@router.post("", response_model=ChatResponse)
async def send_chat_message(
    request: ChatRequest,
    token_payload: dict = Depends(verify_token)
) -> ChatResponse:
    """
    Send a chat message and get AI response with WebSocket streaming support.
    
    Features:
    - Context-aware responses based on job analysis
    - Conversation history tracking
    - WebSocket streaming for real-time responses
    - Visual reference integration
    - Device ownership isolation
    """
    device_id = token_payload["device_id"]
    
    # Validate job context is required
    if not request.job_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="JOB_ID_REQUIRED",
                message="Job ID is required for chat context",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Provide a valid job ID"]
            ).dict()
        )
    
    try:
        # Use chat service to handle message
        chat_service = get_chat_service()
        response = await chat_service.send_message(
            job_id=request.job_id,
            device_id=device_id,
            message=request.message,
            stream=request.stream,
            max_tokens=request.max_tokens,
            temperature=request.temperature
        )
        
        # Add model info to response
        response.model_info = get_model_info_from_service()
        
        return response
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="CHAT_ACCESS_DENIED",
                message=str(e),
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership", "Verify job exists"]
            ).dict()
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="CHAT_ERROR",
                message="Failed to process chat message",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Try again", "Check system status"],
                details=str(e)
            ).dict()
        )


@router.get("/{job_id}/history", response_model=ChatHistoryResponse)
async def get_chat_history(
    job_id: str,
    token_payload: dict = Depends(verify_token),
    limit: int = 50,
    offset: int = 0
) -> ChatHistoryResponse:
    """
    Get conversation history for a job with device ownership check.
    
    Returns paginated chat messages with context information.
    """
    device_id = token_payload["device_id"]
    
    try:
        chat_service = get_chat_service()
        messages = await chat_service.get_conversation_history(
            job_id=job_id,
            device_id=device_id,
            limit=limit
        )
        
        # Apply offset (simple implementation)
        paginated_messages = messages[offset:offset + limit] if offset > 0 else messages[:limit]
        
        return ChatHistoryResponse(
            messages=paginated_messages,
            total_count=len(messages),
            job_id=job_id,
            comic_context=None  # TODO: Add comic context support
        )
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="CHAT_ACCESS_DENIED",
                message=str(e),
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership", "Verify job exists"]
            ).dict()
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="CHAT_HISTORY_ERROR",
                message="Failed to retrieve chat history",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Try again", "Check system status"],
                details=str(e)
            ).dict()
        )


@router.delete("/{job_id}/history")
async def clear_chat_history(
    job_id: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Clear conversation history for a job with device ownership check.
    
    Removes all chat messages while preserving context.
    """
    device_id = token_payload["device_id"]
    
    try:
        chat_service = get_chat_service()
        success = await chat_service.delete_conversation(
            job_id=job_id,
            device_id=device_id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=ErrorResponse(
                    error_code="CONVERSATION_NOT_FOUND",
                    message=f"Conversation for job {job_id} not found",
                    category=ErrorCategory.VALIDATION,
                    retriable=False,
                    recovery_actions=["Check job ID"]
                ).dict()
            )
        
        return {
            "success": True,
            "message": f"Cleared conversation history for job {job_id}",
            "job_id": job_id
        }
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="CHAT_ACCESS_DENIED",
                message=str(e),
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership", "Verify job exists"]
            ).dict()
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="CHAT_DELETE_ERROR",
                message="Failed to delete conversation",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Try again", "Check system status"],
                details=str(e)
            ).dict()
        )


@router.get("/conversations")
async def list_conversations(
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    List all conversations for the authenticated device.
    
    Returns conversation metadata and message counts.
    """
    device_id = token_payload["device_id"]
    
    try:
        # TODO: Implement conversation listing in chat service
        # For now, return empty list
        return {
            "success": True,
            "conversations": [],
            "total_count": 0,
            "message": "Conversation listing not yet implemented"
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="CONVERSATION_LIST_ERROR",
                message="Failed to list conversations",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Try again", "Check system status"],
                details=str(e)
            ).dict()
        )


@router.post("/{job_id}/export")
async def export_chat_history(
    job_id: str,
    token_payload: dict = Depends(verify_token),
    format: str = "json"
) -> dict:
    """
    Export conversation history with device ownership check.
    
    Supports JSON and plain text formats.
    """
    device_id = token_payload["device_id"]
    
    try:
        chat_service = get_chat_service()
        messages = await chat_service.get_conversation_history(
            job_id=job_id,
            device_id=device_id
        )
        
        if format.lower() == "json":
            export_data = {
                "job_id": job_id,
                "device_id": device_id,
                "exported_at": datetime.utcnow().isoformat(),
                "message_count": len(messages),
                "messages": [msg.dict() for msg in messages]
            }
            return {
                "success": True,
                "format": "json",
                "data": export_data
            }
        
        elif format.lower() == "text":
            text_lines = [
                f"Chat History Export - Job {job_id}",
                f"Exported: {datetime.utcnow().isoformat()}",
                f"Messages: {len(messages)}",
                "=" * 50,
                ""
            ]
            
            for msg in messages:
                role = msg.role.value.upper()
                timestamp = msg.timestamp.isoformat()
                content = msg.content
                text_lines.extend([
                    f"[{timestamp}] {role}:",
                    content,
                    ""
                ])
            
            return {
                "success": True,
                "format": "text",
                "data": "\n".join(text_lines)
            }
        
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorResponse(
                    error_code="INVALID_FORMAT",
                    message=f"Unsupported export format: {format}",
                    category=ErrorCategory.VALIDATION,
                    retriable=False,
                    recovery_actions=["Use 'json' or 'text' format"]
                ).dict()
            )
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="CHAT_ACCESS_DENIED",
                message=str(e),
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership", "Verify job exists"]
            ).dict()
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="CHAT_EXPORT_ERROR",
                message="Failed to export chat history",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Try again", "Check system status"],
                details=str(e)
            ).dict()
        )