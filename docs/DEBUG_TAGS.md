# 🔍 Debug Tags Issue

## Vấn Đề
Advanced Search Modal không hiển thị đầy đủ tags.

## Debug Steps

### 1. Kiểm tra Console Logs
Khi mở app, bạn sẽ thấy các logs sau:

```
[useTagsService] Initializing...
[useTagsService] Auto loading tags...
[TagsService] getTags called, cache length: 0
[TagsService] Loading tags from storage...
[TagsService] Loaded from storage: X
[useTagsService] Loaded tags: X
[FolderList] serviceTags updated: X
```

### 2. Kiểm tra Tags trong Console
Mở Developer Console và chạy:

```javascript
// Kiểm tra TagsService
tagsService.getTags().then(tags => {
  console.log('TagsService tags:', tags);
  console.log('Count:', tags.length);
});

// Kiểm tra availableTags state
console.log('availableTags:', availableTags);
console.log('availableTags length:', availableTags.length);
```

### 3. Kiểm tra getAllTagsList()
```javascript
// Kiểm tra function gốc
import {getAllTagsList} from './utils/storage';
getAllTagsList().then(tags => {
  console.log('getAllTagsList result:', tags);
  console.log('Count:', tags.length);
});
```

## Possible Issues

### Issue 1: getAllTagsList() trả về empty
**Nguyên nhân:** Tags chưa được lưu vào storage
**Giải pháp:** Cần scan folders và build tags trước

### Issue 2: useTagsService không trigger
**Nguyên nhân:** Hook không được mount đúng
**Giải pháp:** Kiểm tra autoLoad flag

### Issue 3: serviceTags không sync vào availableTags
**Nguyên nhân:** useEffect không trigger
**Giải pháp:** Kiểm tra dependency array

### Issue 4: Multiple setAvailableTags conflicts
**Nguyên nhân:** Nhiều nơi gọi setAvailableTags cùng lúc
**Giải pháp:** Chỉ dùng TagsService

## Quick Fix

Nếu vẫn không hoạt động, thử fallback này:

```typescript
// Trong AdvancedSearchModal onShow
onShow={async () => {
  console.log('[Debug] AdvancedSearch onShow');
  console.log('[Debug] availableTags length:', availableTags.length);
  
  // Fallback: Load trực tiếp nếu availableTags empty
  if (availableTags.length === 0) {
    console.log('[Debug] availableTags empty, loading directly...');
    try {
      const tags = await getAllTagsList();
      console.log('[Debug] Loaded tags directly:', tags.length);
      setAvailableTags(tags);
    } catch (error) {
      console.error('[Debug] Error loading tags directly:', error);
    }
  }
}}
```

## Test Commands

```bash
# Kiểm tra files tồn tại
ls -la services/TagsService.ts
ls -la hooks/useTagsService.ts

# Kiểm tra imports
grep "import.*TagsService" components/FolderList/index.tsx
grep "useTagsService" components/FolderList/index.tsx
```

## Expected Behavior

1. App start → TagsService load tags từ storage
2. useTagsService hook → subscribe và set tags
3. FolderList → sync serviceTags vào availableTags
4. AdvancedSearchModal → hiển thị availableTags

## Debug Checklist

- [ ] Console logs hiển thị đúng
- [ ] TagsService.getTags() trả về tags
- [ ] useTagsService hook load tags
- [ ] serviceTags được sync vào availableTags
- [ ] AdvancedSearchModal nhận availableTags
- [ ] Tags hiển thị trong modal