# PC Backend AI System - API Contract

## Overview

This document defines the complete API contract for the PC Backend AI System, including REST endpoints, WebSocket protocol, error handling, and versioning strategy.

## Base URL

- **Development**: `http://localhost:8888`
- **Production**: `http://{pc-ip-address}:8888`

## API Versioning

The API supports versioning through URL prefixes:

- **Current Version**: `/api/` (unversioned, maps to latest)
- **Version 1**: `/v1/api/` (explicit versioning)

Future versions will be added as `/v2/api/`, etc.

## Authentication

All API endpoints (except `/health` and `/pair`) require JWT authentication via the `Authorization` header:

```
Authorization: Bearer <jwt-token>
```

### Authentication Flow

1. **Pairing**: `POST /api/pair` - Generate pairing code
2. **Token Exchange**: `POST /api/auth/token` - Exchange pairing code for JWT
3. **Token Refresh**: `POST /api/auth/refresh` - Refresh expired token
4. **Logout**: `DELETE /api/auth/logout` - Invalidate token

## REST Endpoints

### Health and Status

#### `GET /api/health`
System health check endpoint.

**Response**: `200 OK`
```json
{
  "success": true,
  "status": "healthy",
  "version": "0.1.0",
  "uptime_seconds": 3600.5,
  "capabilities": {
    "cuda_available": true,
    "max_concurrent_jobs": 2,
    "supported_models": ["llava-7b-q4", "llava-13b-q4"]
  },
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `GET /api/status`
Detailed system status and capabilities.

**Response**: `200 OK`
```json
{
  "success": true,
  "status": "running",
  "version": "0.1.0",
  "host": "192.168.1.100",
  "port": 8888,
  "uptime_seconds": 3600.5,
  "active_jobs": 1,
  "queued_jobs": 2,
  "capabilities": {
    "cuda_available": true,
    "gpu_name": "NVIDIA RTX 3050",
    "vram_total_mb": 8192,
    "vram_available_mb": 4096,
    "cpu_cores": 8,
    "ram_total_gb": 32.0,
    "supported_models": ["llava-7b-q4", "llava-13b-q4"],
    "max_concurrent_jobs": 2
  },
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### Authentication

#### `POST /api/pair`
Initiate device pairing process.

**Request Body**:
```json
{
  "device_name": "John's Phone",
  "device_id": "android-abc123",
  "app_version": "1.0.0"
}
```

**Response**: `200 OK`
```json
{
  "success": true,
  "pairing_code": "123456",
  "expires_at": "2024-01-01T12:05:00Z",
  "instructions": "Enter the pairing code '123456' on your PC to complete pairing. Code expires in 5 minutes.",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `POST /api/auth/token`
Exchange pairing code for authentication token.

**Request Body**:
```json
{
  "pairing_code": "123456",
  "device_id": "android-abc123"
}
```

**Response**: `200 OK`
```json
{
  "success": true,
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "token_type": "bearer",
  "expires_in": 86400,
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### Job Management

#### `POST /api/jobs`
Create a new AI processing job.

**Request Body**:
```json
{
  "comic_folders": [
    {
      "name": "Comic Chapter 1",
      "image_count": 20,
      "total_size_bytes": 52428800,
      "folder_hash": "sha256:abc123..."
    }
  ],
  "processing_options": {
    "analysis_depth": "detailed",
    "language": "en",
    "include_nsfw": false,
    "max_characters": 10,
    "generate_embeddings": true,
    "custom_prompt": "Focus on character relationships"
  },
  "idempotency_key": "unique-key-123",
  "priority": 5
}
```

**Response**: `201 Created`
```json
{
  "success": true,
  "job_id": "job-uuid-123",
  "status": "queued",
  "created_at": "2024-01-01T12:00:00Z",
  "progress": 0.0,
  "comic_folders": [...],
  "processing_options": {...},
  "estimated_completion": "2024-01-01T12:02:00Z",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `GET /api/jobs/{job_id}`
Get job status and details.

**Response**: `200 OK`
```json
{
  "success": true,
  "job_id": "job-uuid-123",
  "status": "processing",
  "created_at": "2024-01-01T12:00:00Z",
  "started_at": "2024-01-01T12:00:30Z",
  "progress": 45.5,
  "comic_folders": [...],
  "processing_options": {...},
  "estimated_completion": "2024-01-01T12:01:30Z",
  "timestamp": "2024-01-01T12:00:45Z"
}
```

#### `GET /api/jobs`
List jobs with pagination and filtering.

**Query Parameters**:
- `page`: Page number (default: 1)
- `page_size`: Items per page (default: 20, max: 100)
- `status_filter`: Filter by job status
- `sort_by`: Sort field (created_at, priority, progress)
- `sort_order`: Sort order (asc, desc)

**Response**: `200 OK`
```json
{
  "success": true,
  "jobs": [...],
  "total_count": 50,
  "page": 1,
  "page_size": 20,
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `DELETE /api/jobs/{job_id}`
Cancel a job.

**Response**: `200 OK`
```json
{
  "success": true,
  "message": "Job job-uuid-123 cancelled successfully",
  "job_id": "job-uuid-123",
  "status": "cancelled"
}
```

### File Upload

#### `POST /api/uploads/sessions`
Create upload session.

**Form Data**:
- `job_id`: Associated job ID
- `folder_name`: Comic folder name
- `total_files`: Number of files to upload
- `total_size_bytes`: Total upload size

**Response**: `201 Created`
```json
{
  "success": true,
  "upload_id": "upload-uuid-123",
  "job_id": "job-uuid-123",
  "folder_name": "Comic Chapter 1",
  "total_files": 20,
  "total_size_bytes": 52428800,
  "uploaded_files": 0,
  "uploaded_bytes": 0,
  "status": "active",
  "created_at": "2024-01-01T12:00:00Z",
  "expires_at": "2024-01-02T12:00:00Z",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `POST /api/uploads/{upload_id}/files`
Upload individual file.

**Form Data**:
- `file`: File to upload (multipart)

**Response**: `200 OK`
```json
{
  "success": true,
  "filename": "page001.jpg",
  "size_bytes": 2621440,
  "checksum": "sha256:def456...",
  "upload_path": "/temp/uploads/upload-uuid-123/page001.jpg",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `GET /api/uploads/{upload_id}/progress`
Get upload progress.

**Response**: `200 OK`
```json
{
  "success": true,
  "upload_id": "upload-uuid-123",
  "progress_percent": 75.0,
  "uploaded_files": 15,
  "total_files": 20,
  "uploaded_bytes": 39321600,
  "total_bytes": 52428800,
  "transfer_rate_mbps": 5.2,
  "estimated_completion": "2024-01-01T12:01:00Z",
  "timestamp": "2024-01-01T12:00:45Z"
}
```

### AI Models

#### `GET /api/models`
List available AI models.

**Response**: `200 OK`
```json
{
  "success": true,
  "models": [
    {
      "model_id": "llava-7b-q4",
      "name": "LLaVA 7B (Q4 Quantized)",
      "version": "1.5",
      "type": "llava",
      "quantization": "Q4_K_M",
      "size_mb": 4096,
      "vram_required_mb": 4096,
      "parameters": 7000000000,
      "capabilities": ["vision", "text", "conversation"],
      "is_loaded": true,
      "load_time_seconds": 2.5
    }
  ],
  "current_model": "llava-7b-q4",
  "total_vram_mb": 8192,
  "used_vram_mb": 4096,
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `POST /api/models/switch`
Switch AI model.

**Request Body**:
```json
{
  "model_id": "llava-13b-q4",
  "force_reload": false
}
```

**Response**: `200 OK`
```json
{
  "success": true,
  "model_id": "llava-13b-q4",
  "previous_model": "llava-7b-q4",
  "load_time_seconds": 3.2,
  "vram_usage_mb": 8192,
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### Chat System

#### `POST /api/chat`
Send chat message.

**Request Body**:
```json
{
  "message": "Tell me about the characters in this comic",
  "job_id": "job-uuid-123",
  "comic_context": "Chapter 1",
  "stream": false,
  "max_tokens": 1000,
  "temperature": 0.7
}
```

**Response**: `200 OK`
```json
{
  "success": true,
  "message": {
    "id": "msg-uuid-123",
    "role": "assistant",
    "content": "Based on the comic analysis, I can see several characters...",
    "timestamp": "2024-01-01T12:00:00Z",
    "context_comic": "Chapter 1",
    "attachments": [],
    "metadata": {}
  },
  "processing_time_seconds": 1.5,
  "model_info": {...},
  "context_used": ["comic_analysis"],
  "token_count": 150,
  "timestamp": "2024-01-01T12:00:00Z"
}
```

#### `GET /api/chat/{job_id}/history`
Get chat history.

**Query Parameters**:
- `limit`: Maximum messages to return (default: 50)
- `offset`: Pagination offset (default: 0)

**Response**: `200 OK`
```json
{
  "success": true,
  "messages": [...],
  "total_count": 25,
  "job_id": "job-uuid-123",
  "comic_context": "Chapter 1",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

## WebSocket Protocol

### Connection

Connect to: `ws://localhost:8888/ws/{device_id}`

Authentication is handled during the WebSocket handshake using query parameters or headers.

### Message Format

All WebSocket messages follow this base structure:

```json
{
  "event_type": "job.progress",
  "timestamp": "2024-01-01T12:00:00Z",
  "sequence_number": 123
}
```

### Event Types

#### `job.progress` - Job Progress Updates

```json
{
  "event_type": "job.progress",
  "job_id": "job-uuid-123",
  "progress": 45.5,
  "status": "processing",
  "current_task": "Analyzing page 9 of 20",
  "estimated_completion": "2024-01-01T12:01:30Z",
  "processing_speed": 0.8,
  "timestamp": "2024-01-01T12:00:45Z",
  "sequence_number": 123
}
```

#### `job.done` - Job Completion

```json
{
  "event_type": "job.done",
  "job_id": "job-uuid-123",
  "status": "completed",
  "results": {
    "job_id": "job-uuid-123",
    "comics": [...],
    "summary": "Analysis completed successfully",
    "total_processing_time_seconds": 45.2,
    "model_info": {...}
  },
  "processing_time_seconds": 45.2,
  "timestamp": "2024-01-01T12:01:30Z",
  "sequence_number": 124
}
```

#### `job.error` - Job Error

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
    "details": "CUDA out of memory: tried to allocate 2.00 GiB",
    "recovery_actions": [
      "Try a smaller model variant",
      "Reduce batch size",
      "Free up GPU memory"
    ],
    "timestamp": "2024-01-01T12:00:30Z"
  },
  "recovery_possible": true,
  "timestamp": "2024-01-01T12:00:30Z",
  "sequence_number": 125
}
```

#### `chat.delta` - Streaming Chat Response

```json
{
  "event_type": "chat.delta",
  "chat_id": "chat-uuid-123",
  "delta": "Based on the comic analysis, I can see",
  "is_complete": false,
  "token_count": 8,
  "timestamp": "2024-01-01T12:00:00Z",
  "sequence_number": 126
}
```

#### `system.status` - System Status Changes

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
    "capabilities": {...}
  },
  "change_reason": "Model switched to llava-13b-q4",
  "timestamp": "2024-01-01T12:00:00Z",
  "sequence_number": 127
}
```

### Client Messages

Clients can send these message types:

#### Ping
```json
{
  "type": "ping"
}
```

#### Acknowledgment
```json
{
  "type": "ack",
  "sequence_number": 123
}
```

#### Subscribe to Events
```json
{
  "type": "subscribe",
  "events": ["job.progress", "job.done", "job.error"]
}
```

## Error Handling

### Standardized Error Response

All errors follow this format:

```json
{
  "success": false,
  "error_code": "UNIQUE_ERROR_IDENTIFIER",
  "message": "Human-readable error description",
  "category": "validation|authentication|resource|network|processing|system",
  "retriable": true,
  "details": "Technical debugging information",
  "recovery_actions": [
    "Suggested action 1",
    "Suggested action 2"
  ],
  "timestamp": "2024-01-01T12:00:00Z",
  "request_id": "req-uuid-123"
}
```

### HTTP Status Codes

- `200 OK` - Success
- `201 Created` - Resource created
- `400 Bad Request` - Invalid request
- `401 Unauthorized` - Authentication required
- `403 Forbidden` - Access denied
- `404 Not Found` - Resource not found
- `409 Conflict` - Resource conflict
- `413 Payload Too Large` - File too large
- `429 Too Many Requests` - Rate limited
- `500 Internal Server Error` - Server error
- `503 Service Unavailable` - Service overloaded

### Common Error Codes

#### Authentication Errors
- `INVALID_PAIRING_CODE` - Invalid or expired pairing code
- `PAIRING_CODE_EXPIRED` - Pairing code has expired
- `PAIRING_CODE_USED` - Pairing code already used
- `DEVICE_ID_MISMATCH` - Device ID doesn't match
- `INVALID_TOKEN` - JWT token invalid or expired

#### Validation Errors
- `BATCH_SIZE_EXCEEDED` - Too many items in batch
- `INVALID_FILENAME` - File has invalid name
- `FILE_TOO_LARGE` - File exceeds size limit
- `DUPLICATE_FILE` - File already exists
- `INVALID_FORMAT` - Unsupported format

#### Resource Errors
- `INSUFFICIENT_VRAM` - Not enough GPU memory
- `GPU_MEMORY_ERROR` - GPU memory allocation failed
- `MODEL_NOT_FOUND` - AI model not available
- `STORAGE_FULL` - Insufficient storage space

#### Processing Errors
- `JOB_NOT_FOUND` - Job doesn't exist
- `JOB_NOT_CANCELLABLE` - Job cannot be cancelled
- `UPLOAD_FAILED` - File upload failed
- `PROCESSING_FAILED` - AI processing failed

## Rate Limiting

Rate limits are applied per device:

- **Authentication**: 10 requests per minute
- **Job Creation**: 5 requests per minute
- **File Upload**: 100 requests per minute
- **Chat Messages**: 30 requests per minute
- **General API**: 1000 requests per hour

Rate limit headers:
```
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1640995200
```

## Security Features

### Network Security
- LAN-only connections (configurable)
- CORS allowlist for mobile app domains
- Optional TLS with self-signed certificates
- Certificate pinning support

### Authentication Security
- Short-lived pairing codes (5 minutes)
- One-time use pairing codes
- JWT tokens with expiration
- Refresh token rotation
- Brute force protection

### Data Security
- File integrity validation (checksums)
- Automatic cleanup of temporary files
- Secure token storage
- Request/response logging (configurable)

## Performance Characteristics

### Expected Response Times
- Health check: < 50ms
- Authentication: < 200ms
- Job creation: < 500ms
- File upload: Depends on file size and network
- Chat response: 1-3 seconds
- WebSocket latency: < 500ms

### Throughput Limits
- Concurrent jobs: 1-2 (hardware dependent)
- File upload: 50MB/s (network dependent)
- WebSocket connections: 10 per device
- API requests: 1000/hour per device

## Backward Compatibility

### Version Support
- Current version (`/api/`) always maps to latest stable
- Explicit versions (`/v1/api/`) maintained for 2 major releases
- Deprecation notices provided 6 months before removal

### Breaking Changes
Breaking changes will result in a new API version. Examples:
- Removing required fields
- Changing response structure
- Modifying authentication flow
- Altering WebSocket message format

### Non-Breaking Changes
These changes can be made without version increment:
- Adding optional fields
- Adding new endpoints
- Adding new WebSocket event types
- Improving error messages
- Performance optimizations

## Development and Testing

### OpenAPI Specification
Complete OpenAPI 3.0 specification available at `/openapi.json`

### Interactive Documentation
- Swagger UI: `/docs`
- ReDoc: `/redoc`

### Testing Endpoints
Development builds include additional endpoints:
- `GET /debug/connections` - WebSocket connection info
- `GET /debug/jobs` - Internal job queue state
- `POST /debug/simulate-error` - Error simulation
- `GET /debug/metrics` - Performance metrics

These endpoints are disabled in production builds.