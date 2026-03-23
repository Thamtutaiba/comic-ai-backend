#!/usr/bin/env python3
"""Test the complete endpoint specifically."""

import requests
import json

BASE_URL = "http://192.168.1.4:8888"

def get_token():
    """Get a valid token."""
    device_id = "test_device_123"
    
    # Initiate pairing
    pairing_request = {
        "device_id": device_id,
        "device_name": "Test Device",
        "app_version": "1.0.0"
    }
    
    response = requests.post(f"{BASE_URL}/api/pair", json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data["pairing_code"]
    
    # Complete pairing
    complete_request = {
        "pairingCode": pairing_code,
        "deviceName": "Test PC"
    }
    
    requests.post(f"{BASE_URL}/api/pair/complete", json=complete_request, timeout=10)
    
    # Get token
    status_request = {"pairingCode": pairing_code}
    response = requests.post(f"{BASE_URL}/api/pair/status", json=status_request, timeout=10)
    
    status_data = response.json()
    return status_data["authToken"]["token"]


def test_complete_endpoint():
    """Test the complete endpoint specifically."""
    print("🧪 Testing Complete Endpoint")
    print("=" * 40)
    
    # Get token
    token = get_token()
    print(f"✅ Got token: {token[:30]}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create upload session first
    print("\n📋 Creating upload session...")
    
    data = {
        "job_id": "test-job-123",
        "folder_name": "Test Folder",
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
    
    # Test different complete endpoint variations
    endpoints_to_test = [
        f"/api/uploads/{upload_id}/complete",
        f"/uploads/{upload_id}/complete",
        f"/api/uploads/sessions/{upload_id}/complete",
        f"/uploads/sessions/{upload_id}/complete"
    ]
    
    for endpoint in endpoints_to_test:
        print(f"\n🧪 Testing: {endpoint}")
        
        response = requests.post(
            f"{BASE_URL}{endpoint}",
            headers=headers,
            json={},
            timeout=10
        )
        
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            print(f"   ✅ SUCCESS: {response.json()}")
            break
        else:
            print(f"   ❌ Error: {response.text}")
    
    # Test with different HTTP methods
    print(f"\n🧪 Testing different HTTP methods on /api/uploads/{upload_id}/complete:")
    
    methods = ["GET", "PUT", "PATCH"]
    for method in methods:
        try:
            response = requests.request(
                method,
                f"{BASE_URL}/api/uploads/{upload_id}/complete",
                headers=headers,
                json={},
                timeout=10
            )
            print(f"   {method}: {response.status_code} - {response.text[:100]}")
        except Exception as e:
            print(f"   {method}: Error - {e}")


if __name__ == "__main__":
    test_complete_endpoint()