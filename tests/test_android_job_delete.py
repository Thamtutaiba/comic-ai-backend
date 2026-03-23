#!/usr/bin/env python3
"""
Test deleting the specific job ID from Android app logs
"""

import requests
import json

BASE_URL = "http://192.168.1.7:8888"

def test_android_job_delete():
    print("🔍 TESTING ANDROID JOB DELETE")
    print("=" * 50)
    
    # Job IDs from Android app logs
    job_ids = [
        "98ee2214-0001-4351-9367-df415a417ee5",
        "46d2a8c2-e788-4861-b48b-371fb3a0a9ad"
    ]
    
    # Test without auth first (should get 401)
    print("\n1. Testing without authentication...")
    for job_id in job_ids:
        try:
            response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}/permanent")
            print(f"Job {job_id}: Status {response.status_code}")
            if response.status_code != 401:
                print(f"Response: {response.text}")
        except Exception as e:
            print(f"Error testing {job_id}: {e}")
    
    print("\n✅ Test completed - check if 404 changed to 200 with idempotent behavior")

if __name__ == "__main__":
    test_android_job_delete()