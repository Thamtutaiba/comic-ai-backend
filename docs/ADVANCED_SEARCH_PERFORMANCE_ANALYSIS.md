# Phân Tích Hiệu Năng - Advanced Search Modal

## 🔴 Vấn Đề Hiện Tại

Mỗi lần mở app, khi bấm vào "Advanced Search", nó tốn **rất nhiều thời gian** để load tags. Nguyên nhân chính:

### 1. **Logic Load Tags Hiện Tại (Vấn Đề)**

```typescript
// File: FolderList/index.tsx - onShow callback
onShow={async () => {
  const allTagsSet = new Set<string>();
  
  // ❌ VÒNG LẶP TUẦN TỰ - Đọc từng folder một
  for (const folder of folders) {
    try {
      const metadata = await readMetadataFile(folder.path);
      if (metadata?.tags && Array.isArray(metadata.tags)) {
        metadata.tags.forEach(tag => allTagsSet.add(tag));
      }
    } catch {
      continue;
    }
  }
  
  const tagsArray = Array.from(allTagsSet).sort();
  setAvailableTags(tagsArray);
}}
```

### 2. **Các Vấn Đề Cụ Thể**

| Vấn Đề | Tác Động | Giải Pháp |
|--------|---------|----------|
| **Vòng lặp tuần tự** | Nếu có 1000 folders, phải đợi 1000 lần đọc file liên tiếp | Dùng `Promise.all()` + batch processing |
| **Đọc file metadata mỗi lần** | Mỗi lần mở modal lại đọc lại từ disk | Cache tags vào state/AsyncStorage |
| **Không có batch processing** | Tất cả I/O operations chạy tuần tự | Batch 50-100 folders mỗi lần |
| **availableTags đã có sẵn** | Đã load tags khi app khởi động, nhưng lại load lại | Dùng `availableTags` state thay vì load lại |

## 📊 So Sánh Hiệu Năng

### Hiện Tại (Vòng lặp tuần tự)
```
1000 folders × 5ms/folder = 5000ms = 5 giây ⏱️
```

### Với Batch Processing (Promise.all)
```
1000 folders ÷ 50 batch × 5ms = 100ms = 0.1 giây ⚡
```

### Với Caching (Không load lại)
```
Instant = 0ms 🚀
```

## ✅ Giải Pháp Đề Xuất

### Giải Pháp 1: **Dùng availableTags Đã Có Sẵn** (Nhanh nhất)

```typescript
onShow={async () => {
  // ✅ availableTags đã được load khi app khởi động
  // Không cần load lại, chỉ cần dùng state hiện tại
  // Nếu availableTags trống, mới load
  if (availableTags.length === 0) {
    const tags = await getAllTagsList();
    setAvailableTags(tags);
  }
}}
```

**Ưu điểm:**
- Instant (0ms)
- Không cần I/O
- Dùng data đã có sẵn

**Nhược điểm:**
- Nếu user thêm tags mới, phải refresh

---

### Giải Pháp 2: **Batch Processing + Parallel Loading** (Cân bằng)

```typescript
onShow={async () => {
  try {
    const allTagsSet = new Set<string>();
    const BATCH_SIZE = 50; // Đọc 50 folders cùng lúc
    
    // ✅ Batch processing với Promise.all
    for (let i = 0; i < folders.length; i += BATCH_SIZE) {
      const batch = folders.slice(i, i + BATCH_SIZE);
      
      const results = await Promise.all(
        batch.map(folder =>
          readMetadataFile(folder.path)
            .then(metadata => {
              if (metadata?.tags) {
                metadata.tags.forEach(tag => allTagsSet.add(tag));
              }
            })
            .catch(() => {}) // Bỏ qua lỗi
        )
      );
      
      // Delay nhỏ giữa các batch để không block UI
      if (i + BATCH_SIZE < folders.length) {
        await new Promise(resolve => setTimeout(resolve, 10));
      }
    }
    
    const tagsArray = Array.from(allTagsSet).sort();
    setAvailableTags(tagsArray);
  } catch (error) {
    const tags = await getAllTagsList();
    setAvailableTags(tags);
  }
}}
```

**Ưu điểm:**
- Nhanh hơn 50x (5s → 100ms)
- Không block UI
- Luôn cập nhật tags mới nhất

**Nhược điểm:**
- Vẫn cần I/O

---

### Giải Pháp 3: **Cache + Lazy Update** (Tối ưu nhất)

```typescript
// State mới
const [availableTagsLastUpdated, setAvailableTagsLastUpdated] = useState<number>(0);

onShow={async () => {
  // ✅ Nếu tags được load < 5 phút, dùng cache
  const now = Date.now();
  const CACHE_DURATION = 5 * 60 * 1000; // 5 phút
  
  if (availableTags.length > 0 && (now - availableTagsLastUpdated) < CACHE_DURATION) {
    // Dùng cache, không load lại
    return;
  }
  
  // Nếu cache hết hạn, load lại trong background
  try {
    const allTagsSet = new Set<string>();
    const BATCH_SIZE = 50;
    
    for (let i = 0; i < folders.length; i += BATCH_SIZE) {
      const batch = folders.slice(i, i + BATCH_SIZE);
      
      await Promise.all(
        batch.map(folder =>
          readMetadataFile(folder.path)
            .then(metadata => {
              if (metadata?.tags) {
                metadata.tags.forEach(tag => allTagsSet.add(tag));
              }
            })
            .catch(() => {})
        )
      );
      
      if (i + BATCH_SIZE < folders.length) {
        await new Promise(resolve => setTimeout(resolve, 10));
      }
    }
    
    const tagsArray = Array.from(allTagsSet).sort();
    setAvailableTags(tagsArray);
    setAvailableTagsLastUpdated(now);
  } catch (error) {
    const tags = await getAllTagsList();
    setAvailableTags(tags);
  }
}}
```

**Ưu điểm:**
- Instant khi cache còn hiệu lực
- Cập nhật background khi cache hết hạn
- Không block UI

---

## 🎯 Khuyến Nghị

### Ngắn hạn (Nhanh nhất)
**Dùng Giải Pháp 1** - Chỉ cần thay đổi 5 dòng code, instant load

### Trung hạn (Cân bằng)
**Dùng Giải Pháp 2** - Batch processing, nhanh 50x

### Dài hạn (Tối ưu)
**Dùng Giải Pháp 3** - Cache + lazy update, instant + background refresh

---

## 📝 Thêm Vào State

```typescript
// Thêm vào FolderList component
const [availableTagsLastUpdated, setAvailableTagsLastUpdated] = useState<number>(0);
```

---

## 🔍 Các Nơi Khác Cần Cải Thiện

1. **syncAndUpdateFolders()** - Load metadata batch size 20, có thể tăng lên 50
2. **loadFolders()** - Batch size 50, có thể tối ưu thêm
3. **ReadingStatistics** - `loadTagStatistics()` cũng dùng vòng lặp tuần tự

---

## 📊 Kết Quả Dự Kiến

| Giải Pháp | Thời Gian | Cải Thiện |
|-----------|-----------|----------|
| Hiện tại | 5 giây | Baseline |
| Giải Pháp 1 | 0ms | **∞x nhanh** |
| Giải Pháp 2 | 100ms | **50x nhanh** |
| Giải Pháp 3 | 0ms (cache) | **∞x nhanh** |
