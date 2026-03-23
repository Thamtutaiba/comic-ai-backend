"""
Chat service for PC Backend AI System.

This module provides:
- Chat message processing with context
- Streaming response generation
- WebSocket integration for real-time chat
- Context-aware AI responses
"""

import asyncio
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, AsyncGenerator
import logging

from app.chat_repository import get_chat_repository
from app.schemas import ChatMessage, MessageRole, ChatRequest, ChatResponse
from app.websocket import connection_manager
from app.ai.chat_generator import ContextAwareChatGenerator
from app.ai.model_manager import ModelManager
from app.ai.performance_monitor import PerformanceMonitor

logger = logging.getLogger(__name__)


class ChatService:
    """Service for handling chat operations with AI integration."""
    
    def __init__(self, model_manager: Optional[ModelManager] = None, performance_monitor: Optional[PerformanceMonitor] = None):
        self.chat_repo = get_chat_repository()
        self.model_manager = model_manager
        self.performance_monitor = performance_monitor
        
        # Initialize AI chat generator if model manager is available
        if self.model_manager:
            self.ai_generator = ContextAwareChatGenerator(
                model_manager=self.model_manager,
                performance_monitor=self.performance_monitor
            )
        else:
            # Fallback to mock generator for testing
            self.ai_generator = self._create_mock_generator()
    
    def _create_mock_generator(self):
        """Create mock AI generator for testing."""
        class MockAIGenerator:
            async def generate_response(self, job_id: str, device_id: str, message: str,
                                      conversation_history: List[ChatMessage],
                                      stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
                response_parts = [
                    "This is a mock AI response. ",
                    f"I can see you're asking about job {job_id}. ",
                    "Based on the analysis, I can provide detailed insights. ",
                    "Would you like me to elaborate on any specific aspect?"
                ]
                
                if stream:
                    for part in response_parts:
                        words = part.split()
                        for word in words:
                            yield word + " "
                            await asyncio.sleep(0.05)
                else:
                    yield "".join(response_parts)
        
        return MockAIGenerator()
    
    async def send_message(
        self,
        job_id: str,
        device_id: str,
        message: str,
        stream: bool = False,
        max_tokens: int = 1000,
        temperature: float = 0.7
    ) -> ChatResponse:
        """
        Send user message and generate AI response.
        
        Args:
            job_id: Job ID for context
            device_id: Device ID for ownership
            message: User message content
            stream: Whether to stream response via WebSocket
            max_tokens: Maximum response tokens
            temperature: AI generation temperature
        
        Returns:
            ChatResponse with AI response
        """
        try:
            # Get or create conversation
            conversation_id = self.chat_repo.get_or_create_conversation(job_id, device_id)
            
            # Add user message
            user_message_id = self.chat_repo.add_message(
                conversation_id=conversation_id,
                role=MessageRole.USER,
                content=message,
                device_id=device_id
            )
            
            # Get conversation history for context
            conversation_history = self.chat_repo.get_conversation_messages(
                conversation_id, device_id, limit=20
            )
            
            # Get job context
            job_context = self.chat_repo.get_job_context(job_id, device_id)
            
            # Prepare context for AI
            context = {
                "job_context": job_context,
                "conversation_history": [msg.dict() for msg in conversation_history],
                "max_tokens": max_tokens,
                "temperature": temperature
            }
            
            start_time = datetime.utcnow()
            
            if stream:
                # Handle streaming response
                return await self._handle_streaming_response(
                    conversation_id=conversation_id,
                    device_id=device_id,
                    conversation_history=conversation_history,
                    context=context,
                    start_time=start_time
                )
            else:
                # Handle non-streaming response
                return await self._handle_complete_response(
                    conversation_id=conversation_id,
                    device_id=device_id,
                    conversation_history=conversation_history,
                    context=context,
                    start_time=start_time
                )
        
        except Exception as e:
            logger.error(f"Error in send_message: {e}")
            raise
    
    async def _handle_streaming_response(
        self,
        conversation_id: str,
        device_id: str,
        conversation_history: List[ChatMessage],
        context: Dict[str, Any],
        start_time: datetime
    ) -> ChatResponse:
        """Handle streaming AI response with WebSocket updates."""
        generation_id = self.chat_repo.start_generation(conversation_id, device_id)
        job_context = context.get("job_context")
        
        try:
            # Generate streaming response
            full_response = ""
            token_count = 0
            
            async for delta in self.ai_generator.generate_response(
                job_id=job_context["job_id"] if job_context else "unknown",
                device_id=device_id,
                message=conversation_history[-1].content if conversation_history else "",
                conversation_history=conversation_history[:-1] if len(conversation_history) > 1 else [],
                stream=True,
                max_tokens=context.get("max_tokens", 1000),
                temperature=context.get("temperature", 0.7)
            ):
                full_response += delta
                token_count += len(delta.split())
                
                # Append delta to database
                self.chat_repo.append_generation_delta(
                    conversation_id=conversation_id,
                    generation_id=generation_id,
                    delta=delta,
                    device_id=device_id
                )
                
                # Send delta via WebSocket
                await self._send_chat_delta(
                    device_id=device_id,
                    chat_id=conversation_id,
                    delta=delta,
                    is_complete=False,
                    token_count=token_count
                )
            
            # Complete generation
            message_id = self.chat_repo.complete_generation(
                conversation_id=conversation_id,
                generation_id=generation_id,
                device_id=device_id,
                final_content=full_response,
                metadata={
                    "token_count": token_count,
                    "generation_id": generation_id,
                    "streaming": True
                }
            )
            
            # Create response message
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            
            # Send completion via WebSocket with model info
            await self._send_chat_complete(
                device_id=device_id,
                chat_id=conversation_id,
                message_id=message_id,
                processing_time=processing_time,
                token_count=token_count,
                context_used=[f"job:{context['job_context']['job_id']}"] if context.get('job_context') else []
            )
            
            response_message = ChatMessage(
                id=message_id,
                role=MessageRole.ASSISTANT,
                content=full_response,
                timestamp=datetime.utcnow(),
                metadata={
                    "token_count": token_count,
                    "generation_id": generation_id,
                    "streaming": True
                }
            )
            
            return ChatResponse(
                message=response_message,
                processing_time_seconds=processing_time,
                token_count=token_count,
                context_used=[f"job:{context['job_context']['job_id']}"] if context.get('job_context') else []
            )
        
        except Exception as e:
            logger.error(f"Error in streaming response: {e}")
            
            # Send error via WebSocket
            await self._send_chat_error(
                device_id=device_id,
                chat_id=conversation_id,
                error_message=str(e)
            )
            
            raise
    
    async def _handle_complete_response(
        self,
        conversation_id: str,
        device_id: str,
        conversation_history: List[ChatMessage],
        context: Dict[str, Any],
        start_time: datetime
    ) -> ChatResponse:
        """Handle complete (non-streaming) AI response."""
        job_context = context.get("job_context")
        
        try:
            # Generate complete response
            full_response = ""
            token_count = 0
            
            async for delta in self.ai_generator.generate_response(
                job_id=job_context["job_id"] if job_context else "unknown",
                device_id=device_id,
                message=conversation_history[-1].content if conversation_history else "",
                conversation_history=conversation_history[:-1] if len(conversation_history) > 1 else [],
                stream=False,
                max_tokens=context.get("max_tokens", 1000),
                temperature=context.get("temperature", 0.7)
            ):
                full_response += delta
                token_count += len(delta.split())
            
            # Add assistant message
            message_id = self.chat_repo.add_message(
                conversation_id=conversation_id,
                role=MessageRole.ASSISTANT,
                content=full_response,
                device_id=device_id,
                metadata={
                    "token_count": token_count,
                    "streaming": False
                }
            )
            
            # Create response message
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            
            response_message = ChatMessage(
                id=message_id,
                role=MessageRole.ASSISTANT,
                content=full_response,
                timestamp=datetime.utcnow(),
                metadata={
                    "token_count": token_count,
                    "streaming": False
                }
            )
            
            return ChatResponse(
                message=response_message,
                processing_time_seconds=processing_time,
                token_count=token_count,
                context_used=[f"job:{context['job_context']['job_id']}"] if context.get('job_context') else []
            )
        
        except Exception as e:
            logger.error(f"Error in complete response: {e}")
            raise
    
    async def _send_chat_complete(
        self,
        device_id: str,
        chat_id: str,
        message_id: str,
        processing_time: float,
        token_count: int,
        context_used: List[str]
    ):
        """Send chat completion with model info via WebSocket."""
        try:
            # Get current model info with hardware details
            from app.services.provenance_service import build_engine_provenance, get_current_model_id, is_mock_mode
            from app.ai.model_manager import get_model_manager
            
            model_manager = get_model_manager()
            current_model_info = model_manager.get_current_model_info()
            
            # Build model info for response
            model_info = None
            if current_model_info:
                # Get hardware info from provenance
                provenance = build_engine_provenance(
                    transport="ws",
                    model_id=current_model_info.name
                )
                
                model_info = {
                    "name": current_model_info.name,
                    "version": getattr(current_model_info, 'version', None),
                    "quantization": getattr(current_model_info, 'quantization', None),
                    "hardware": provenance.hardware,
                    "gpuName": provenance.gpu_name,
                    "isMock": is_mock_mode()
                }
            
            # Find connections for this device
            matching_connections = []
            for conn_id, conn_state in connection_manager.connection_state.items():
                if conn_state.get("device_id") == device_id:
                    matching_connections.append(conn_id)
            
            # Send to all matching connections
            for conn_id in matching_connections:
                if connection_manager.is_connected(conn_id):
                    await connection_manager._send_raw_message(conn_id, {
                        "type": "chat.complete",
                        "payload": {
                            "conversationId": chat_id,
                            "messageId": message_id,
                            "processingTime": processing_time,
                            "modelInfo": model_info,
                            "contextUsed": context_used,
                            "tokenCount": token_count
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    })
        
        except Exception as e:
            logger.error(f"Error sending chat complete: {e}")

    async def _send_chat_delta(
        self,
        device_id: str,
        chat_id: str,
        delta: str,
        is_complete: bool,
        token_count: int
    ):
        """Send chat delta via WebSocket."""
        try:
            # Find connections for this device
            matching_connections = []
            for conn_id, conn_state in connection_manager.connection_state.items():
                if conn_state.get("device_id") == device_id:
                    matching_connections.append(conn_id)
            
            # Send to all matching connections
            for conn_id in matching_connections:
                if connection_manager.is_connected(conn_id):
                    await connection_manager._send_raw_message(conn_id, {
                        "type": "chat.delta",
                        "chat_id": chat_id,
                        "delta": delta,
                        "is_complete": is_complete,
                        "token_count": token_count,
                        "timestamp": datetime.utcnow().isoformat()
                    })
        
        except Exception as e:
            logger.error(f"Error sending chat delta: {e}")
    
    async def _send_chat_error(
        self,
        device_id: str,
        chat_id: str,
        error_message: str
    ):
        """Send chat error via WebSocket."""
        try:
            # Find connections for this device
            matching_connections = []
            for conn_id, conn_state in connection_manager.connection_state.items():
                if conn_state.get("device_id") == device_id:
                    matching_connections.append(conn_id)
            
            # Send to all matching connections
            for conn_id in matching_connections:
                if connection_manager.is_connected(conn_id):
                    await connection_manager._send_raw_message(conn_id, {
                        "type": "chat.error",
                        "chat_id": chat_id,
                        "error": error_message,
                        "timestamp": datetime.utcnow().isoformat()
                    })
        
        except Exception as e:
            logger.error(f"Error sending chat error: {e}")
    
    async def get_conversation_history(
        self,
        job_id: str,
        device_id: str,
        limit: Optional[int] = None
    ) -> List[ChatMessage]:
        """Get conversation history for a job."""
        try:
            return self.chat_repo.get_conversation_history(job_id, device_id, limit)
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            raise
    
    async def delete_conversation(
        self,
        job_id: str,
        device_id: str
    ) -> bool:
        """Delete conversation for a job."""
        try:
            # Get conversation ID
            conversation_id = self.chat_repo.get_or_create_conversation(job_id, device_id)
            return self.chat_repo.delete_conversation(conversation_id, device_id)
        except Exception as e:
            logger.error(f"Error deleting conversation: {e}")
            raise
    
    async def handle_disconnect_cleanup(
        self,
        device_id: str
    ):
        """Handle cleanup when device disconnects during generation."""
        try:
            # TODO: Cancel any ongoing generations for this device
            # For now, just log the disconnect
            logger.info(f"Device {device_id} disconnected, cleaning up chat state")
        except Exception as e:
            logger.error(f"Error in disconnect cleanup: {e}")


# Global chat service instance
_chat_service: Optional[ChatService] = None


def get_chat_service(model_manager: Optional[ModelManager] = None, 
                    performance_monitor: Optional[PerformanceMonitor] = None) -> ChatService:
    """Get global chat service instance with optional dependencies."""
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService(model_manager=model_manager, performance_monitor=performance_monitor)
    return _chat_service


def initialize_chat_service(model_manager: ModelManager, performance_monitor: Optional[PerformanceMonitor] = None) -> None:
    """Initialize chat service with dependencies."""
    global _chat_service
    _chat_service = ChatService(model_manager=model_manager, performance_monitor=performance_monitor)