#!/usr/bin/env python3
"""
Test deleting specific job that Android is trying to delete
"""

import requests
import json

BASE_URL = "http://192.168.1.7:8888"

def test_delete_specific_job():
    print("🗑️ TEST DELETE SPECIFIC JOB")
    print("=" * 50)
    
    # Job ID that Android is trying to delete
    job_id = "98ee2214-0001-4351-9367-df415a417ee5"
    
    print(f"Testing deletion of job: {job_id}")
    
    # Step 1: Get auth token (simplified)
    print("\n1. Getting auth token...")
    try:
        device_id = "mobile_1767323760815_bgk4bb54u"  # Same as Android
        
        # Initiate pairing
        pair_response = requests.post(f"{BASE_URL}/api/pair", json={
            "device_id": device_id,
            "device_name": "Test Delete Device",
            "device_type": "pc",
            "app_version": "1.0.0"
        }, timeout=10)
        
        if pair_response.status_code != 200:
            print(f"❌ Pairing failed: {pair_response.status_code}")
            return
        
        pair_data = pair_response.json()
        pairing_code = pair_data["pairing_code"]
        print(f"✅ Pairing code: {pairing_code}")
        
        # Complete pairing
        complete_response = requests.post(f"{BASE_URL}/api/pair/complete", json={
            "pairingCode": pairing_code,
            "deviceName": "Test Delete Device"
        }, timeout=10)
        
        if complete_response.status_code != 200:
            print(f"❌ Pairing completion failed: {complete_response.status_code}")
            return
        
        # Get token
        import time
        time.sleep(1)
        
        token_response = requests.get(f"{BASE_URL}/api/pair/{pairing_code}/token", timeout=10)
        
        if token_response.status_code != 200:
            print(f"❌ Token retrieval failed: {token_response.status_code}")
            return
        
        token_data = token_response.json()
        token = token_data["token"]
        print(f"✅ Got auth token")
        
    except Exception as e:
        print(f"❌ Auth failed: {e}")
        return
    
    # Step 2: Try to delete the job
    print(f"\n2. Attempting to delete job {job_id}...")
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}/permanent", 
                                 headers=headers, timeout=30)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ Job deleted successfully!")
        elif response.status_code == 404:
            print("⚠️ Job not found (may be owned by different device)")
        elif response.status_code == 500:
            print("❌ Server error during deletion")
            # Parse error details
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                pass
        else:
            print(f"❌ Unexpected status: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Delete request failed: {e}")

if __name__ == "__main__":
    test_delete_specific_job()