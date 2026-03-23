#!/usr/bin/env python3
"""
Force sync Android app with backend by clearing inconsistent data
"""

import requests
import json

BASE_URL = "http://192.168.1.7:8888"

def force_android_sync():
    print("🔄 FORCE ANDROID SYNC")
    print("=" * 50)
    
    # 1. Verify backend is empty
    print("\n1. Checking backend database...")
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200:
            print("✅ Backend is running")
        else:
            print(f"❌ Backend issue: {response.status_code}")
            return
    except Exception as e:
        print(f"❌ Backend connection failed: {e}")
        return
    
    # 2. Send clear cache command via WebSocket debug
    print("\n2. Attempting to clear Android cache...")
    try:
        # Try to send clear cache command
        clear_response = requests.post(f"{BASE_URL}/api/debug/clear-mobile-cache", 
                                     json={"force": True})
        if clear_response.status_code == 200:
            print("✅ Clear cache command sent")
        else:
            print(f"⚠️ Clear cache failed: {clear_response.status_code}")
    except Exception as e:
        print(f"⚠️ Clear cache error: {e}")
    
    print("\n" + "=" * 50)
    print("📱 MANUAL SYNC INSTRUCTIONS:")
    print("Since backend has 0 jobs but Android shows 4 jobs:")
    print()
    print("OPTION 1 - Force refresh in app:")
    print("1. Go to Remote AI tab")
    print("2. Pull down to refresh")
    print("3. Jobs should disappear")
    print()
    print("OPTION 2 - Clear app data:")
    print("1. Android Settings > Apps > Comic Reader")
    print("2. Storage > Clear Data")
    print("3. Restart app and reconnect")
    print()
    print("OPTION 3 - Use debug clear (if available):")
    print("1. Look for 'Clear Pairing Data (Debug)' button")
    print("2. Tap it to reset connection")
    print()
    print("Expected result: Android should show 0 jobs (matching backend)")

if __name__ == "__main__":
    force_android_sync()