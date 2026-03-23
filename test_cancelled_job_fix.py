#!/usr/bin/env python3
"""
Test script to verify cancelled jobs are properly hidden from the queue.
"""

import requests
import json
import time

BASE_URL = "http://localhost:8888"

def test_cancelled_job_fix():
    """Test that cancelled jobs don't appear in the job list."""
    print("🧪 Testing cancelled job fix...")
    
    try:
        # 1. Check backend health
        print("\n1. Checking backend health...")
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code != 200:
            print(f"❌ Backend not healthy: {response.status_code}")
            return False
        print("✅ Backend is healthy")
        
        # 2. Get pairing status (need device token)
        print("\n2. Getting device token...")
        pairing_response = requests.get(f"{BASE_URL}/api/pairing/status", timeout=5)
        if pairing_response.status_code != 200:
            print(f"❌ Failed to get pairing status: {pairing_response.status_code}")
            return False
            
        pairing_data = pairing_response.json()
        if pairing_data.get("status") != "completed":
            print(f"❌ Device not paired: {pairing_data.get('status')}")
            return False
            
        token = pairing_data.get("device_token")
        if not token:
            print("❌ No device token found")
            return False
        print("✅ Got device token")
        
        # 3. Get current jobs list
        print("\n3. Getting current jobs list...")
        headers = {"Authorization": f"Bearer {token}"}
        jobs_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers, timeout=10)
        
        if jobs_response.status_code != 200:
            print(f"❌ Failed to get jobs: {jobs_response.status_code}")
            print(f"Error: {jobs_response.text}")
            return False
            
        jobs_data = jobs_response.json()
        jobs = jobs_data.get("jobs", [])
        print(f"✅ Found {len(jobs)} jobs")
        
        # 4. Check if any cancelled jobs are in the list
        cancelled_jobs = [job for job in jobs if job.get("status") == "cancelled"]
        
        if cancelled_jobs:
            print(f"❌ Found {len(cancelled_jobs)} cancelled jobs in the list!")
            print("Cancelled jobs:")
            for job in cancelled_jobs:
                print(f"  - Job {job.get('job_id', 'unknown')[:8]}: {job.get('status')}")
            return False
        else:
            print("✅ No cancelled jobs found in the list")
            
        # 5. Show job status breakdown
        print("\n4. Job status breakdown:")
        status_counts = {}
        for job in jobs:
            status = job.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
            
        for status, count in status_counts.items():
            print(f"  - {status}: {count} jobs")
            
        # 6. Test queue status endpoint
        print("\n5. Testing queue status endpoint...")
        queue_response = requests.get(f"{BASE_URL}/api/jobs/queue/status", headers=headers, timeout=10)
        
        if queue_response.status_code == 200:
            queue_data = queue_response.json()
            queue_status = queue_data.get("queue_status", {})
            print("✅ Queue status:")
            print(f"  - Total: {queue_status.get('total_jobs', 0)}")
            print(f"  - Queued: {queue_status.get('queued', 0)}")
            print(f"  - Processing: {queue_status.get('processing', 0)}")
            print(f"  - Completed: {queue_status.get('completed', 0)}")
            print(f"  - Failed: {queue_status.get('failed', 0)}")
            print(f"  - Cancelled: {queue_status.get('cancelled', 0)}")
        else:
            print(f"⚠️ Queue status failed: {queue_response.status_code}")
            
        print("\n✅ Cancelled job fix test completed successfully!")
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Network error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

if __name__ == "__main__":
    success = test_cancelled_job_fix()
    if success:
        print("\n🎉 All tests passed! Cancelled jobs are properly hidden.")
    else:
        print("\n💥 Tests failed! Check the issues above.")