# WebSocket Reconnect Loop - Fixes Applied

## Vấn đề đã được giải quyết:
WebSocket reconnect liên tục mỗi ~5 giây do logic sai trong client-side React Native.

## Root Cause:
1. **WebSocket onclose handler sai logic**: Reconnect ngay cả khi code = 1000 (normal closure)
2. **establishRemoteConnection() được gọi nhiều lần**: Do connectionManager listeners trigger
3. **handleBackendRestart() false positive**: Detect restart mỗi lần fetchProvenance()
4. **Không check WebSocket state**: Không kiểm tra xem đã connected chưa trước khi reconnect

## Fixes đã áp dụng:

### ✅ 1. Fixed onclose handler (dòng 389-420)
**Trước:**
```typescript
if (event.code !== 1000 || this.connectionState !== RemoteConnectionState.DISCONNECTED) {
  this.scheduleReconnect();
}
```

**Sau:**
```typescript
const shouldReconnect = 
  event.code !== 1000 && 
  event.code !== 1001 &&
  this.connectionState !== RemoteConnectionState.DISCONNECTED;

if (shouldReconnect) {
  console.log('[RemoteAI] Abnormal closure detected, scheduling reconnect');
  this.scheduleReconnect();
} else {
  console.log('[RemoteAI] Normal closure or already disconnected, not reconnecting');
  if (event.code === 1000 && this.connectionState === RemoteConnectionState.READY) {
    this.updateConnectionState(RemoteConnectionState.DISCONNECTED);
  }
}
```

### ✅ 2. Fixed establishRemoteConnection() (dòng 227-232)
**Thêm check:**
```typescript
// Skip if already connected and WebSocket is open
if (this.connectionState === RemoteConnectionState.READY && 
    this.websocket?.readyState === WebSocket.OPEN) {
  console.log('[RemoteAI] Already connected with open WebSocket, skipping reconnect');
  return;
}
```

### ✅ 3. Fixed setupConnectionListener() (dòng 186-192)
**Trước:**
```typescript
if (status.isConnected && status.backend) {
  this.establishRemoteConnection();
}
```

**Sau:**
```typescript
if (status.isConnected && status.backend) {
  if (this.connectionState !== RemoteConnectionState.READY || 
      this.websocket?.readyState !== WebSocket.OPEN) {
    this.establishRemoteConnection();
  }
}
```

### ✅ 4. Fixed handleBackendRestart() (dòng 1684-1687)
**Thêm điều kiện:**
```typescript
if (currentProvenance && 
    currentProvenance.backend_id === newProvenance.backend_id &&
    this.connectionState === RemoteConnectionState.READY &&
    currentProvenance.transport === 'ws') { // Only if we had a WS connection before
```

## Kết quả mong đợi:
1. ✅ WebSocket không reconnect khi đóng với code 1000 (normal closure)
2. ✅ Không tạo multiple connection attempts khi đã connected
3. ✅ Không false positive backend restart detection
4. ✅ Connection state được quản lý chính xác

## Test:
Chạy app và kiểm tra logs:
- Không còn thấy "Attempting reconnect..." mỗi 5 giây
- WebSocket connection ổn định sau khi established
- Chỉ reconnect khi thực sự bị disconnect (code != 1000)

## Files đã sửa:
- `ComicReaderApp/services/RemoteAIService.ts`

## Vấn đề phụ còn lại:
1. **Rate limiting (429)** khi upload files - cần tăng rate limit hoặc implement retry với backoff
2. **GPU detection spam** - cần giảm frequency của hardware detection logs

Những vấn đề này không critical và có thể fix sau.