#!/usr/bin/env python3
"""Test new endpoint."""

import requests

BASE_URL = "http://192.168.1.4:8888"

def test_new_endpoint():
    """Test the new test endpoint."""
    
    # Test new endpoint
    response = requests.get(f"{BASE_URL}/api/uploads/test-123/test", timeout=10)
    
    print(f"Test endpoint status: {response.status_code}")
    print(f"Response: {response.text}")
    
    # Test complete endpoint again
    response = requests.post(f"{BASE_URL}/api/uploads/test-123/complete", timeout=10)
    
    print(f"Complete endpoint status: {response.status_code}")
    print(f"Response: {response.text}")

if __name__ == "__main__":
    test_new_endpoint()