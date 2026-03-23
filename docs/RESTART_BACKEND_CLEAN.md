# Restart Backend Clean

## Vấn đề hiện tại:
1. **WebSocket spam receive errors**: Server cố gắng đọc từ connection đã đóng
2. **Event replay spam**: 33 events được replay mỗi lần connect gây lag
3. **Connection loop**: Client reconnect quá nhanh

## Fixes đã áp dụng:

### Server-side:
1. **Fix WebSocket receive loop**: Kiểm tra connection state trước khi receive
2. **Giảm event replay spam**: 
   - Skip replay cho new connections (last_ack_seq = 0)
   - Giới hạn tối đa 5 events
   - Thêm delay 100ms giữa các events
3. **Better disconnect detection**: Detect disconnect errors và exit loop cleanly

### Client-side:
1. **Slower reconnect**: Tăng base delay từ 1s → 2s, max từ 30s → 60s
2. **More jitter**: Tăng jitter từ 2s → 3s để tránh thundering herd

## Để test:

1. **Restart backend server** để áp dụng fixes
2. **Clear logs** để dễ debug
3. **Test WebSocket connection** - should stay connected longer
4. **Monitor job processing** cho job `b4a47326-3a0e-4bb9-9ca8-d3f99a24b47c`

## Expected results:
- ✅ Ít spam logs hơn
- ✅ WebSocket connections ổn định hơn  
- ✅ Không còn "Cannot call receive" errors
- ✅ Event replay chỉ khi cần thiết
- ✅ Job processing có thể hoàn thành

## Commands to run:
```bash
# Stop backend
Ctrl+C

# Restart backend  
python run_server.py

# Monitor logs for improvements
```

Sau khi restart, WebSocket connection pattern should be:
```
Connect → Handshake → System Status → Stay Connected (no immediate disconnect)
```

Instead of the current:
```
Connect → Handshake → System Status → Immediate Disconnect → Spam Reconnect
```