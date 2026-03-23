#!/usr/bin/env python3
"""Test job creation directly to see if it goes to database."""

import requests
import json
import time

def test_job_creation():
    """Test job creation and check if it goes to database."""
    base_url = "http://192.168.2.45:8888"
    
    print("🧪 Direct Job Creation Test")
    print("=" * 50)
    
    # Get token first
    print("\n1. Getting authentication token...")
    try:
        pairing_request = {
            "device_id": "direct_test_device",
            "device_name": "Direct Test Device",
            "app_version": "1.0.0"
        }
        
        response = requests.post(f"{base_url}/api/pair", json=pairing_request, timeout=10)
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Direct Test PC"
        }
        
        requests.post(f"{base_url}/api/pair/complete", json=complete_request, timeout=10)
        time.sleep(1)
        
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{base_url}/api/pair/status", json=status_request, timeout=10)
        
        status_data = response.json()
        token = status_data["authToken"]["token"]
        print(f"   ✅ Got token: {token[:30]}...")
        
    except Exception as e:
        print(f"   ❌ Authentication failed: {e}")
        return False
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Test job creation
    print("\n2. Creating job...")
    try:
        job_request = {
            "comic_folders": [{
                "name": "Direct Test Folder",
                "image_count": 3,
                "total_size_bytes": 500000,
                "folder_hash": "direct_test_hash"
            }],
            "processing_options": {
                "analysis_depth": "basic",
                "language": "en",
                "include_nsfw": False,
                "max_characters": 5
            },
            "priority": 3
        }
        
        response = requests.post(
            f"{base_url}/api/jobs",
            json=job_request,
            headers=headers,
            timeout=10
        )
        
        print(f"   📊 Status Code: {response.status_code}")
        print(f"   📋 Response: {response.text}")
        
        if response.status_code == 200:
            job_data = response.json()
            job_id = job_data["job_id"]
            print(f"   ✅ Job created: {job_id}")
            print(f"   📊 Status: {job_data['status']}")
            print(f"   📈 Progress: {job_data['progress']}%")
            
            # Test getting the job back
            print("\n3. Getting job back...")
            get_response = requests.get(
                f"{base_url}/api/jobs/{job_id}",
                headers=headers,
                timeout=10
            )
            
            print(f"   📊 Get Status Code: {get_response.status_code}")
            if get_response.status_code == 200:
                get_data = get_response.json()
                print(f"   ✅ Job retrieved: {get_data['job_id']}")
                print(f"   📊 Status: {get_data['status']}")
            else:
                print(f"   ❌ Get job failed: {get_response.text}")
            
            # Test listing jobs
            print("\n4. Listing jobs...")
            list_response = requests.get(
                f"{base_url}/api/jobs",
                headers=headers,
                timeout=10
            )
            
            print(f"   📊 List Status Code: {list_response.status_code}")
            if list_response.status_code == 200:
                list_data = list_response.json()
                jobs = list_data.get('jobs', [])
                print(f"   ✅ Found {len(jobs)} jobs")
                for job in jobs:
                    print(f"     🔹 {job['job_id'][:8]}... - {job['status']} ({job['progress']}%)")
            else:
                print(f"   ❌ List jobs failed: {list_response.text}")
            
            return True
        else:
            print(f"   ❌ Job creation failed")
            return False
            
    except Exception as e:
        print(f"   ❌ Job creation error: {e}")
        return False

if __name__ == "__main__":
    success = test_job_creation()
    print("\n" + "=" * 50)
    if success:
        print("✅ Direct job creation test PASSED!")
    else:
        print("❌ Direct job creation test FAILED!")