#!/usr/bin/env python3
"""Check the Android job status."""

import requests
import json
import time

def check_android_job():
    """Check the specific job from Android logs."""
    base_url = "http://192.168.2.45:8888"
    job_id = "d1c469ee-aff7-4bfc-8051-7f29731bfc19"  # From Android logs
    
    print(f"🔍 Checking Android Job: {job_id}")
    print("=" * 50)
    
    # Get authentication token (same as working test)
    print("\n1. Getting authentication token...")
    try:
        pairing_request = {
            "device_id": "test_android_job_check",
            "device_name": "Android Job Checker",
            "app_version": "1.0.0"
        }
        
        response = requests.post(f"{base_url}/api/pair", json=pairing_request, timeout=10)
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Android Job Checker PC"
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
    
    # Check the specific job
    print(f"\n2. Checking job {job_id}...")
    try:
        response = requests.get(f"{base_url}/api/jobs/{job_id}", headers=headers, timeout=10)
        
        if response.status_code == 200:
            job_data = response.json()
            print(f"   ✅ Job found!")
            print(f"   📊 Status: {job_data.get('status', 'unknown')}")
            print(f"   📈 Progress: {job_data.get('progress', 0)}%")
            print(f"   📅 Created: {job_data.get('created_at', 'unknown')}")
            print(f"   🚀 Started: {job_data.get('started_at', 'null')}")
            print(f"   ✅ Completed: {job_data.get('completed_at', 'null')}")
            print(f"   ❌ Error: {job_data.get('error_message', 'none')}")
            
            # Check comic folders
            folders = job_data.get("comic_folders", [])
            print(f"   📁 Comic Folders: {len(folders)} folders")
            
            if folders:
                first_folder = folders[0]
                print(f"   📂 First folder:")
                print(f"      Name: {first_folder.get('name', 'unknown')}")
                print(f"      Path: {first_folder.get('path', 'unknown')}")
                print(f"      Files: {first_folder.get('image_count', 0)}")
                print(f"      Size: {first_folder.get('total_size_bytes', 0)} bytes")
                print(f"      Upload ID: {first_folder.get('upload_session_id', 'none')}")
            
            return job_data.get('status') == 'completed'
            
        elif response.status_code == 404:
            print(f"   ❌ Job not found: {job_id}")
            return False
        else:
            print(f"   ❌ Job check failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ Error checking job: {e}")
        return False

if __name__ == "__main__":
    success = check_android_job()
    if success:
        print("\n🎉 Job completed successfully!")
    else:
        print("\n⚠️ Job is not completed yet or failed.")