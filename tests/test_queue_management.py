#!/usr/bin/env python3
"""
Test script for job queue management APIs.
"""

import requests
import json
import sys
from pathlib import Path

# Configuration
BASE_URL = "http://192.168.2.45:8888"
DEVICE_ID = "test_device_queue_management"

def get_auth_token():
    """Get authentication token for testing."""
    try:
        # Try to pair device first
        pair_response = requests.post(f"{BASE_URL}/api/auth/pair", json={
            "device_id": DEVICE_ID,
            "device_name": "Queue Management Test Device",
            "device_type": "test"
        })
        
        if pair_response.status_code == 200:
            pair_data = pair_response.json()
            return pair_data.get("access_token")
        else:
            print(f"Failed to pair device: {pair_response.status_code}")
            print(pair_response.text)
            return None
            
    except Exception as e:
        print(f"Error getting auth token: {e}")
        return None

def test_queue_status(token):
    """Test queue status endpoint."""
    print("🔍 Testing queue status...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    try:
        response = requests.get(f"{BASE_URL}/api/jobs/queue/status", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Queue status retrieved successfully:")
            print(json.dumps(data, indent=2))
            return data
        else:
            print(f"❌ Failed to get queue status: {response.status_code}")
            print(response.text)
            return None
            
    except Exception as e:
        print(f"❌ Error getting queue status: {e}")
        return None

def test_create_dummy_jobs(token, count=3):
    """Create some dummy jobs for testing."""
    print(f"📝 Creating {count} dummy jobs...")
    
    headers = {"Authorization": f"Bearer {token}"}
    job_ids = []
    
    for i in range(count):
        try:
            # Create job using upload method (safer than direct paths)
            job_data = {
                "comic_folders": [f"test_folder_{i}"],
                "processing_options": {
                    "analysis_depth": "detailed",
                    "include_nsfw": False
                },
                "idempotency_key": f"test_job_{i}_{DEVICE_ID}",
                "priority": 5
            }
            
            response = requests.post(f"{BASE_URL}/api/jobs", json=job_data, headers=headers)
            
            if response.status_code == 200:
                job = response.json()
                job_ids.append(job["job_id"])
                print(f"✅ Created job {i+1}: {job['job_id']}")
            else:
                print(f"❌ Failed to create job {i+1}: {response.status_code}")
                print(response.text)
                
        except Exception as e:
            print(f"❌ Error creating job {i+1}: {e}")
    
    return job_ids

def test_delete_job_permanently(token, job_id):
    """Test permanent job deletion."""
    print(f"🗑️ Testing permanent deletion of job {job_id}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    try:
        response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}/permanent", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Job {job_id} deleted permanently:")
            print(json.dumps(data, indent=2))
            return True
        else:
            print(f"❌ Failed to delete job {job_id}: {response.status_code}")
            print(response.text)
            return False
            
    except Exception as e:
        print(f"❌ Error deleting job {job_id}: {e}")
        return False

def test_clear_queue(token, confirm=False):
    """Test queue clearing."""
    print("🧹 Testing queue clearing...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    try:
        params = {"confirm": "true"} if confirm else {}
        response = requests.delete(f"{BASE_URL}/api/jobs/queue/clear", headers=headers, params=params)
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Queue cleared successfully:")
            print(json.dumps(data, indent=2))
            return True
        else:
            print(f"❌ Failed to clear queue: {response.status_code}")
            print(response.text)
            return False
            
    except Exception as e:
        print(f"❌ Error clearing queue: {e}")
        return False

def test_list_jobs(token):
    """Test job listing."""
    print("📋 Testing job listing...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    try:
        response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Found {data['total_count']} jobs:")
            for job in data["jobs"]:
                print(f"  - {job['job_id']}: {job['status']} ({job['progress']}%)")
            return data["jobs"]
        else:
            print(f"❌ Failed to list jobs: {response.status_code}")
            print(response.text)
            return []
            
    except Exception as e:
        print(f"❌ Error listing jobs: {e}")
        return []

def main():
    """Run queue management tests."""
    print("🚀 Testing Job Queue Management APIs...")
    print()
    
    # Get authentication token
    token = get_auth_token()
    if not token:
        print("❌ Failed to get authentication token")
        sys.exit(1)
    
    print(f"✅ Got authentication token")
    print()
    
    try:
        # Test 1: Check initial queue status
        print("=" * 50)
        initial_status = test_queue_status(token)
        print()
        
        # Test 2: List existing jobs
        print("=" * 50)
        existing_jobs = test_list_jobs(token)
        print()
        
        # Test 3: Create some dummy jobs (if queue is empty)
        print("=" * 50)
        if not existing_jobs:
            job_ids = test_create_dummy_jobs(token, 3)
        else:
            job_ids = [job["job_id"] for job in existing_jobs[:3]]
            print(f"📝 Using existing jobs: {job_ids}")
        print()
        
        # Test 4: Check queue status after creating jobs
        print("=" * 50)
        updated_status = test_queue_status(token)
        print()
        
        # Test 5: Test permanent deletion of one job
        if job_ids:
            print("=" * 50)
            test_delete_job_permanently(token, job_ids[0])
            print()
        
        # Test 6: Check queue status after deletion
        print("=" * 50)
        after_delete_status = test_queue_status(token)
        print()
        
        # Test 7: Test queue clearing (with confirmation)
        print("=" * 50)
        print("⚠️ Testing queue clear without confirmation (should fail)...")
        test_clear_queue(token, confirm=False)
        print()
        
        print("⚠️ Testing queue clear with confirmation...")
        test_clear_queue(token, confirm=True)
        print()
        
        # Test 8: Final queue status
        print("=" * 50)
        final_status = test_queue_status(token)
        print()
        
        print("🎉 All queue management tests completed!")
        print()
        print("📊 Summary:")
        print(f"  - Initial jobs: {initial_status.get('queue_status', {}).get('total_jobs', 0) if initial_status else 0}")
        print(f"  - Final jobs: {final_status.get('queue_status', {}).get('total_jobs', 0) if final_status else 0}")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()