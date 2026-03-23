# ❓ Câu Hỏi Thường Gặp - Advanced Search Optimization

## Q1: Tại sao Advanced Search chậm?

**A:** Vì code cũ dùng **vòng lặp tuần tự** để đọc metadata từ 1000+ folders:

```typescript
// ❌ Cũ - Tuần tự
for (const folder of folders) {
  await readMetadataFile(folder.path);  // Đợi folder 1
  // Xong folder 1, mới đến folder 2
  // ...
  // Tổng: 1000 × 5ms = 5 giây
}
```

---

## Q2: Giải Pháp 1 (Instant) có vấn đề gì không?

**A:** Không, nó hoàn toàn an toàn:

```typescript
// ✅ Mới - Instant
if (availableTags.length === 0) {
  const tags = await getAllTagsList();
  setAvailableTags(tags);
}
// availableTags đã được load khi app startup
// Không cần load lại
```

**Khi nào tags được cập nhật:**
- ✅ Khi app khởi động
- ✅ Khi user thêm/xóa tags
- ✅ Khi user refresh danh sách
- ❌ Không cập nhật mỗi lần mở modal (nhưng instant)

---

## Q3: Nếu user thêm tags mới, sao không hiển thị?

**A:** Tags mới sẽ hiển thị khi:
1. User thêm tags trong TagManager
2. TagManager gọi `setAvailableTags()` để update
3. Lần tiếp theo mở Advanced Search, tags mới sẽ có

Nếu muốn cập nhật ngay, dùng **Giải Pháp 2** (Batch Processing):

```typescript
onShow={async () => {
  const {loadTags} = useAvailableTags();
  const tags = await loadTags(folders);  // Load mới
  setAvailableTags(tags);
}}
```

---

## Q4: Giải Pháp 2 (Batch) nhanh bao nhiêu?

**A:** Nhanh **50x** so với vòng lặp:

```
Vòng lặp: 1000 × 5ms = 5000ms = 5 giây
Batch:    1000 ÷ 50 × 5ms = 100ms

Cải thiện: 5000ms ÷ 100ms = 50x nhanh
```

---

## Q5: Tôi nên dùng Giải Pháp 1 hay 2?

**A:** Tùy vào nhu cầu:

| Nhu Cầu | Giải Pháp | Thời Gian |
|--------|----------|----------|
| Instant, không cần cập nhật | 1 | 0ms |
| Cập nhật mỗi lần mở | 2 | 100ms |
| Cân bằng tốt | 3 | 0ms + background |

**Khuyến nghị:** Dùng **Giải Pháp 1** cho hầu hết trường hợp

---

## Q6: Giải Pháp 3 (Cache) là gì?

**A:** Cache tags trong 5 phút, sau đó load lại:

```typescript
const [tagsLastUpdated, setTagsLastUpdated] = useState<number>(0);

onShow={async () => {
  const now = Date.now();
  const CACHE_DURATION = 5 * 60 * 1000; // 5 phút
  
  // Nếu cache còn hiệu lực, dùng cache (instant)
  if (availableTags.length > 0 && (now - tagsLastUpdated) < CACHE_DURATION) {
    return;
  }
  
  // Nếu cache hết hạn, load lại (100ms)
  const tags = await loadTags(folders);
  setAvailableTags(tags);
  setTagsLastUpdated(now);
}}
```

**Kết quả:**
- Lần 1: 100ms (load)
- Lần 2-5: 0ms (cache)
- Lần 6: 100ms (cache hết hạn, load lại)

---

## Q7: Có ảnh hưởng đến performance khác không?

**A:** Không, chỉ ảnh hưởng đến Advanced Search Modal:

- ✅ App startup: Không thay đổi
- ✅ Folder list: Không thay đổi
- ✅ Tag filtering: Không thay đổi
- ✅ Chỉ Advanced Search Modal: Nhanh hơn

---

## Q8: Tôi có thể rollback không?

**A:** Có, rất dễ:

```typescript
// Để rollback, thay đổi onShow callback thành:
onShow={async () => {
  // Dùng code cũ (vòng lặp tuần tự)
  const allTagsSet = new Set<string>();
  for (const folder of folders) {
    const metadata = await readMetadataFile(folder.path);
    if (metadata?.tags) {
      metadata.tags.forEach(tag => allTagsSet.add(tag));
    }
  }
  const tagsArray = Array.from(allTagsSet).sort();
  setAvailableTags(tagsArray);
}}
```

Nhưng **không khuyến nghị** vì sẽ chậm lại.

---

## Q9: Có thể tối ưu thêm không?

**A:** Có, có thể tối ưu các nơi khác:

1. **ReadingStatistics** - `loadTagStatistics()` cũng dùng vòng lặp
2. **TagManager** - Batch size có thể tăng lên
3. **Database** - Có thể cache tags trong DB

Nhưng **Advanced Search** đã tối ưu rồi.

---

## Q10: Tại sao không cache tags vào AsyncStorage?

**A:** Vì:
- ❌ AsyncStorage chậm (I/O)
- ❌ Cần serialize/deserialize
- ✅ State (availableTags) nhanh hơn
- ✅ Đã load khi app startup

Nếu muốn persist tags, có thể dùng database.

---

## Q11: Có thể dùng Giải Pháp 2 cho tất cả modals không?

**A:** Có, hook `useAvailableTags` có thể dùng ở:
- Advanced Search Modal
- Tag Manager
- Bulk Tag Modal
- Bất kỳ nơi nào cần load tags

```typescript
import {useAvailableTags} from '../hooks/useAvailableTags';

const {loadTags} = useAvailableTags();
const tags = await loadTags(folders);
```

---

## Q12: Có thể test performance không?

**A:** Có, thêm code này vào onShow callback:

```typescript
onShow={async () => {
  const startTime = Date.now();
  
  // Giải Pháp 1
  if (availableTags.length === 0) {
    const tags = await getAllTagsList();
    setAvailableTags(tags);
  }
  
  const endTime = Date.now();
  console.log(`Tags loaded in ${endTime - startTime}ms`);
}}
```

**Kết quả:**
- Giải Pháp 1: 0-5ms
- Giải Pháp 2: 100-150ms
- Vòng lặp cũ: 5000ms+

---

## Q13: Có thể disable Advanced Search không?

**A:** Có, nhưng không khuyến nghị. Nếu muốn:

```typescript
// Ẩn Advanced Search button
{/* <TouchableOpacity onPress={() => setShowAdvancedSearch(true)}>
  <Icon name="search" />
</TouchableOpacity> */}
```

---

## Q14: Có thể dùng Giải Pháp 2 mà không cần hook không?

**A:** Có, copy code trực tiếp:

```typescript
onShow={async () => {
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
  } catch (error) {
    const tags = await getAllTagsList();
    setAvailableTags(tags);
  }
}}
```

---

## Q15: Tôi nên chọn giải pháp nào?

**A:** Dựa vào ưu tiên:

| Ưu Tiên | Giải Pháp | Lý Do |
|--------|----------|------|
| **Speed** | 1 | Instant (0ms) |
| **Freshness** | 2 | Cập nhật mỗi lần (100ms) |
| **Balance** | 3 | Instant + background (0ms + 100ms) |

**Khuyến nghị:** **Giải Pháp 1** cho hầu hết trường hợp ✅

---

## 📞 Cần Giúp?

Xem các tài liệu:
- `ADVANCED_SEARCH_FIX_SUMMARY.md` - Tóm tắt
- `ADVANCED_SEARCH_OPTIMIZATION_GUIDE.md` - Hướng dẫn
- `PERFORMANCE_COMPARISON.md` - So sánh chi tiết
- `ADVANCED_SEARCH_PERFORMANCE_ANALYSIS.md` - Phân tích sâu
