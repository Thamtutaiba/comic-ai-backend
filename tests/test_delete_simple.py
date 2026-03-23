#!/usr/bin/env python3
"""
Simple test to verify delete functionality works with the fix
"""

import requests
import json

BASE_URL = "http://192.168.1.7:8888"

def test_delete_simple():
    print("🗑️ SIMPLE DELETE TEST")
    print("=" * 30)
    
    # Use the same token pattern as Android app
    # From the logs, we can see the Android app has a working token
    # Let's try to get a token using the same device ID pattern
    
    device_id = f"mobile_{int(time.time())}_test"
    
    try:
        # 1. Get pairing code
        response = requests.post(f"{BASE_URL}/api/pair", json={
            "device_id": device_id,
            "device_name": "TestDevice",
            "app_version": "1.0.0"
        })
        
        if response.status_code == 200:
            data = response.json()
            pairing_code = data.get('pairing_code')
            print(f"Pairing code: {pairing_code}")
            
            # 2. Complete pairing
            auth_response = requests.post(f"{BASE_URL}/api/pair/complete", json={
                "pairingCode": pairing_code,
                "deviceName": "TestDevice",
                "deviceType": "mobile"
            })
            
            if auth_response.status_code == 200:
                # 3. Get token
                status_response = requests.post(f"{BASE_URL}/api/pair/status", json={
                    "pairingCode": pairing_code
                })
                
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    if status_data.get('status') == 'completed':
                        token = status_data['authToken']['token']
                        
                        # 4. Test delete
                        headers = {"Authorization": f"Bearer {token}"}
                        jobs_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                        
                        if jobs_response.status_code == 200:
                            jobs = jobs_response.json()
                            print(f"Found {len(jobs)} jobs")
                            
                            if jobs:
                                job_id = jobs[0]['id']
                                print(f"Deleting job: {job_id}")
                                
                                delete_response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}", headers=headers)
                                print(f"Delete status: {delete_response.status_code}")
                                
                                if delete_response.status_code == 200:
                                    print("✅ DELETE SUCCESSFUL!")
                                    
                                    # Verify
                                    verify_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                                    if verify_response.status_code == 200:
                                        remaining = verify_response.json()
                                        print(f"Jobs remaining: {len(remaining)}")
                                else:
                                    print(f"❌ Delete failed: {delete_response.text}")
                            else:
                                print("No jobs to delete")
                        else:
                            print(f"Failed to get jobs: {jobs_response.status_code}")
                    else:
                        print(f"Pairing not completed: {status_data.get('status')}")
                else:
                    print(f"Failed to get status: {status_response.status_code}")
            else:
                print(f"Failed to complete pairing: {auth_response.status_code}")
        else:
            print(f"Failed to get pairing code: {response.status_code}")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    import time
    test_delete_simple()