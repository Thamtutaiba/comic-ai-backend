#!/usr/bin/env python3
"""Test upload endpoints directly."""

import requests

BASE_URL = "http://192.168.1.4:8888"

def test_endpoints():
    """Test upload endpoints directly."""
    
    # Test with invalid token to see if endpoint exists
    headers = {"Authorization": "Bearer invalid-token"}
    
    print("Testing upload endpoints...")
    
    # Test complete endpoint
    response = requests.post(
        f"{BASE_URL}/api/uploads/test-id/complete",
        headers=headers,
        json={},
        timeout=10
    )
    
    print(f"Complete endpoint: {response.status_code}")
    print(f"Response: {response.text}")
    
    # Test progress endpoint
    response = requests.get(
        f"{BASE_URL}/api/uploads/test-id/progress",
        headers=headers,
        timeout=10
    )
    
    print(f"Progress endpoint: {response.status_code}")
    print(f"Response: {response.text}")
    
    # Test sessions endpoint
    response = requests.post(
        f"{BASE_URL}/api/uploads/sessions",
        headers=headers,
        data={"job_id": "test", "folder_name": "test", "total_files": 1, "total_size_bytes": 100},
        timeout=10
    )
    
    print(f"Sessions endpoint: {response.status_code}")
    print(f"Response: {response.text}")

if __name__ == "__main__":
    test_endpoints()