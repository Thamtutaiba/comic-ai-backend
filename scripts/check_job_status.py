#!/usr/bin/env python3
"""Check the status of the created job."""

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
    
    response = requests.post("http://192.168.1.4:8888/api/pair", json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data["pairing_code"]
    
    # Complete pairing
    complete_request = {
        "pairingCode": pairing_code,
        "deviceName": "Test PC"
    }
    
    requests.post("http://192.168.1.4:8888/api/pair/complete", json=complete_request, timeout=10)
    
    # Get token
    status_request = {"pairingCode": pairing_code}
    response = requests.post("http://192.168.1.4:8888/api/pair/status", json=status_request, timeout=10)
    
    status_data = response.json()
    return status_data["authToken"]["token"]


def check_job_status():
    """Check the status of the created job."""
    print("🔍 Checking Job Status")
    print("=" * 30)
    
    # Get token
    token = get_token()
    print(f"✅ Got token: {token[:30]}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Check job status
    job_id = "98791885-13ae-40b7-9876-0d89126e0950"
    print(f"\n📋 Checking job: {job_id}")
    
    response = requests.get(
        f"http://192.168.1.4:8888/api/jobs/{job_id}",
        headers=headers,
        timeout=10
    )
    
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        job_data = response.json()
        print(f"✅ Job found!")
        print(f"   Status: {job_data.get('status', 'unknown')}")
        print(f"   Progress: {job_data.get('progress', 0)}%")
        print(f"   Created: {job_data.get('created_at', 'unknown')}")
        print(f"   Started: {job_data.get('started_at', 'not started')}")
        print(f"   Completed: {job_data.get('completed_at', 'not completed')}")
        print(f"   Error: {job_data.get('error_message', 'none')}")
        
        # Check comic folders
        comic_folders = job_data.get('comic_folders', [])
        print(f"   Comic Folders: {len(comic_folders)}")
        for i, folder in enumerate(comic_folders):
            print(f"     {i+1}. {folder.get('name', 'unknown')} ({folder.get('image_count', 0)} images)")
    else:
        print(f"❌ Error: {response.text}")


if __name__ == "__main__":
    check_job_status()