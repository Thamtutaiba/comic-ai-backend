#!/usr/bin/env python3
"""
Test script to debug and fix the permanent delete issue.
"""

import requests
import json
import sys

# Use localhost since backend is running locally
BASE_URL = "http://localhost:8888"

def get_auth_token():
    """Get authentication token through pairing flow."""
    try:
        device_id = "test-device-permanent-delete"
        
        # Step 1: Initiate pairing
        pair_response = requests.post(f"{BASE_URL}/api/pair", json={
            "device_id": device_id,
            "device_name": "Test Device for Delete Fix",
            "device_type": "pc",
            "app_version": "1.0.0"
        }, timeout=10)
        
        if pair_response.status_code != 200:
            print(f"❌ Pairing initiation failed: {pair_response.status_code}")
            print(f"Response: {pair_response.text}")
            return None
        
        pair_data = pair_response.json()
        pairing_code = pair_data["pairing_code"]
        print(f"✅ Pairing code: {pairing_code}")
        
        # Step 2: Complete pairing
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Test PC for Delete Fix"
        }
        
        complete_response = requests.post(f"{BASE_URL}/api/pair/complete", 
                                        json=complete_request, 
                                        timeout=10)
        
        if complete_response.status_code != 200:
            print(f"❌ Pairing completion failed: {complete_response.status_code}")
            return None
        
        # Step 3: Get token
        import time
        time.sleep(1)  # Wait for pairing to complete
        
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{BASE_URL}/api/pair/status", 
                               json=status_request, 
                               timeout=10)
        
        if response.status_code != 200:
            print(f"❌ Token retrieval failed: {response.status_code}")
            return None
        
        status_data = response.json()
        if status_data.get("status") != "completed":
            print(f"❌ Pairing not completed: {status_data}")
            return None
        
        token = status_data.get("authToken", {}).get("token")
        if token:
            print(f"✅ Got auth token")
            return token
        else:
            print(f"❌ No token in response: {status_data}")
            return None
            
    except Exception as e:
        print(f"❌ Auth error: {e}")
        return None

def create_test_job(token):
    """Create a test job for deletion."""
    headers = {"Authorization": f"Bearer {token}"}
    
    job_data = {
        "comic_folders": ["test_folder_for_deletion"],
        "processing_options": {
            "extract_text": True,
            "generate_summary": False,
            "language": "en"
        },
        "priority": 1
    }
    
    try:
        response = requests.post(f"{BASE_URL}/api/jobs", 
                               json=job_data, 
                               headers=headers, 
                               timeout=10)
        
        if response.status_code in [200, 201]:
            job_info = response.json()
            print(f"✅ Test job created: {job_info['job_id']}")
            return job_info['job_id']
        else:
            print(f"❌ Job creation failed: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Job creation error: {e}")
        return None

def test_permanent_delete(token, job_id):
    """Test permanent deletion and capture the exact error."""
    headers = {"Authorization": f"Bearer {token}"}
    
    print(f"\n🗑️ Testing permanent deletion of job: {job_id}")
    
    try:
        response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}/permanent", 
                                 headers=headers, 
                                 timeout=10)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ Permanent deletion successful!")
            return True
        else:
            print(f"❌ Permanent deletion failed with status {response.status_code}")
            
            # Try to parse the error details
            try:
                error_data = response.json()
                print(f"Error Details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Raw error response: {response.text}")
            
            return False
            
    except Exception as e:
        print(f"❌ Delete request error: {e}")
        return False

def check_backend_health():
    """Check if backend is healthy."""
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            health_data = response.json()
            print(f"✅ Backend healthy: {health_data.get('status', 'unknown')}")
            return True
        else:
            print(f"❌ Backend unhealthy: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Backend health check failed: {e}")
        return False

def main():
    print("🔍 PERMANENT DELETE DEBUG TEST")
    print("=" * 50)
    
    # 1. Check backend health
    print("\n1. Checking backend health...")
    if not check_backend_health():
        print("❌ Backend is not healthy, exiting")
        return
    
    # 2. Get auth token
    print("\n2. Getting authentication token...")
    token = get_auth_token()
    if not token:
        print("❌ Failed to get auth token, exiting")
        return
    
    print(f"✅ Got auth token: {token[:20]}...")
    
    # 3. Create test job
    print("\n3. Creating test job...")
    job_id = create_test_job(token)
    if not job_id:
        print("❌ Failed to create test job, exiting")
        return
    
    # 4. Test permanent delete
    print("\n4. Testing permanent delete...")
    success = test_permanent_delete(token, job_id)
    
    if success:
        print("\n✅ PERMANENT DELETE WORKING!")
    else:
        print("\n❌ PERMANENT DELETE STILL FAILING")
        print("\nNext steps:")
        print("1. Check backend logs for detailed error")
        print("2. Check database schema and foreign key constraints")
        print("3. Verify job exists in database before deletion")

if __name__ == "__main__":
    main()