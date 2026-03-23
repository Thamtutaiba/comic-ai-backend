#!/usr/bin/env python3
"""
Test deleting a non-existent job to verify idempotent behavior
"""

import requests
import json

BASE_URL = "http://192.168.1.7:8888"

def test_nonexistent_job_delete():
    print("🔍 TESTING NON-EXISTENT JOB DELETE")
    print("=" * 50)
    
    # 1. Get auth token
    print("\n1. Getting authentication token...")
    try:
        device_id = "test_device_nonexistent_delete"
        
        # Step 1: Initiate pairing
        pair_response = requests.post(f"{BASE_URL}/api/pair", json={
            "device_id": device_id,
            "device_name": "Test Device for Nonexistent Delete",
            "device_type": "pc",
            "app_version": "1.0.0"
        }, timeout=10)
        
        if pair_response.status_code != 200:
            print(f"❌ Pairing initiation failed: {pair_response.status_code}")
            print(f"Response: {pair_response.text}")
            return
        
        pair_data = pair_response.json()
        pairing_code = pair_data["pairing_code"]
        print(f"✅ Pairing code: {pairing_code}")
        
        # Step 2: Complete pairing
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Test PC for Nonexistent Delete"
        }
        
        complete_response = requests.post(f"{BASE_URL}/api/pair/complete", 
                                        json=complete_request, 
                                        timeout=10)
        
        if complete_response.status_code != 200:
            print(f"❌ Pairing completion failed: {complete_response.status_code}")
            return
        
        # Step 3: Get token
        import time
        time.sleep(1)  # Brief pause
        
        token_response = requests.get(f"{BASE_URL}/api/pair/{pairing_code}/token", 
                                    timeout=10)
        
        if token_response.status_code != 200:
            print(f"❌ Token retrieval failed: {token_response.status_code}")
            return
        
        token_data = token_response.json()
        token = token_data["token"]
        print(f"✅ Got auth token")
        
    except Exception as e:
        print(f"❌ Auth failed: {e}")
        return
    
    # 2. Test deleting non-existent job
    print("\n2. Testing delete of non-existent job...")
    fake_job_id = "00000000-0000-0000-0000-000000000000"
    
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.delete(f"{BASE_URL}/api/jobs/{fake_job_id}/permanent", 
                                 headers=headers)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print("✅ Non-existent job delete handled gracefully!")
                print(f"Message: {data.get('message')}")
            else:
                print("❌ Unexpected response format")
        else:
            print(f"❌ Unexpected status code: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Delete test failed: {e}")

if __name__ == "__main__":
    test_nonexistent_job_delete()