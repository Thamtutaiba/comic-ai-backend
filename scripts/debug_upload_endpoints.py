#!/usr/bin/env python3
"""Debug upload endpoints."""

import requests
import json

BASE_URL = "http://192.168.1.4:8888"

def get_token():
    """Get a valid token."""
    device_id = "debug_device_123"
    
    # Initiate pairing
    pairing_request = {
        "device_id": device_id,
        "device_name": "Debug Device",
        "app_version": "1.0.0"
    }
    
    response = requests.post(f"{BASE_URL}/api/pair", json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data["pairing_code"]
    
    # Complete pairing
    complete_request = {
        "pairingCode": pairing_code,
        "deviceName": "Debug PC"
    }
    
    requests.post(f"{BASE_URL}/api/pair/complete", json=complete_request, timeout=10)
    
    # Get token
    status_request = {"pairingCode": pairing_code}
    response = requests.post(f"{BASE_URL}/api/pair/status", json=status_request, timeout=10)
    
    status_data = response.json()
    return status_data["authToken"]["token"]


def debug_upload_flow():
    """Debug the upload flow step by step."""
    print("🔍 Debugging Upload Flow")
    print("=" * 50)
    
    # Get token
    token = get_token()
    print(f"✅ Got token: {token[:30]}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Step 1: Create upload session
    print("\n📋 Step 1: Creating upload session...")
    
    data = {
        "job_id": "debug-job-123",
        "folder_name": "Debug Folder",
        "total_files": 1,
        "total_size_bytes": 1000
    }
    
    response = requests.post(
        f"{BASE_URL}/api/uploads/sessions",
        headers=headers,
        data=data,
        timeout=10
    )
    
    if response.status_code != 200:
        print(f"❌ Upload session failed: {response.status_code}")
        print(f"Response: {response.text}")
        return
    
    session_data = response.json()
    upload_id = session_data['upload_id']
    print(f"✅ Upload session created: {upload_id}")
    
    # Step 2: Test progress endpoint
    print(f"\n📋 Step 2: Testing progress endpoint...")
    
    response = requests.get(
        f"{BASE_URL}/api/uploads/{upload_id}/progress",
        headers=headers,
        timeout=10
    )
    
    print(f"Progress endpoint status: {response.status_code}")
    if response.status_code == 200:
        progress = response.json()
        print(f"Progress: {progress}")
    else:
        print(f"Progress error: {response.text}")
    
    # Step 3: Test complete endpoint
    print(f"\n📋 Step 3: Testing complete endpoint...")
    
    response = requests.post(
        f"{BASE_URL}/api/uploads/{upload_id}/complete",
        headers=headers,
        json={},
        timeout=10
    )
    
    print(f"Complete endpoint status: {response.status_code}")
    if response.status_code == 200:
        complete_data = response.json()
        print(f"Complete response: {complete_data}")
    else:
        print(f"Complete error: {response.text}")
    
    # Step 4: Test files endpoint
    print(f"\n📋 Step 4: Testing files endpoint...")
    
    response = requests.get(
        f"{BASE_URL}/api/uploads/{upload_id}/files",
        headers=headers,
        timeout=10
    )
    
    print(f"Files endpoint status: {response.status_code}")
    if response.status_code == 200:
        files_data = response.json()
        print(f"Files response: {files_data}")
    else:
        print(f"Files error: {response.text}")
    
    # Step 5: Test cancel endpoint
    print(f"\n📋 Step 5: Testing cancel endpoint...")
    
    response = requests.delete(
        f"{BASE_URL}/api/uploads/{upload_id}",
        headers=headers,
        timeout=10
    )
    
    print(f"Cancel endpoint status: {response.status_code}")
    if response.status_code == 200:
        cancel_data = response.json()
        print(f"Cancel response: {cancel_data}")
    else:
        print(f"Cancel error: {response.text}")


if __name__ == "__main__":
    debug_upload_flow()