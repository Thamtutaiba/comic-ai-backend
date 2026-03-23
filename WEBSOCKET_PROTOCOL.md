# WebSocket Protocol Specification

## Overview

The PC Backend AI System uses WebSocket connections for real-time bidirectional communication between the mobile app and PC backend. This protocol enables live progress updates, streaming chat responses, and system status notifications.

## Connection Establishment

### Endpoint
```
ws://localhost:8888/ws/{device_id}
```

### Authentication
WebSocket connections are authenticated using the device_id from the pairing process. The device must have a valid JWT token obtained through the REST API pairing flow.

### Connection Flow
1. Mobile app obtains JWT token via REST API pairing
2. Mobile app connects to WebSocket endpoint with device_id
3. Backend validates device_id against active sessions
4. Connection established with confirmation message
5. Backend replays any missed events (if reconnecting)

## Message Format

### Base Message Structure
All messages follow this JSON structure:

```json
{
  "event_type": "job.progress",
  "timestamp": "2024-01-01T12:00:00.000Z",
  "sequence_number": 123
}
```

**Fields:**
- `event_type`: Message type identifier (see Event Types below)
- `timestamp`: ISO 8601 timestamp when message was created
- `sequence_number`: Optional sequence number for message ordering and acknowledgment

### Message Reliability

#### Acknowledgment System
Critical messages (job updates, errors) include sequence numbers and require acknowledgment:

**Server → Client (with sequence)**:
```json
{
  "event_type": "job.progress",
  "sequence_number": 123,
  "job_id": "job-uuid-123",
  "progress": 50.0,
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

**Client → Server (acknowledgment)**:
```json
{
  "type": "ack",
  "sequence_number": 123
}
```

#### Event Replay
When a client reconnects, the server automatically replays recent events (last 100 events) to ensure the client catches up on missed updates.

#### Connection Health
- Server sends periodic ping messages
- Client should respond with pong or ack
- Connections are automatically cleaned up after 30 seconds of inactivity

## Event Types

### 1. Job Progress Updates (`job.progress`)

Real-time updates during job processing.

```json
{
  "event_type": "job.progress",
  "job_id": "job-uuid-123",
  "progress": 45.5,
  "status": "processing",
  "current_task": "Analyzing page 9 of 20",
  "estimated_completion": "2024-01-01T12:01:30.000Z",
  "processing_speed": 0.8,
  "timestamp": "2024-01-01T12:00:45.000Z",
  "sequence_number": 123
}
```

**Fields:**
- `job_id`: Unique job identifier
- `progress`: Completion percentage (0.0 - 100.0)
- `status`: Current job status (queued, uploading, processing, completed, failed, cancelled)
- `current_task`: Human-readable description of current processing step
- `estimated_completion`: Estimated completion time (ISO 8601)
- `processing_speed`: Processing rate (images per second)

**Frequency**: Sent every 1-2 seconds during active processing

### 2. Job Completion (`job.done`)

Notification when job completes successfully or fails.

```json
{
  "event_type": "job.done",
  "job_id": "job-uuid-123",
  "status": "completed",
  "results": {
    "job_id": "job-uuid-123",
    "comics": [
      {
        "folder_name": "Comic Chapter 1",
        "characters": [...],
        "scenes": [...],
        "story_summary": "...",
        "tags": [...],
        "rating": "general",
        "processing_time_seconds": 45.2
      }
    ],
    "summary": "Successfully analyzed 1 comic with 20 pages",
    "total_processing_time_seconds": 45.2,
    "model_info": {
      "model_id": "llava-7b-q4",
      "name": "LLaVA 7B (Q4 Quantized)",
      "version": "1.5"
    },
    "created_at": "2024-01-01T12:01:30.000Z"
  },
  "processing_time_seconds": 45.2,
  "timestamp": "2024-01-01T12:01:30.000Z",
  "sequence_number": 124
}
```

**Fields:**
- `job_id`: Unique job identifier
- `status`: Final job status (completed, failed, cancelled)
- `results`: Complete analysis results (null if failed)
- `processing_time_seconds`: Total processing duration

### 3. Job Error (`job.error`)

Error notifications with recovery information.

```json
{
  "event_type": "job.error",
  "job_id": "job-uuid-123",
  "error": {
    "success": false,
    "error_code": "GPU_MEMORY_ERROR",
    "message": "Insufficient GPU memory for processing",
    "category": "resource",
    "retriable": true,
    "details": "CUDA out of memory: tried to allocate 2.00 GiB (GPU 0; 8.00 GiB total capacity)",
    "recovery_actions": [
      "Try a smaller model variant (Q4 instead of Q8)",
      "Reduce batch size to 1 image at a time",
      "Free up GPU memory by closing other applications",
      "Restart the backend to clear GPU memory"
    ],
    "timestamp": "2024-01-01T12:00:30.000Z",
    "request_id": "req-uuid-456"
  },
  "recovery_possible": true,
  "timestamp": "2024-01-01T12:00:30.000Z",
  "sequence_number": 125
}
```

**Fields:**
- `job_id`: Unique job identifier
- `error`: Standardized error object (see Error Handling section)
- `recovery_possible`: Whether the job can be retried

**Common Error Scenarios:**
- GPU memory exhaustion
- Model loading failures
- File corruption during upload
- Network connectivity issues
- System resource limits

### 4. Streaming Chat Response (`chat.delta`)

Incremental chat response delivery for real-time conversation.

```json
{
  "event_type": "chat.delta",
  "chat_id": "chat-uuid-123",
  "delta": "Based on the comic analysis, I can see several interesting characters. The main protagonist appears to be",
  "is_complete": false,
  "token_count": 18,
  "timestamp": "2024-01-01T12:00:00.500Z",
  "sequence_number": 126
}
```

**Final Message (completion)**:
```json
{
  "event_type": "chat.delta",
  "chat_id": "chat-uuid-123",
  "delta": " a young hero with distinctive features.",
  "is_complete": true,
  "token_count": 25,
  "timestamp": "2024-01-01T12:00:02.100Z",
  "sequence_number": 127
}
```

**Fields:**
- `chat_id`: Unique chat session identifier
- `delta`: Incremental text content
- `is_complete`: Whether this is the final delta
- `token_count`: Total tokens generated so far

**Usage Pattern:**
1. Client sends chat message via REST API with `stream: true`
2. Server responds immediately with chat_id
3. Server sends multiple `chat.delta` events with incremental content
4. Final delta has `is_complete: true`

### 5. System Status Changes (`system.status`)

Notifications about backend system changes.

```json
{
  "event_type": "system.status",
  "status": {
    "status": "running",
    "version": "0.1.0",
    "host": "192.168.1.100",
    "port": 8888,
    "uptime_seconds": 3600.5,
    "active_jobs": 2,
    "queued_jobs": 1,
    "capabilities": {
      "cuda_available": true,
      "gpu_name": "NVIDIA RTX 3050",
      "vram_total_mb": 8192,
      "vram_available_mb": 4096,
      "cpu_cores": 8,
      "ram_total_gb": 32.0,
      "supported_models": ["llava-7b-q4", "llava-13b-q4"],
      "max_concurrent_jobs": 2
    }
  },
  "change_reason": "Model switched from llava-7b-q4 to llava-13b-q4",
  "timestamp": "2024-01-01T12:00:00.000Z",
  "sequence_number": 128
}
```

**Fields:**
- `status`: Complete system status object
- `change_reason`: Human-readable reason for the status change

**Trigger Events:**
- AI model switching
- System startup/shutdown
- Resource availability changes
- Configuration updates
- Error recovery

## Client-to-Server Messages

### Ping/Pong
Keep connection alive and measure latency.

**Client → Server**:
```json
{
  "type": "ping",
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

**Server → Client**:
```json
{
  "type": "pong",
  "timestamp": "2024-01-01T12:00:00.100Z",
  "latency_ms": 100
}
```

### Message Acknowledgment
Confirm receipt of sequenced messages.

```json
{
  "type": "ack",
  "sequence_number": 123,
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

### Event Subscription
Subscribe to specific event types (optional filtering).

```json
{
  "type": "subscribe",
  "events": ["job.progress", "job.done", "job.error"],
  "job_ids": ["job-uuid-123", "job-uuid-456"],
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

**Fields:**
- `events`: Array of event types to subscribe to
- `job_ids`: Optional array of specific job IDs to filter

### Event Unsubscription
Unsubscribe from event types.

```json
{
  "type": "unsubscribe",
  "events": ["job.progress"],
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

## Connection Management

### Connection States
1. **Connecting**: WebSocket handshake in progress
2. **Connected**: Active connection, ready to send/receive
3. **Reconnecting**: Attempting to restore lost connection
4. **Disconnected**: Connection closed or failed

### Automatic Reconnection
The mobile app should implement automatic reconnection with exponential backoff:

```javascript
const reconnectDelays = [1000, 2000, 4000, 8000, 16000]; // milliseconds
let reconnectAttempt = 0;

function reconnect() {
  const delay = reconnectDelays[Math.min(reconnectAttempt, reconnectDelays.length - 1)];
  setTimeout(() => {
    connectWebSocket();
    reconnectAttempt++;
  }, delay);
}
```

### Connection Health Monitoring
- Server sends ping every 30 seconds
- Client should respond within 10 seconds
- Connection considered dead after 3 failed pings
- Automatic cleanup of dead connections

### Graceful Disconnection
**Client-initiated**:
```json
{
  "type": "disconnect",
  "reason": "user_logout",
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

**Server-initiated**:
```json
{
  "type": "disconnect",
  "reason": "server_shutdown",
  "message": "Server is shutting down for maintenance",
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

## Error Handling

### Connection Errors
- **1000**: Normal closure
- **1001**: Going away (server shutdown)
- **1008**: Policy violation (authentication failed)
- **1011**: Server error
- **1012**: Service restart

### Message Errors
Invalid messages receive error responses:

```json
{
  "type": "error",
  "error_code": "INVALID_MESSAGE_FORMAT",
  "message": "Message must be valid JSON",
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

### Recovery Strategies
1. **Connection Lost**: Automatic reconnection with exponential backoff
2. **Message Failed**: Retry with sequence number tracking
3. **Authentication Failed**: Re-authenticate via REST API
4. **Server Error**: Wait and retry, escalate to user if persistent

## Performance Characteristics

### Message Throughput
- **Job Progress**: 1-2 messages per second during processing
- **Chat Streaming**: 10-20 deltas per second
- **System Status**: 1-5 messages per minute
- **Total**: ~100 messages per minute per connection

### Latency Targets
- **Local Network**: < 50ms
- **Same Subnet**: < 100ms
- **Cross-Subnet**: < 200ms

### Resource Usage
- **Memory**: ~1MB per active connection
- **CPU**: < 1% per connection
- **Network**: ~10KB/s per active job

## Security Considerations

### Authentication
- Device ID validation against active sessions
- JWT token verification (optional)
- Connection rate limiting per device

### Message Validation
- JSON schema validation for all messages
- Sequence number validation
- Event type whitelisting

### Data Protection
- No sensitive data in WebSocket messages
- File content transmitted via REST API only
- Analysis results include only metadata

### Network Security
- WebSocket connections restricted to local network
- Optional TLS encryption (wss://)
- CORS validation for web clients

## Implementation Guidelines

### Mobile App (React Native)
```javascript
import { WebSocket } from 'react-native';

class PCBackendWebSocket {
  constructor(deviceId, onMessage) {
    this.deviceId = deviceId;
    this.onMessage = onMessage;
    this.sequenceNumber = 0;
    this.pendingAcks = new Map();
    this.reconnectAttempts = 0;
  }

  connect() {
    this.ws = new WebSocket(`ws://192.168.1.100:8888/ws/${this.deviceId}`);
    
    this.ws.onopen = () => {
      console.log('WebSocket connected');
      this.reconnectAttempts = 0;
    };
    
    this.ws.onmessage = (event) => {
      const message = JSON.parse(event.data);
      this.handleMessage(message);
    };
    
    this.ws.onclose = () => {
      console.log('WebSocket disconnected');
      this.reconnect();
    };
  }

  handleMessage(message) {
    // Send acknowledgment for sequenced messages
    if (message.sequence_number) {
      this.sendAck(message.sequence_number);
    }
    
    // Process message
    this.onMessage(message);
  }

  sendAck(sequenceNumber) {
    this.send({
      type: 'ack',
      sequence_number: sequenceNumber
    });
  }

  send(message) {
    if (this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message));
    }
  }
}
```

### Backend (Python/FastAPI)
```python
from fastapi import WebSocket
import json
import asyncio

class WebSocketManager:
    def __init__(self):
        self.connections = {}
        self.sequence_numbers = {}
    
    async def connect(self, websocket: WebSocket, device_id: str):
        await websocket.accept()
        self.connections[device_id] = websocket
        self.sequence_numbers[device_id] = 0
        
        # Send connection confirmation
        await self.send_message(device_id, {
            "event_type": "system.status",
            "change_reason": "WebSocket connection established"
        })
    
    async def send_message(self, device_id: str, message: dict, require_ack: bool = False):
        if device_id not in self.connections:
            return False
        
        websocket = self.connections[device_id]
        
        if require_ack:
            self.sequence_numbers[device_id] += 1
            message["sequence_number"] = self.sequence_numbers[device_id]
        
        message["timestamp"] = datetime.utcnow().isoformat() + "Z"
        
        try:
            await websocket.send_text(json.dumps(message))
            return True
        except Exception as e:
            print(f"Failed to send message to {device_id}: {e}")
            return False
```

## Testing and Debugging

### Connection Testing
```bash
# Test WebSocket connection
wscat -c ws://localhost:8888/ws/test-device-123

# Send ping
{"type": "ping"}

# Subscribe to events
{"type": "subscribe", "events": ["job.progress", "job.done"]}
```

### Message Validation
Use JSON Schema validation for all message types:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "properties": {
    "event_type": {"type": "string", "enum": ["job.progress", "job.done", "job.error", "chat.delta", "system.status"]},
    "timestamp": {"type": "string", "format": "date-time"},
    "sequence_number": {"type": "integer", "minimum": 1}
  },
  "required": ["event_type", "timestamp"]
}
```

### Performance Monitoring
Track these metrics:
- Connection count and duration
- Message throughput and latency
- Acknowledgment success rate
- Reconnection frequency
- Memory usage per connection

## Future Enhancements

### Planned Features
1. **Message Compression**: Gzip compression for large messages
2. **Event Filtering**: Server-side filtering by job ID, event type
3. **Batch Messages**: Combine multiple small messages
4. **Priority Queuing**: High-priority messages bypass queue
5. **Message Persistence**: Store messages for offline clients

### Protocol Versioning
WebSocket protocol versions will be negotiated during connection:

```json
{
  "type": "protocol_version",
  "version": "1.0",
  "supported_versions": ["1.0", "1.1"]
}
```

This ensures backward compatibility as the protocol evolves.