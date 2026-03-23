# Complete Pairing & Connection Flow Analysis - ComicReaderApp

## 📋 Table of Contents
1. [Overview](#overview)
2. [Pairing Flow (6-Digit Code)](#pairing-flow)
3. [Backend API Endpoints](#backend-api-endpoints)
4. [WebSocket Connection](#websocket-connection)
5. [Image Upload Flow](#image-upload-flow)
6. [Component Architecture](#component-architecture)
7. [Connection Management](#connection-management)
8. [Error Handling](#error-handling)

---

## Overview

The ComicReaderApp uses a **two-stage pairing system**:
1. **Manual Backend Configuration** - User enters PC IP and Port
2. **Phone Pairing** - App generates 6-digit code, backend validates it
3. **Token Exchange** - Backend returns JWT token for authentication
4. **WebSocket Connection** - Real-time communication for job updates
5. **File Upload** - Images sent to backend for AI processing

---

## Pairing Flow (6-Digit Code)

### Stage 1: Manual Backend Configuration
**Component**: `ManualBackendConfig/index.tsx`

```
User Input:
  - IP Address (e.g., 192.168.1.7)
  - Port (e.g., 8888)
  ↓
Validation:
  - IP format check
  - Port range (1-65535)
  ↓
Callback: onSuccess(host, port)
```

### Stage 2: Phone Pairing Modal
**Component**: `PhonePairingModal/index.tsx`

```
Flow:
1. Modal opens with backend info (host:port)
2. App generates random 6-digit code
   - Code = Math.floor(100000 + Math.random() * 900000)
3. Display code to user with 5-minute timer
4. User manually enters code into PC backend
5. PC backend validates code
6. Backend returns JWT token
```

**Key Code**:
```typescript
// Generate 6-digit code
const code = Math.floor(100000 + Math.random() * 900000).toString();
setPairingCode(code);

// Timer: 5 minutes (300 seconds)
setTimeLeft(300);
const timer = setInterval(() => {
  setTimeLeft((prev) => prev <= 1 ? 0 : prev - 1);
}, 1000);
```

### Stage 3: Pairing Code Modal (Alternative)
**Component**: `PairingCodeModal/index.tsx`

```
Alternative Flow:
1. User manually enters 6-digit code from PC
2. Validation:
   - Must be exactly 6 digits
   - Only numeric characters
3. Send to backend: POST /api/pair/complete
4. Receive JWT token
```

---

## Backend API Endpoints

### 1. Get Pairing Code
**Endpoint**: `POST /api/pair`

**Request**:
```json
{
  "device_id": "mobile_1704067200000_abc123def",
  "device_name": "ComicReaderApp",
  "app_version": "1.0.0"
}
```

**Response**:
```json
{
  "pairingCode": "123456",
  "qrCodeData": "192.168.1.7:8888:123456",
  "expiresAt": "2024-01-01T12:05:00Z"
}
```

**Implementation**: `backendDiscovery.ts` - `getPairingInfo()`

### 2. Complete Pairing
**Endpoint**: `POST /api/pair/complete`

**Request**:
```json
{
  "pairingCode": "123456",
  "deviceName": "ComicReaderApp",
  "deviceType": "mobile"
}
```

**Response**:
```json
{
  "authToken": {
    "token": "eyJhbGciOiJIUzI1NiIs...",
    "deviceId": "mobile_1704067200000_abc123def",
    "backendId": "backend-uuid-123",
    "expiresAt": "2024-02-01T12:00:00Z"
  }
}
```

**Implementation**: `backendDiscovery.ts` - `completePairing()`

### 3. Health Check
**Endpoint**: `GET /health`

**Response**:
```json
{
  "status": "running",
  "version": "0.1.0",
  "capabilities": {
    "cuda_available": true,
    "gpu_name": "NVIDIA RTX 3050",
    "vram_total_mb": 8192
  }
}
```

**Implementation**: `connectionManager.ts` - `testConnection()`

---

## WebSocket Connection

### Connection Establishment

**Endpoint**: `ws://192.168.1.7:8888/ws/{device_id}`

**Flow**:
```
1. Mobile app connects to WebSocket
   URL: ws://backend.host:backend.port/ws/{deviceId}

2. Backend validates device_id against active sessions

3. Client sends "hello" message with token:
   {
     "type": "hello",
     "token": "eyJhbGciOiJIUzI1NiIs...",
     "last_ack_seq": 0
   }

4. Backend responds with "hello_ack"

5. Connection established - ready for messages
```

**Implementation**: `RemoteAIService.ts` - `connectWebSocket()`

### Message Types

#### Job Progress
```json
{
  "type": "job.progress",
  "job_id": "job-uuid-123",
  "progress": 45.5,
  "status": "processing",
  "current_task": "Analyzing page 9 of 20"
}
```

#### Job Completion
```json
{
  "type": "job.done",
  "job_id": "job-uuid-123",
  "status": "completed",
  "results": { /* analysis results */ }
}
```

#### Chat Delta (Streaming)
```json
{
  "type": "chat.delta",
  "chat_id": "chat-uuid-123",
  "delta": "Based on the comic...",
  "is_complete": false
}
```

#### System Status
```json
{
  "type": "system.status",
  "status": {
    "status": "running",
    "active_jobs": 2,
    "capabilities": { /* ... */ }
  }
}
```

**Implementation**: `RemoteAIService.ts` - `handleWebSocketMessage()`

### Heartbeat & Reconnection

```typescript
// Heartbeat every 30 seconds
private readonly HEARTBEAT_INTERVAL = 30000;

// Reconnection with exponential backoff
const reconnectDelays = [1000, 2000, 4000, 8000, 16000];
// Max 10 reconnection attempts
private readonly MAX_RECONNECT_ATTEMPTS = 10;
```

---

## Image Upload Flow

### Step 1: Create Upload Session
**Endpoint**: `POST /api/uploads/sessions`

**Request**:
```json
{
  "job_id": "job-uuid-123",
  "folder_name": "Comic Chapter 1",
  "total_files": 20,
  "total_size_bytes": 52428800
}
```

**Response**:
```json
{
  "upload_id": "upload-uuid-456",
  "job_id": "job-uuid-123",
  "folder_name": "Comic Chapter 1",
  "total_files": 20,
  "status": "active",
  "expires_at": "2024-01-01T13:00:00Z"
}
```

**Implementation**: `FileUploadService.ts` - `createUploadSession()`

### Step 2: Upload Files
**Endpoint**: `POST /api/uploads/{upload_id}/files`

**Request**: FormData with file

```typescript
const formData = new FormData();
formData.append('file', {
  uri: 'file:///storage/emulated/0/Comics/page1.jpg',
  name: 'page1.jpg',
  type: 'image/jpeg'
});
```

**Response**:
```json
{
  "success": true,
  "filename": "page1.jpg",
  "sizeBytes": 2621440,
  "checksum": "abc123def456",
  "uploadPath": "/uploads/upload-uuid-456/page1.jpg"
}
```

**Implementation**: `FileUploadService.ts` - `uploadFile()`

### Step 3: Complete Upload Session
**Endpoint**: `POST /api/uploads/{upload_id}/complete`

**Response**:
```json
{
  "success": true,
  "uploadId": "upload-uuid-456",
  "jobId": "job-uuid-123",
  "uploadedFiles": 20,
  "filePaths": ["/uploads/upload-uuid-456/page1.jpg", ...]
}
```

**Implementation**: `FileUploadService.ts` - `completeUploadSession()`

### Step 4: Create Job from Upload
**Endpoint**: `POST /api/jobs/from-upload?upload_id={upload_id}`

**Request**:
```json
{
  "processing_options": {
    "analysis_depth": "detailed",
    "language": "en",
    "include_nsfw": false,
    "max_characters": 10,
    "generate_embeddings": true
  },
  "idempotency_key": "job-uuid-123",
  "priority": 5
}
```

**Response**:
```json
{
  "job_id": "job-uuid-123",
  "status": "queued",
  "progress": 0,
  "created_at": "2024-01-01T12:00:00Z"
}
```

**Implementation**: `RemoteAIService.ts` - `submitJobWithUpload()`

---

## Component Architecture

### Component Hierarchy

```
EnhancedRemoteAIModal (Main Container)
├── ManualBackendConfig (Backend IP/Port Input)
├── PhonePairingModal (6-Digit Code Generation)
└── Tab Navigation
    ├── Status Tab (Connection Status)
    ├── Config Tab (Backend Configuration)
    └── Analysis Tab (Comic Analysis)

RemoteAIModal (Alternative UI)
├── ManualBackendConfig
└── Status Display

PairingCodeModal (Alternative Pairing)
└── Manual Code Entry
```

### Data Flow

```
User Input (IP:Port)
    ↓
ManualBackendConfig
    ↓
PhonePairingModal (generates 6-digit code)
    ↓
backendDiscoveryService.completePairing()
    ↓
connectionManager.connect()
    ↓
RemoteAIService.establishRemoteConnection()
    ↓
WebSocket Connected ✅
    ↓
Ready for Job Submission
```

---

## Connection Management

### ConnectionManager Class
**File**: `utils/connectionManager.ts`

**Responsibilities**:
- Store active connection (backend + auth token)
- Test connection health
- Manage reconnection attempts
- Persist connection to AsyncStorage
- Notify listeners of connection changes

**Key Methods**:
```typescript
connect(backend, authToken): Promise<boolean>
disconnect(): Promise<void>
getConnectionStatus(): ConnectionStatus
addStatusListener(listener): void
forceReconnect(): Promise<boolean>
```

**Connection Status**:
```typescript
interface ConnectionStatus {
  isConnected: boolean;
  backend: PCBackend | null;
  authToken: AuthToken | null;
  lastConnected: Date | null;
  reconnectAttempts: number;
  error: string | null;
}
```

### RemoteAIService Class
**File**: `services/RemoteAIService.ts`

**Responsibilities**:
- Establish WebSocket connection
- Handle real-time messages
- Submit jobs with file uploads
- Manage circuit breaker for failures
- Track connection state

**Connection States**:
```typescript
enum RemoteConnectionState {
  DISCONNECTED = 'disconnected',
  CONNECTING = 'connecting',
  READY = 'ready',
  ERROR = 'error'
}
```

**Key Methods**:
```typescript
initialize(): Promise<void>
establishRemoteConnection(): Promise<void>
submitJob(folders, options): Promise<RemoteJob>
disconnect(): Promise<void>
refreshConnection(): Promise<void>
```

---

## Error Handling

### Error Types

```typescript
enum RemoteErrorType {
  NETWORK = 'network',
  BACKEND = 'backend',
  PROCESSING = 'processing',
  AUTHENTICATION = 'authentication'
}
```

### Retry Logic

**HTTP Requests**:
- Max retries: 3
- Base delay: 1000ms
- Exponential backoff: delay * 2^attempt

**WebSocket Reconnection**:
- Max attempts: 10
- Interval: 5 seconds
- Exponential backoff: 1s, 2s, 4s, 8s, 16s

**File Upload**:
- Max retries: 3 per file
- Rate limiting: 300ms between files
- Handles 429 (Too Many Requests)

### Circuit Breaker

```typescript
private readonly circuitConfig = {
  failureThreshold: 5,      // Open after 5 failures
  resetTimeout: 60000,      // Reset after 1 minute
  monitoringPeriod: 300000  // Monitor last 5 minutes
};
```

---

## Key Files Summary

| File | Purpose |
|------|---------|
| `components/ManualBackendConfig/index.tsx` | Backend IP/Port input |
| `components/PhonePairingModal/index.tsx` | 6-digit code generation |
| `components/PairingCodeModal/index.tsx` | Manual code entry |
| `components/EnhancedRemoteAIModal/index.tsx` | Main UI container |
| `components/RemoteAIModal/index.tsx` | Alternative UI |
| `utils/backendDiscovery.ts` | Backend discovery & pairing |
| `utils/connectionManager.ts` | Connection lifecycle |
| `services/RemoteAIService.ts` | WebSocket & job management |
| `services/FileUploadService.ts` | File upload handling |
| `stores/RemoteAIStore.ts` | State persistence |

---

## Testing Checklist

- [ ] Manual backend configuration works
- [ ] 6-digit code generates correctly
- [ ] Pairing code expires after 5 minutes
- [ ] JWT token received and stored
- [ ] WebSocket connection established
- [ ] Heartbeat keeps connection alive
- [ ] Reconnection works after network loss
- [ ] File upload with progress tracking
- [ ] Job status updates via WebSocket
- [ ] Error messages display correctly
- [ ] Token refresh works
- [ ] Multiple reconnection attempts work

