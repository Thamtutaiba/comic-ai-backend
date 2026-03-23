#!/usr/bin/env python3
"""
Test Android app fixes for job deletion and sync issues
"""

import requests
import json
import time

BASE_URL = "http://192.168.1.7:8888"

def test_android_fixes():
    print("🔍 TESTING ANDROID APP FIXES")
    print("=" * 50)
    
    # 1. Check backend health
    print("\n1. Checking backend health...")
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Backend healthy: {data['status']}")
            print(f"   Uptime: {data.get('uptime_seconds', 0):.1f}s")
        else:
            print(f"❌ Backend unhealthy: {response.status_code}")
            return
    except Exception as e:
        print(f"❌ Backend connection failed: {e}")
        return
    
    # 2. Check current jobs in backend
    print("\n2. Checking backend jobs...")
    try:
        # This endpoint might need auth, but let's try
        response = requests.get(f"{BASE_URL}/api/jobs")
        if response.status_code == 200:
            jobs = response.json()
            print(f"✅ Backend has {len(jobs)} jobs")
            for job in jobs[:3]:  # Show first 3
                print(f"   - {job.get('job_id', 'unknown')}: {job.get('status', 'unknown')}")
        elif response.status_code == 401:
            print("⚠️ Backend jobs require authentication (expected)")
        else:
            print(f"❌ Failed to get jobs: {response.status_code}")
    except Exception as e:
        print(f"❌ Jobs check failed: {e}")
    
    # 3. Test job deletion endpoint behavior
    print("\n3. Testing job deletion behavior...")
    fake_job_id = "00000000-0000-0000-0000-000000000000"
    
    try:
        response = requests.delete(f"{BASE_URL}/api/jobs/{fake_job_id}/permanent")
        print(f"Delete fake job: {response.status_code}")
        if response.status_code == 401:
            print("✅ Properly requires authentication")
        elif response.status_code == 404:
            print("✅ Returns 404 for non-existent job (correct)")
        else:
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"❌ Delete test failed: {e}")
    
    print("\n" + "=" * 50)
    print("📱 ANDROID APP TESTING GUIDE:")
    print("1. Open Android app and check Remote AI tab")
    print("2. Try to delete any old jobs - they should disappear")
    print("3. Check if jobs persist after app refresh")
    print("4. Try opening chat for completed jobs")
    print("5. Look for these log messages:")
    print("   - '[RemoteAI] Job X not found on backend, removing from local cache'")
    print("   - '[RemoteAIStore] Job X successfully removed and saved'")
    print("   - No 'getCurrentProvenance is not a function' errors")

if __name__ == "__main__":
    test_android_fixes()