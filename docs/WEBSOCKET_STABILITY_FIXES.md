# WebSocket Stability Fixes

## Issues Fixed

### 1. WebSocket Connection "Flapping" (Critical)
**Problem**: WebSocket disconnecting/reconnecting every 1-2 seconds with code 1000 (normal closure)

**Root Causes**:
- Race condition in hello handshake - client sending hello before WebSocket fully open
- No connection attempt throttling leading to spam reconnections
- Server closing connections too aggressively due to timeout/ping issues
- **NEW**: Server-side errors in post-handshake processing causing immediate disconnection

**Fixes Applied**:

#### Client-side (RemoteAIService.ts):
- **Added connection attempt throttling**: Exponential backoff with max 30s delay
- **Fixed hello race condition**: Added 100ms delay after WebSocket open before sending hello
- **Improved connection state management**: Added connection attempt tracking
- **Enhanced close code logging**: Better debugging of why connections close
- **Increased heartbeat interval**: From 30s to 45s to reduce server load
- **Better reconnect logic**: Only reconnect if not intentionally disconnected

#### Server-side (websocket.py):
- **Increased stale connection timeout**: From 2 minutes to 5 minutes
- **Added connection timeout handling**: 120s timeout for message receive (increased from 60s)
- **Improved error handling**: Don't close with error codes unless real error
- **Enhanced logging**: Better connection lifecycle logging
- **Increased maintenance interval**: From 30s to 60s
- **NEW: Robust post-handshake error handling**: Event replay failures don't disconnect connection
- **NEW: Better message send error handling**: Send failures don't immediately disconnect
- **NEW: Non-critical operation isolation**: System status and event replay failures are non-fatal

### 2. GPU Detection Spam (Performance)
**Problem**: Backend spamming GPU detection logs due to health endpoint creating new detector instances

**Fix Applied**:
- **Fixed health endpoint**: Use global detector instance instead of creating new ones
- **Leverages existing caching**: 60-second cache in HardwareDetector already implemented

### 3. Rate Limiting Improvements (Upload Stability)
**Problem**: 429 rate limit errors during file uploads

**Fixes Applied**:
- **Exponential backoff retry**: 1s, 2s, 4s delays for rate limit errors
- **Increased upload delay**: From 200ms to 300ms between files
- **Smart retry logic**: Only retry on rate limit errors, not other failures
- **Better error detection**: Detect 429 errors in various formats

## Expected Results

### WebSocket Stability:
- ✅ Connections should stay open for minutes/hours instead of seconds
- ✅ No more "hello when WebSocket not open" race conditions
- ✅ Reduced connection spam and server load
- ✅ Better error reporting and debugging
- ✅ **NEW**: Server-side errors don't cause immediate disconnection
- ✅ **NEW**: Non-critical operations (event replay, system status) are fault-tolerant

### Upload Reliability:
- ✅ Fewer 429 rate limit errors
- ✅ Automatic retry on rate limits
- ✅ More predictable upload timing

### Backend Performance:
- ✅ Reduced GPU detection spam in logs
- ✅ Better resource utilization
- ✅ Cached hardware detection results

## Testing Recommendations

1. **Monitor WebSocket connection duration**: Should stay connected for extended periods
2. **Check close codes**: Should see fewer code 1000 closures
3. **Upload large batches**: Test with 10+ files to verify rate limiting works
4. **Backend logs**: Should see less GPU detection spam
5. **Connection recovery**: Test network interruption recovery
6. **Error resilience**: Test with database/event system issues

## Key Configuration Changes

- WebSocket heartbeat: 30s → 45s
- Stale connection timeout: 2min → 5min
- Upload delay: 200ms → 300ms
- Connection maintenance: 30s → 60s
- **NEW**: WebSocket receive timeout: 60s → 120s
- Added exponential backoff for reconnections
- Added 100ms delay before hello handshake
- **NEW**: Non-fatal error handling for post-handshake operations

## Files Modified

1. `ComicReaderApp/services/RemoteAIService.ts` - WebSocket client fixes
2. `pc-backend/app/websocket.py` - WebSocket server stability + **NEW error handling**
3. `pc-backend/app/api/health.py` - GPU detection caching fix
4. `ComicReaderApp/services/FileUploadService.ts` - Upload rate limiting

## Additional Server-Side Fixes

The new server-side fixes specifically address the **immediate disconnection after system.status** issue by:

1. **Isolating non-critical operations**: Event replay and system status failures don't break the connection
2. **Better error recovery**: Send failures are logged but don't immediately disconnect
3. **Increased timeouts**: More lenient timing for message processing
4. **Robust handshake**: Each step of the handshake has individual error handling

These fixes should resolve the "WebSocket flapping" issue where connections were being closed immediately after successful handshake completion.