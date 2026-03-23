"""WebSocket protocol and message handling."""

import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any
from uuid import uuid4
from jose import jwt
import logging

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.schemas import (
    WebSocketMessage, WebSocketEventType, JobProgressMessage, JobDoneMessage,
    JobErrorMessage, ChatDeltaMessage, SystemStatusMessage, ErrorResponse
)
from app.services.provenance_service import build_engine_provenance, is_mock_mode, get_current_model_id
from app.repository import get_job_repository
from app.config import get_settings


class DateTimeEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles datetime objects."""
    
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and message broadcasting with DB-backed events."""
    
    def __init__(self):
        # Active connections by connection_id
        self.active_connections: Dict[str, WebSocket] = {}
        
        # Connection state: connection_id -> {device_id, last_ack_seq}
        self.connection_state: Dict[str, Dict[str, Any]] = {}
        
        # Connection metadata
        self.connection_info: Dict[str, Dict] = {}
        
        # Global event broadcast queue for real-time updates
        self.event_queue: asyncio.Queue = asyncio.Queue()
        
        # Repository for DB operations
        self.job_repo = get_job_repository()
        
        # Settings
        self.settings = get_settings()
        
        # Start background event broadcaster
        self._broadcaster_task = None
    
    async def start_broadcaster(self):
        """Start the background event broadcaster task."""
        if self._broadcaster_task is None:
            self._broadcaster_task = asyncio.create_task(self._event_broadcaster())
    
    async def stop_broadcaster(self):
        """Stop the background event broadcaster task."""
        if self._broadcaster_task:
            self._broadcaster_task.cancel()
            try:
                await self._broadcaster_task
            except asyncio.CancelledError:
                pass
            self._broadcaster_task = None
    
    async def connect(self, websocket: WebSocket, connection_id: str) -> bool:
        """
        Accept WebSocket connection and wait for hello handshake.
        
        Returns True if connection successful, False otherwise.
        """
        try:
            await websocket.accept()
            
            # Store connection temporarily until hello handshake
            self.active_connections[connection_id] = websocket
            self.connection_info[connection_id] = {
                "connected_at": datetime.utcnow(),
                "last_ping": datetime.utcnow(),
                "handshake_complete": False
            }
            
            logger.info(f"WebSocket connected: {connection_id} (awaiting handshake)")
            return True
            
        except Exception as e:
            logger.error(f"WebSocket connection failed for {connection_id}: {e}")
            return False
    
    async def handle_hello(self, connection_id: str, hello_data: Dict[str, Any]) -> bool:
        """
        Handle client hello message and complete handshake.
        
        Expected hello format:
        {
            "type": "hello",
            "last_ack_seq": number,
            "token": "jwt_token"
        }
        """
        try:
            # Extract handshake data
            last_ack_seq = hello_data.get("last_ack_seq", 0)
            token = hello_data.get("token")
            
            if not token:
                await self._send_error(connection_id, "MISSING_TOKEN", "Authentication token required")
                return False
            
            # Verify JWT token and extract device_id
            device_id = await self._verify_token(token)
            if not device_id:
                await self._send_error(connection_id, "INVALID_TOKEN", "Invalid or expired token")
                return False
            
            # Store connection state
            self.connection_state[connection_id] = {
                "device_id": device_id,
                "last_ack_seq": last_ack_seq
            }
            
            # Update connection info
            self.connection_info[connection_id].update({
                "device_id": device_id,
                "handshake_complete": True
            })
            
            logger.info(f"Handshake complete for {connection_id}, device: {device_id}")
            
            # Send hello response
            try:
                await self._send_raw_message(connection_id, {
                    "type": "hello_ack",
                    "server_time": datetime.utcnow().isoformat(),
                    "connection_id": connection_id
                })
            except Exception as e:
                logger.error(f"Failed to send hello_ack: {e}")
                return False
            
            # Send system status with engine provenance (CRITICAL for transparency)
            try:
                await self._send_system_status_with_provenance(connection_id)
            except Exception as e:
                logger.warning(f"Failed to send system status: {e}")
                # Don't fail handshake if system status fails
            
            # Replay missed events (non-critical, don't fail handshake if this fails)
            try:
                await self._replay_events(connection_id, device_id, last_ack_seq)
            except Exception as e:
                logger.warning(f"Failed to replay events: {e}")
                # Don't fail handshake if event replay fails
            
            return True
            
        except Exception as e:
            logger.error(f"Hello handshake failed for {connection_id}: {e}")
            try:
                await self._send_error(connection_id, "HANDSHAKE_FAILED", str(e))
            except:
                pass
            return False
    
    async def handle_ack(self, connection_id: str, ack_data: Dict[str, Any]):
        """
        Handle client acknowledgment message.
        
        Expected ack format:
        {
            "type": "ack",
            "seq": last_received_seq
        }
        """
        try:
            seq = ack_data.get("seq")
            if seq is None:
                return
            
            # Update last ack sequence (ignore if less than current)
            if connection_id in self.connection_state:
                current_seq = self.connection_state[connection_id]["last_ack_seq"]
                if seq > current_seq:
                    self.connection_state[connection_id]["last_ack_seq"] = seq
                    logger.debug(f"Updated ack seq for {connection_id}: {seq}")
            
        except Exception as e:
            logger.error(f"Failed to handle ack from {connection_id}: {e}")
    
    def disconnect(self, connection_id: str):
        """Disconnect and cleanup connection."""
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
        
        if connection_id in self.connection_state:
            del self.connection_state[connection_id]
        
        if connection_id in self.connection_info:
            del self.connection_info[connection_id]
        
        logger.info(f"WebSocket disconnected: {connection_id}")
    
    def is_connected(self, connection_id: str) -> bool:
        """Check if connection is active and handshake complete."""
        return (connection_id in self.active_connections and 
                connection_id in self.connection_info and
                self.connection_info[connection_id].get("handshake_complete", False))
    
    async def ping_all_connections(self):
        """Send ping to all active connections."""
        current_time = datetime.utcnow()
        
        for connection_id in list(self.active_connections.keys()):
            if self.is_connected(connection_id):
                try:
                    await self._send_raw_message(connection_id, {
                        "type": "ping",
                        "timestamp": current_time.isoformat()
                    })
                    
                    # Update last ping time
                    if connection_id in self.connection_info:
                        self.connection_info[connection_id]["last_ping"] = current_time
                        
                except Exception as e:
                    logger.warning(f"Failed to ping connection {connection_id}: {e}")
    
    async def cleanup_stale_connections(self):
        """Clean up connections that haven't responded to pings."""
        current_time = datetime.utcnow()
        stale_threshold = timedelta(minutes=5)  # Increased to 5 minutes to be more lenient
        
        for connection_id in list(self.connection_info.keys()):
            connection_info = self.connection_info[connection_id]
            last_ping = connection_info.get("last_ping")
            
            if last_ping and (current_time - last_ping) > stale_threshold:
                logger.warning(f"Cleaning up stale connection: {connection_id}")
                
                # Close the WebSocket connection
                if connection_id in self.active_connections:
                    try:
                        await self.active_connections[connection_id].close(code=1001, reason="Stale connection")
                    except Exception as e:
                        logger.error(f"Error closing stale connection {connection_id}: {e}")
                
                # Clean up connection data
                self.disconnect(connection_id)
    
    async def broadcast_event(self, job_id: str, event_type: str, event_data: Dict[str, Any], device_id: Optional[str] = None):
        """
        Broadcast event to matching clients via in-process pub/sub.
        
        This is called after append_event() commits to DB.
        """
        try:
            # Put event in broadcast queue
            await self.event_queue.put({
                "job_id": job_id,
                "event_type": event_type,
                "event_data": event_data,
                "device_id": device_id,
                "timestamp": datetime.utcnow().isoformat()
            })
            
        except Exception as e:
            logger.error(f"Failed to queue event for broadcast: {e}")
    
    async def _event_broadcaster(self):
        """Background task that reads from event queue and broadcasts to matching clients."""
        logger.info("Event broadcaster started")
        
        try:
            while True:
                # Get next event from queue
                event = await self.event_queue.get()
                
                # Broadcast to matching connections
                await self._broadcast_to_matching_clients(event)
                
                # Mark task as done
                self.event_queue.task_done()
                
        except asyncio.CancelledError:
            logger.info("Event broadcaster cancelled")
            raise
        except Exception as e:
            logger.error(f"Event broadcaster error: {e}")
            # Continue running on error
            await asyncio.sleep(1)
    
    async def _broadcast_to_matching_clients(self, event: Dict[str, Any]):
        """Broadcast event to clients that should receive it."""
        job_id = event["job_id"]
        event_type = event["event_type"]
        event_data = event["event_data"]
        target_device_id = event["device_id"]
        
        # Ensure job_id is in event_data for message creation
        if job_id and "job_id" not in event_data:
            event_data = {**event_data, "job_id": job_id}
        
        # Find matching connections
        matching_connections = []
        for conn_id, conn_state in self.connection_state.items():
            if not self.is_connected(conn_id):
                continue
            
            conn_device_id = conn_state["device_id"]
            
            # Filter by device ownership
            if target_device_id and conn_device_id != target_device_id:
                continue
            
            matching_connections.append(conn_id)
        
        # Send to matching connections
        for conn_id in matching_connections:
            try:
                # Create WebSocket message
                ws_message = self._create_websocket_message(event_type, event_data)
                if ws_message:
                    await self._send_websocket_message(conn_id, ws_message)
                
            except Exception as e:
                logger.error(f"Failed to broadcast to {conn_id}: {e}")
                # Don't disconnect on broadcast error, client might recover
    
    async def _replay_events(self, connection_id: str, device_id: str, last_ack_seq: int):
        """Replay events since last acknowledged sequence for device."""
        try:
            # Skip event replay for new connections to avoid spam
            if last_ack_seq == 0:
                logger.debug(f"Skipping event replay for new connection {connection_id}")
                return
            
            # Get events since last ack with device ownership filter
            try:
                events = self.job_repo.get_events_since(
                    sequence_number=last_ack_seq,
                    device_id=device_id,
                    limit=10  # Reduced from 100 to 10 to prevent spam
                )
            except Exception as e:
                logger.warning(f"Failed to get events for replay: {e}")
                # Don't fail the connection if event replay fails
                return
            
            if not events:
                logger.debug(f"No events to replay for {connection_id}")
                return
            
            # Limit event replay to prevent connection overload
            if len(events) > 5:
                logger.info(f"Too many events ({len(events)}) to replay for {connection_id}, skipping to prevent spam")
                return
            
            logger.info(f"Replaying {len(events)} events for {connection_id}")
            
            # Check if events were truncated (too old)
            if last_ack_seq > 0:
                # Check if we have a gap (events were cleaned up)
                first_event_seq = events[0]["sequence_number"] if events else None
                if first_event_seq and first_event_seq > last_ack_seq + 1:
                    # Send truncation warning
                    try:
                        await self._send_raw_message(connection_id, {
                            "type": "system.status",
                            "status": "EVENTS_TRUNCATED",
                            "message": "Some events were lost due to retention cleanup",
                            "last_available_seq": first_event_seq - 1
                        })
                    except Exception as e:
                        logger.warning(f"Failed to send truncation warning: {e}")
            
            # Replay events in order with delay to prevent spam
            for i, event in enumerate(events):
                try:
                    # Create WebSocket message from event
                    ws_message = self._create_websocket_message(
                        event["event_type"], 
                        event["event_data"]
                    )
                    
                    if ws_message:
                        # Add sequence number for client deduplication
                        ws_message.sequence_number = event["sequence_number"]
                        await self._send_websocket_message(connection_id, ws_message)
                        
                        # Add small delay between events to prevent overwhelming the client
                        if i < len(events) - 1:  # Don't delay after last event
                            await asyncio.sleep(0.1)  # 100ms delay
                    
                except Exception as e:
                    logger.warning(f"Failed to replay event {event.get('id', 'unknown')}: {e}")
                    # Continue with other events even if one fails
            
        except Exception as e:
            logger.warning(f"Event replay failed for {connection_id}: {e}")
            # Don't fail the connection on replay errors - this is not critical
    
    def _create_websocket_message(self, event_type: str, event_data: Dict[str, Any]) -> Optional[WebSocketMessage]:
        """Create WebSocket message from event data."""
        try:
            if event_type.startswith("job."):
                job_id = event_data.get("job_id")
                if not job_id:
                    return None
                
                if event_type == "job.progress":
                    return JobProgressMessage(
                        job_id=job_id,
                        progress=event_data.get("progress", 0.0),
                        status=event_data.get("status", "processing"),
                        current_task=event_data.get("current_task", "Processing"),
                        estimated_completion=event_data.get("estimated_completion"),
                        processing_speed=event_data.get("processing_speed")
                    )
                
                elif event_type in ["job.completed", "job.failed", "job.cancelled"]:
                    return JobDoneMessage(
                        job_id=job_id,
                        status=event_data.get("new_status", event_type.split(".")[1]),
                        results=event_data.get("results"),
                        processing_time_seconds=event_data.get("processing_time_seconds", 0.0)
                    )
                
                elif event_type in ["job.created", "job.claimed", "job.processing", "job.cancel_requested"]:
                    # Map event types to valid job status values
                    status_mapping = {
                        "job.created": "queued",
                        "job.claimed": "processing", 
                        "job.processing": "processing",
                        "job.cancel_requested": "cancelled"
                    }
                    
                    return JobProgressMessage(
                        job_id=job_id,
                        progress=event_data.get("progress", 0.0),
                        status=status_mapping.get(event_type, "processing"),
                        current_task=f"Job {event_type.split('.')[1]}",
                        estimated_completion=event_data.get("estimated_completion"),
                        processing_speed=event_data.get("processing_speed")
                    )
                
                elif event_type == "job.error":
                    error_data = event_data.get("error", {})
                    error = ErrorResponse(
                        error_code=error_data.get("error_code", "UNKNOWN_ERROR"),
                        message=error_data.get("message", "An error occurred"),
                        category=error_data.get("category", "processing"),
                        retriable=error_data.get("retriable", True),
                        details=error_data.get("details"),
                        recovery_actions=error_data.get("recovery_actions", [])
                    )
                    return JobErrorMessage(
                        job_id=job_id,
                        error=error,
                        recovery_possible=event_data.get("recovery_possible", True)
                    )
            
            elif event_type.startswith("chat."):
                if event_type == "chat.delta":
                    return ChatDeltaMessage(
                        chat_id=event_data.get("chat_id", ""),
                        delta=event_data.get("delta", ""),
                        is_complete=event_data.get("is_complete", False),
                        token_count=event_data.get("token_count", 0)
                    )
            
            elif event_type.startswith("system."):
                # TODO: Implement system status messages
                pass
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to create WebSocket message for {event_type}: {e}")
            return None
    
    async def _send_websocket_message(self, connection_id: str, message: WebSocketMessage) -> bool:
        """Send WebSocket message to specific connection."""
        if not self.is_connected(connection_id):
            return False
        
        try:
            websocket = self.active_connections[connection_id]
            message_data = message.dict()
            await websocket.send_text(json.dumps(message_data, cls=DateTimeEncoder))
            
            logger.debug(f"Sent {message.event_type} to {connection_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send message to {connection_id}: {e}")
            await self._handle_connection_error(connection_id)
            return False
    
    async def _send_raw_message(self, connection_id: str, message_data: Dict[str, Any]) -> bool:
        """Send raw message to connection."""
        if connection_id not in self.active_connections:
            logger.debug(f"Cannot send message to {connection_id}: connection not found")
            return False
        
        try:
            websocket = self.active_connections[connection_id]
            await websocket.send_text(json.dumps(message_data, cls=DateTimeEncoder))
            return True
            
        except Exception as e:
            logger.error(f"Failed to send raw message to {connection_id}: {e}")
            # Don't immediately disconnect on send error - the connection might recover
            return False
    
    async def _send_error(self, connection_id: str, error_code: str, message: str):
        """Send error message to connection."""
        await self._send_raw_message(connection_id, {
            "type": "error",
            "error_code": error_code,
            "message": message,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    async def _send_system_status_with_provenance(self, connection_id: str):
        """Send system status with engine provenance after handshake."""
        try:
            # Build engine provenance for WebSocket transport
            model_id = get_current_model_id()
            mock_mode = is_mock_mode()
            provenance = build_engine_provenance(
                transport="ws",
                model_id=model_id,
                is_mock=mock_mode
            )
            
            # Send system status message with provenance
            await self._send_raw_message(connection_id, {
                "type": "system.status",
                "status": "connected",
                "message": "WebSocket connection established",
                "engine_provenance": provenance.model_dump(),
                "mock": mock_mode,  # CRITICAL: Always expose mock status
                "timestamp": datetime.utcnow().isoformat()
            })
            
            logger.debug(f"Sent system status with provenance to {connection_id}")
            
        except Exception as e:
            logger.error(f"Failed to send system status to {connection_id}: {e}")
            # Don't fail the connection on this error
    
    async def _verify_token(self, token: str) -> Optional[str]:
        """Verify JWT token and extract device_id."""
        try:
            logger.info(f"Verifying token: {token[:50]}...")
            
            # Get settings for JWT secret
            from app.config import get_settings
            settings = get_settings()
            logger.info(f"Using JWT secret: {settings.secret_key[:10]}...")
            
            # Decode with proper signature verification
            try:
                decoded = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
                logger.info(f"Decoded JWT payload: {decoded}")
                
                # Check expiration
                exp = decoded.get("exp")
                if exp:
                    import time
                    current_time = time.time()
                    if current_time > exp:
                        logger.error(f"Token expired: exp={exp}, current={current_time}")
                        return None
                    logger.info(f"Token expiration OK: exp={exp}, current={current_time}")
                else:
                    logger.warning("Token has no 'exp' claim")
                
                device_id = decoded.get("device_id")
                logger.info(f"Extracted device_id: {device_id}")
                
                if not device_id:
                    logger.error("Token missing device_id claim")
                    return None
                
                return device_id
                
            except jwt.ExpiredSignatureError:
                logger.error("Token has expired (signature verification)")
                return None
            except jwt.InvalidSignatureError:
                logger.error("Token has invalid signature")
                return None
            except jwt.JWTError as e:
                logger.error(f"JWT decode error: {e}")
                return None
            
        except Exception as e:
            logger.error(f"Token verification failed: {e}")
            return None
    
    async def _handle_connection_error(self, connection_id: str):
        """Handle connection error and cleanup."""
        logger.warning(f"Connection error for {connection_id}, cleaning up")
        self.disconnect(connection_id)
    
    def get_connection_stats(self) -> Dict:
        """Get connection statistics."""
        total_connections = len(self.active_connections)
        handshake_complete = sum(
            1 for info in self.connection_info.values() 
            if info.get("handshake_complete", False)
        )
        
        return {
            "total_connections": total_connections,
            "handshake_complete": handshake_complete,
            "connected_devices": [
                state["device_id"] for state in self.connection_state.values()
            ],
            "event_queue_size": self.event_queue.qsize(),
            "connection_info": {
                conn_id: {
                    "connected_at": info["connected_at"].isoformat(),
                    "last_ping": info["last_ping"].isoformat(),
                    "device_id": info.get("device_id"),
                    "handshake_complete": info.get("handshake_complete", False)
                }
                for conn_id, info in self.connection_info.items()
            }
        }


# Global connection manager instance
connection_manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket, connection_id: Optional[str] = None):
    """
    WebSocket endpoint handler with DB-backed event system.
    
    Handles connection lifecycle, handshake, message routing, and error recovery.
    """
    if not connection_id:
        connection_id = str(uuid4())
    
    logger.info(f"New WebSocket connection attempt: {connection_id}")
    
    # Establish connection
    connected = await connection_manager.connect(websocket, connection_id)
    if not connected:
        logger.error(f"Failed to establish WebSocket connection: {connection_id}")
        try:
            await websocket.close(code=1008, reason="Connection failed")
        except:
            pass
        return
    
    # Start broadcaster if not running
    try:
        await connection_manager.start_broadcaster()
    except Exception as e:
        logger.warning(f"Failed to start broadcaster: {e}")
    
    # Flag to track if we should continue the loop
    should_continue = True
    
    try:
        logger.info(f"WebSocket connection established, waiting for messages: {connection_id}")
        
        while should_continue:
            try:
                # Receive message from client with timeout
                data = await asyncio.wait_for(websocket.receive_text(), timeout=120.0)
                
                try:
                    message_data = json.loads(data)
                    logger.debug(f"Received message from {connection_id}: {message_data.get('type', 'unknown')}")
                    await handle_client_message(connection_id, message_data)
                    
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON from {connection_id}: {e}")
                    try:
                        await connection_manager._send_error(connection_id, "INVALID_JSON", "Invalid JSON format")
                    except:
                        pass
                
                except ValidationError as e:
                    logger.error(f"Invalid message format from {connection_id}: {e}")
                    try:
                        await connection_manager._send_error(connection_id, "INVALID_MESSAGE", str(e))
                    except:
                        pass
                
                except Exception as e:
                    logger.error(f"Error handling message from {connection_id}: {e}")
                    # Don't close connection on message handling errors
                    continue
            
            except asyncio.TimeoutError:
                # No message received in 2 minutes - this is normal, continue waiting
                logger.debug(f"No message received from {connection_id} in 120s, continuing...")
                continue
                
            except WebSocketDisconnect as e:
                logger.info(f"WebSocket {connection_id} disconnected: {e}")
                should_continue = False
                break
                
            except Exception as e:
                # Check if it's a disconnect-related error
                error_msg = str(e).lower()
                if any(keyword in error_msg for keyword in ["disconnect", "not connected", "receive", "closed"]):
                    logger.info(f"WebSocket {connection_id} disconnected during receive: {e}")
                    should_continue = False  # Exit the loop cleanly
                    break
                
                # Check for WebSocketDisconnect specifically
                if isinstance(e, WebSocketDisconnect):
                    logger.info(f"WebSocket {connection_id} disconnected: {e}")
                    should_continue = False
                    break
                
                logger.error(f"Error receiving message from {connection_id}: {e}")
                # For other errors, try to continue but with a limit
                await asyncio.sleep(1)  # Brief pause before continuing
                continue
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected: {connection_id}")
    
    except Exception as e:
        logger.error(f"WebSocket error for {connection_id}: {e}")
        # Don't close with error code unless it's a real error
        if not isinstance(e, (WebSocketDisconnect, asyncio.CancelledError)):
            try:
                await websocket.close(code=1011, reason="Server error")
            except:
                pass
    
    finally:
        logger.info(f"Cleaning up WebSocket connection: {connection_id}")
        try:
            connection_manager.disconnect(connection_id)
        except Exception as e:
            logger.warning(f"Error during connection cleanup: {e}")


async def handle_client_message(connection_id: str, message_data: Dict):
    """Handle incoming message from client with new protocol."""
    message_type = message_data.get("type")
    
    if message_type == "hello":
        # Handle handshake
        success = await connection_manager.handle_hello(connection_id, message_data)
        if not success:
            # Close connection on handshake failure
            if connection_id in connection_manager.active_connections:
                await connection_manager.active_connections[connection_id].close(code=1008, reason="Handshake failed")
    
    elif message_type == "ack":
        # Handle acknowledgment
        await connection_manager.handle_ack(connection_id, message_data)
    
    elif message_type == "ping":
        # Respond to ping
        await connection_manager._send_raw_message(connection_id, {
            "type": "pong",
            "timestamp": datetime.utcnow().isoformat()
        })
    
    elif message_type == "pong":
        # Handle pong response - update last activity
        if connection_id in connection_manager.connection_info:
            connection_manager.connection_info[connection_id]["last_ping"] = datetime.utcnow()
            logger.debug(f"Received pong from {connection_id}")
    
    elif message_type == "subscribe":
        # Handle event subscription (TODO: implement filtering)
        logger.info(f"Connection {connection_id} subscribed to events")
    
    elif message_type == "unsubscribe":
        # Handle event unsubscription (TODO: implement filtering)
        logger.info(f"Connection {connection_id} unsubscribed from events")
    
    else:
        logger.warning(f"Unknown message type from {connection_id}: {message_type}")


# Background task for connection maintenance
async def connection_maintenance_task():
    """Background task for connection health monitoring and cleanup."""
    logger.info("Starting WebSocket connection maintenance task")
    
    while True:
        try:
            # Ping all connections every 60 seconds (increased from 30)
            await connection_manager.ping_all_connections()
            
            # Clean up stale connections
            await connection_manager.cleanup_stale_connections()
            
            # Log connection stats periodically
            stats = connection_manager.get_connection_stats()
            if stats["total_connections"] > 0:
                logger.debug(f"WebSocket stats: {stats['handshake_complete']}/{stats['total_connections']} connections ready")
            
            # Wait before next maintenance cycle
            await asyncio.sleep(60)  # Run every 60 seconds (increased from 30)
            
        except Exception as e:
            logger.error(f"Connection maintenance error: {e}")
            await asyncio.sleep(60)  # Continue despite errors