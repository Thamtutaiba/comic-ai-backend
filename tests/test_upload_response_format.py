#!/usr/bin/env python3
"""Test upload response format to debug Android issue."""

import requests
import json

BASE_URL = "http://192.168.1.4:8888"

def get_token():
    """Get a valid token."""
    device_id = "test_response_format_123"
    
    # Initiate pairing
    pairing_request = {
        "device_id": device_id,
        "device_name": "Test Response Format",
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


def test_upload_response_format():
    """Test the exact response format from upload session creation."""
    print("🔍 Testing Upload Response Format")
    print("=" * 50)
    
    # Get token
    token = get_token()
    print(f"✅ Got token")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create upload session
    print("\n📋 Creating upload session...")
    
    data = {
        "job_id": "test-response-format-123",
        "folder_name": "Test Response Format",
        "total_files": 1,
        "total_size_bytes": 1000
    }
    
    response = requests.post(
        f"{BASE_URL}/api/uploads/sessions",
        headers=headers,
        data=data,
        timeout=10
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Headers: {dict(response.headers)}")
    
    if response.status_code == 200:
        response_data = response.json()
        print(f"\n📊 Response Data:")
        print(json.dumps(response_data, indent=2))
        
        print(f"\n🔍 Field Analysis:")
        for key, value in response_data.items():
            print(f"   {key}: {value} (type: {type(value).__name__})")
        
        # Test specific fields
        upload_id_fields = ['upload_id', 'uploadId', 'id']
        print(f"\n🎯 Upload ID Fields:")
        for field in upload_id_fields:
            if field in response_data:
                print(f"   ✅ {field}: {response_data[field]}")
            else:
                print(f"   ❌ {field}: NOT FOUND")
        
        return response_data
    else:
        print(f"❌ Failed: {response.text}")
        return None


if __name__ == "__main__":
    test_upload_response_format()