#!/usr/bin/env python3
"""List all jobs for the device."""

import requests
import json

def get_token():
    """Get a valid token."""
    device_id = "test_device_123"
    
    # Initiate pairing
    pairing_request = {
        "device_id": device_id,
        "device_name": "Test Device",
        "app_version": "1.0.0"
    }
    
    response = requests.post("http://192.168.2.45:8888/api/pair", json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data["pairing_code"]
    
    # Complete pairing
    complete_request = {
        "pairingCode": pairing_code,
        "deviceName": "Test PC"
    }
    
    requests.post("http://192.168.2.45:8888/api/pair/complete", json=complete_request, timeout=10)
    
    # Get token
    status_request = {"pairingCode": pairing_code}
    response = requests.post("http://192.168.2.45:8888/api/pair/status", json=status_request, timeout=10)
    
    status_data = response.json()
    return status_data["authToken"]["token"]


def list_jobs():
    """List all jobs for the device."""
    print("📋 Listing Jobs")
    print("=" * 20)
    
    # Get token
    token = get_token()
    print(f"✅ Got token: {token[:30]}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # List jobs
    response = requests.get(
        "http://192.168.2.45:8888/api/jobs",
        headers=headers,
        timeout=10
    )
    
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        jobs_data = response.json()
        jobs = jobs_data.get('jobs', [])
        total_count = jobs_data.get('total_count', 0)
        
        print(f"✅ Found {total_count} jobs")
        
        if jobs:
            for i, job in enumerate(jobs):
                print(f"\n📋 Job {i+1}:")
                print(f"   ID: {job.get('job_id', 'unknown')}")
                print(f"   Status: {job.get('status', 'unknown')}")
                print(f"   Progress: {job.get('progress', 0)}%")
                print(f"   Created: {job.get('created_at', 'unknown')}")
                print(f"   Started: {job.get('started_at', 'not started')}")
                print(f"   Error: {job.get('error_message', 'none')}")
                
                # Check comic folders
                comic_folders = job.get('comic_folders', [])
                print(f"   Folders: {len(comic_folders)}")
                for j, folder in enumerate(comic_folders):
                    print(f"     {j+1}. {folder.get('name', 'unknown')} ({folder.get('image_count', 0)} images)")
        else:
            print("📭 No jobs found for this device")
    else:
        print(f"❌ Error: {response.text}")


if __name__ == "__main__":
    list_jobs()