# 🧹 Clear Android App Data - Step by Step

## Method 1: Android Settings
1. **Open Android Settings**
2. **Apps & notifications** (or just "Apps")
3. **Find "Comic Reader App"** (or your app name)
4. **Tap on the app**
5. **Storage & cache**
6. **Clear Storage** (this clears everything)
7. **Restart the app**
8. **Reconnect to PC backend**

## Method 2: Long Press App Icon
1. **Long press** the app icon on home screen
2. **App info** (or "i" icon)
3. **Storage**
4. **Clear data**

## Method 3: In-App Reset (if available)
Look for these buttons in the app:
- "Clear Pairing Data"
- "Reset Connection" 
- "Clear Cache"
- "Debug Reset"

## Expected Result:
- App shows 0 jobs (matching backend)
- Need to reconnect to PC backend
- All local data cleared

## Why This Works:
- Clears local SQLite database
- Forces fresh sync with backend
- Removes inconsistent cached data