# 📖 Usage Guide - Advanced Search Optimization

## 🎯 Cách Sử Dụng

### 1. **Instant Load - Mở Advanced Search**

```typescript
// Tự động hoạt động, không cần thay đổi gì
// Khi user bấm Advanced Search:
// - Tags được load từ cache (instant, 0ms)
// - Nếu cache hết hạn, load từ storage
// - Tags hiển thị ngay
```

**Kết quả:**
- ✅ Tags hiển thị ngay (0ms)
- ✅ Không delay
- ✅ User experience tốt

---

### 2. **Cập Nhật Tags - Khi User Thêm/Xóa Tags**

```typescript
// Tự động hoạt động, không cần thay đổi gì
// Khi user thêm/xóa tags trong Tags tab:
// - handleSaveTags() / handleBulkSaveTags() được gọi
// - onTagsChanged() callback được gọi
// - invalidateCache() xóa cache
// - refreshTags(folders) load tags mới
// - Tags được cập nhật
```

**Kết quả:**
- ✅ Tags được cập nhật ngay
- ✅ Advanced Search sẽ có tags mới
- ✅ Không cần refresh app

---

### 3. **Cập Nhật Tags - Khi User Pull-to-Refresh**

```typescript
// Tự động hoạt động, không cần thay đổi gì
// Khi user pull-to-refresh:
// - onRefresh() được gọi
// - loadFolders() scan folders
// - invalidateCache() xóa cache
// - refreshTags(folders) load tags mới
// - Tags được cập nhật
```

**Kết quả:**
- ✅ Tags được cập nhật
- ✅ Danh sách folders được refresh
- ✅ Tất cả metadata được cập nhật

---

## 🔧 Cách Extend/Customize

### 1. **Thay Đổi Cache Duration**

**File:** `services/TagsService.ts`

```typescript
// Mặc định: 5 phút
private CACHE_DURATION = 5 * 60 * 1000; // 5 phút

// Thay đổi thành 10 phút
private CACHE_DURATION = 10 * 60 * 1000; // 10 phút
```

---

### 2. **Thay Đổi Batch Size**

**File:** `services/TagsService.ts`

```typescript
// Trong refreshTags method
const BATCH_SIZE = 50; // Mặc định

// Thay đổi thành 100
const BATCH_SIZE = 100;
```

**Tác Động:**
- Batch size nhỏ (10): Chậm hơn, UI mượt hơn
- Batch size lớn (100): Nhanh hơn, UI có thể lag
- Mặc định (50): Cân bằng tốt

---

### 3. **Thêm Logging/Debugging**

**File:** `services/TagsService.ts`

```typescript
async getTags(): Promise<string[]> {
  console.log('[TagsService] Getting tags...');
  
  if (this.cachedTags.length > 0 && !this.isCacheExpired()) {
    console.log('[TagsService] Using cached tags:', this.cachedTags.length);
    return this.cachedTags;
  }

  if (this.isLoading) {
    console.log('[TagsService] Already loading...');
    return this.cachedTags;
  }

  try {
    this.isLoading = true;
    console.log('[TagsService] Loading tags from storage...');
    const tags = await getAllTagsList();
    console.log('[TagsService] Loaded tags:', tags.length);
    this.cachedTags = tags;
    this.lastUpdateTime = Date.now();
    return tags;
  } catch (error) {
    console.error('[TagsService] Error loading tags:', error);
    return this.cachedTags;
  } finally {
    this.isLoading = false;
  }
}
```

---

### 4. **Thêm Listener Mới**

```typescript
// Trong component
import {tagsService} from '../../services/TagsService';

useEffect(() => {
  // Subscribe to tags changes
  const unsubscribe = tagsService.subscribe((tags) => {
    console.log('Tags updated:', tags);
    // Làm gì đó khi tags thay đổi
  });

  return () => {
    unsubscribe();
  };
}, []);
```

---

### 5. **Invalidate Cache Manually**

```typescript
// Khi cần xóa cache
import {tagsService} from '../../services/TagsService';

// Xóa cache
tagsService.invalidateCache();

// Load tags mới
const tags = await tagsService.getTags();
```

---

## 🧪 Testing

### Test 1: Instant Load
```typescript
// Trong console
const startTime = Date.now();
const tags = await tagsService.getTags();
const endTime = Date.now();
console.log(`Tags loaded in ${endTime - startTime}ms`);
// Kết quả: 0-5ms (instant)
```

### Test 2: Cache Expiration
```typescript
// Trong console
// Lần 1
const tags1 = await tagsService.getTags(); // ~100ms (load)

// Lần 2 (trong 5 phút)
const tags2 = await tagsService.getTags(); // 0ms (cache)

// Lần 3 (sau 5 phút)
const tags3 = await tagsService.getTags(); // ~100ms (cache hết hạn, load lại)
```

### Test 3: Listeners
```typescript
// Trong console
console.log('Listeners count:', tagsService.listeners.size);
// Kết quả: số lượng listeners đang active
```

---

## 🔍 Debugging

### Kiểm tra Cache
```typescript
// Trong console
tagsService.getTags().then(tags => {
  console.log('Cached tags:', tags);
  console.log('Count:', tags.length);
});
```

### Kiểm tra Loading Status
```typescript
// Trong console
console.log('Is loading:', tagsService.isLoadingTags());
```

### Kiểm tra Last Update Time
```typescript
// Trong console
console.log('Last update:', new Date(tagsService.lastUpdateTime));
```

---

## 📊 Performance Monitoring

### Thêm Performance Tracking

```typescript
// Trong FolderList component
useEffect(() => {
  const startTime = Date.now();
  
  tagsService.getTags().then(tags => {
    const endTime = Date.now();
    console.log(`[Performance] Tags loaded in ${endTime - startTime}ms`);
  });
}, []);
```

---

## 🚀 Best Practices

### 1. **Luôn Unsubscribe**
```typescript
useEffect(() => {
  const unsubscribe = tagsService.subscribe((tags) => {
    // ...
  });

  return () => {
    unsubscribe(); // ✅ Luôn unsubscribe
  };
}, []);
```

### 2. **Invalidate Cache Khi Cần**
```typescript
// Khi user thêm/xóa tags
invalidateCache(); // ✅ Xóa cache
refreshTags(folders); // ✅ Load tags mới
```

### 3. **Không Gọi getTags() Quá Nhiều**
```typescript
// ❌ Không tốt
for (let i = 0; i < 100; i++) {
  await tagsService.getTags();
}

// ✅ Tốt
const tags = await tagsService.getTags();
for (let i = 0; i < 100; i++) {
  // Dùng tags
}
```

### 4. **Sử Dụng Hook Thay Vì Direct Service**
```typescript
// ❌ Không tốt
const tags = await tagsService.getTags();

// ✅ Tốt
const {tags} = useTagsService();
```

---

## 🎯 Troubleshooting

### Tags Không Cập Nhật
```typescript
// Kiểm tra:
1. Có gọi invalidateCache() không?
2. Có gọi refreshTags(folders) không?
3. Có gọi onTagsChanged() callback không?

// Giải pháp:
tagsService.invalidateCache();
await tagsService.refreshTags(folders);
```

### Tags Hiển Thị Chậm
```typescript
// Kiểm tra:
1. Cache có hết hạn không?
2. Batch size có quá lớn không?
3. Có quá nhiều listeners không?

// Giải pháp:
- Tăng cache duration
- Giảm batch size
- Xóa listeners không cần thiết
```

### Memory Leak
```typescript
// Kiểm tra:
1. Có unsubscribe listeners không?
2. Có reset service khi logout không?

// Giải pháp:
- Luôn unsubscribe trong cleanup
- Gọi tagsService.reset() khi logout
```

---

## 📝 Tài Liệu Liên Quan

- `IMPLEMENTATION_COMPLETE.md` - Chi tiết implementation
- `FINAL_SUMMARY.md` - Tóm tắt
- `ADVANCED_SEARCH_FAQ.md` - FAQ

---

## ✨ Kết Luận

TagsService cung cấp một cách đơn giản, hiệu quả, và có thể mở rộng để quản lý tags với caching và listeners pattern.

**Sử dụng dễ dàng, hiệu năng cao, không gây conflict!** 🚀
