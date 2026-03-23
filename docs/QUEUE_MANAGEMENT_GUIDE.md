# Job Queue Management Guide 📋

## Hiện trạng Queue System

Hiện tại job queue hoạt động theo cơ chế **FIFO (First In, First Out)** với **1 worker duy nhất**:

- ✅ **AI xử lý tuần tự**: Phải hoàn thành truyện này mới làm truyện tiếp theo
- ⏳ **Jobs khác đều ở 0%**: Đang chờ trong queue
- 🔄 **Không song song**: Tránh SQLite locking issues

## Current Queue Status

Từ database check:
```
📊 Job Statistics:
  ❌ failed      :   2 jobs
  🔄 processing  :   1 jobs  
  ⏳ queued      :   6 jobs
  📝 Total jobs: 9
```

**Vấn đề**: Job đang processing có thể bị stuck (0% progress, no current_task)

## Queue Management APIs 🛠️

### 1. Check Queue Status
```bash
GET /api/jobs/queue/status
```

**Response:**
```json
{
  "success": true,
  "queue_status": {
    "total_jobs": 9,
    "queued": 6,
    "processing": 1,
    "completed": 0,
    "failed": 2,
    "cancelled": 0,
    "current_processing_job": {
      "job_id": "b3e2b62f-45b4-4e3c-b160-ec2fd0fed183",
      "progress": 0.0,
      "current_task": null,
      "started_at": null
    },
    "queue_position": {
      "07c0b404-...": 1,
      "2041c4cf-...": 2,
      "79b846fd-...": 3
    },
    "estimated_wait_time_minutes": 30
  }
}
```

### 2. Delete Specific Job Permanently
```bash
DELETE /api/jobs/{job_id}/permanent
Authorization: Bearer {token}
```

**Features:**
- ✅ Xóa hoàn toàn khỏi database
- ✅ Cleanup associated data (folders, images, events)
- ✅ Cannot delete currently processing jobs
- ✅ Broadcast deletion event

### 3. Clear Entire Queue
```bash
DELETE /api/jobs/queue/clear?confirm=true
Authorization: Bearer {token}
```

**Features:**
- ✅ Xóa tất cả jobs có status 'queued'
- ✅ Không ảnh hưởng job đang processing
- ✅ Requires confirmation parameter
- ✅ Returns deletion statistics

### 4. List Jobs with Queue Position
```bash
GET /api/jobs?page_size=50
Authorization: Bearer {token}
```

## Usage Examples 📝

### Via API (Backend Running)

1. **Get auth token:**
```bash
curl -X POST 'http://192.168.2.45:8888/api/auth/pair' \
  -H 'Content-Type: application/json' \
  -d '{
    "device_id": "your_device_id",
    "device_name": "Your Device",
    "device_type": "mobile"
  }'
```

2. **Check queue status:**
```bash
curl 'http://192.168.2.45:8888/api/jobs/queue/status' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

3. **Delete specific job:**
```bash
curl -X DELETE 'http://192.168.2.45:8888/api/jobs/JOB_ID/permanent' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

4. **Clear entire queue:**
```bash
curl -X DELETE 'http://192.168.2.45:8888/api/jobs/queue/clear?confirm=true' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

### Via Scripts (Direct Database)

**⚠️ WARNING: Stop backend first!**

1. **Check current queue:**
```bash
python check_database_queue.py
```

2. **Clear queue directly:**
```bash
python clear_job_queue_direct.py
```

## Recommended Actions 🎯

### Immediate Fix (Clear Stuck Queue)

1. **Stop backend** (Ctrl+C)
2. **Clear queue directly:**
   ```bash
   python clear_job_queue_direct.py
   ```
3. **Restart backend:**
   ```bash
   cd pc-backend && python -m app.main
   ```

### Long-term Improvements

1. **Add job timeout mechanism**
2. **Add job cancellation during processing**
3. **Add parallel processing for different devices**
4. **Add job priority system**
5. **Add automatic stuck job detection**

## Mobile App Integration 📱

The mobile app should add these UI features:

### Queue Status Screen
```typescript
// Show current queue position
const queueStatus = await api.getQueueStatus();
console.log(`Your job is #${queueStatus.queue_position[jobId]} in queue`);
console.log(`Estimated wait: ${queueStatus.estimated_wait_time_minutes} minutes`);
```

### Job Management Actions
```typescript
// Delete job permanently
await api.deleteJobPermanently(jobId);

// Clear entire queue
await api.clearQueue(confirm: true);
```

### Queue Status Indicators
- 🔄 **Processing**: Show progress bar + current task
- ⏳ **Queued**: Show queue position + estimated wait time
- ✅ **Completed**: Show results
- ❌ **Failed**: Show error + retry option
- 🗑️ **Delete button**: For each job

## Technical Details 🔧

### Database Schema
```sql
-- Jobs table has all necessary fields
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,  -- 'queued', 'processing', 'completed', 'failed', 'cancelled'
    progress REAL DEFAULT 0.0,
    current_task TEXT,
    progress_message TEXT,  -- New field added
    -- ... other fields
);
```

### Queue Processing Logic
1. **Worker claims next job** (ORDER BY created_at ASC)
2. **Updates status** to 'processing'
3. **Processes job** with progress updates
4. **Updates status** to 'completed' or 'failed'
5. **Next job** is automatically claimed

### Error Handling
- **SQLite locking**: Fixed by using 1 worker
- **Stuck jobs**: Can be detected by timeout
- **Failed jobs**: Remain in database for debugging
- **Cancelled jobs**: Can be deleted permanently

## Monitoring Commands 📊

```bash
# Quick status check
python check_database_queue.py

# Full API test
python test_queue_management.py

# Clear stuck queue
python clear_job_queue_direct.py
```

---

**🎉 With these tools, you now have full control over your job queue!**

The mobile app can show users exactly where they are in the queue and let them manage their jobs effectively.