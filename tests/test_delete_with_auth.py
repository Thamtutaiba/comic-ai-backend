#!/usr/bin/env python3
"""
Test job deletion with proper authentication
"""

import requests
import json
import time

BASE_URL = "http://192.168.1.7:8888"

def test_delete_with_auth():
    print("🗑️ TEST DELETE WITH AUTHENTICATION")
    print("=" * 50)
    
    # 1. Get pairing code
    print("\n1. Getting pairing code...")
    try:
        response = requests.post(f"{BASE_URL}/api/pair", json={
            "device_id": "test_device_delete",
            "device_name": "TestDevice",
            "app_version": "1.0.0"
        })
        if response.status_code == 200:
            data = response.json()
            pairing_code = data.get('pairing_code')
            print(f"✅ Pairing code: {pairing_code}")
            print("⏳ Please enter this code on the PC interface to complete pairing...")
            
            # 2. Complete pairing automatically (simulate PC user entering code)
            print("\n2. Simulating PC user entering pairing code...")
            auth_response = requests.post(f"{BASE_URL}/api/pair/complete", json={
                "pairingCode": pairing_code,
                "deviceName": "TestDevice",
                "deviceType": "mobile"
            })
            
            if auth_response.status_code == 200:
                print("✅ Pairing completed on PC side")
                
                # 3. Check pairing status to get token
                print("\n3. Getting auth token...")
                status_response = requests.post(f"{BASE_URL}/api/pair/status", json={
                    "pairingCode": pairing_code
                })
                
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    print(f"Status response: {json.dumps(status_data, indent=2)}")
                    
                    if status_data.get('status') == 'completed':
                        auth_token = status_data.get('authToken', {})
                        token = auth_token.get('token')
                        print(f"✅ Got token: {token[:20] if token else 'None'}...")
                        
                        if not token:
                            print("❌ No token found in response")
                            return
                        
                        # 4. Get jobs list
                        print("\n4. Getting jobs list...")
                        headers = {"Authorization": f"Bearer {token}"}
                        jobs_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                        
                        if jobs_response.status_code == 200:
                            jobs = jobs_response.json()
                            print(f"✅ Found {len(jobs)} jobs")
                            
                            if jobs:
                                # 5. Try to delete first job
                                job_to_delete = jobs[0]
                                job_id = job_to_delete['id']
                                print(f"\n5. Attempting to delete job: {job_id}")
                                
                                delete_response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}", headers=headers)
                                print(f"Delete response status: {delete_response.status_code}")
                                print(f"Delete response: {delete_response.text}")
                                
                                if delete_response.status_code == 200:
                                    print("✅ Job deleted successfully!")
                                    
                                    # 6. Verify deletion
                                    print("\n6. Verifying deletion...")
                                    verify_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                                    if verify_response.status_code == 200:
                                        remaining_jobs = verify_response.json()
                                        print(f"✅ Jobs remaining: {len(remaining_jobs)}")
                                    else:
                                        print(f"❌ Failed to verify: {verify_response.status_code}")
                                else:
                                    print(f"❌ Delete failed: {delete_response.status_code}")
                                    print(f"Error: {delete_response.text}")
                            else:
                                print("❌ No jobs found to delete")
                        else:
                            print(f"❌ Failed to get jobs: {jobs_response.status_code}")
                            print(f"Error: {jobs_response.text}")
                    else:
                        print(f"❌ Pairing not completed yet, status: {status_data.get('status')}")
                else:
                    print(f"❌ Failed to check pairing status: {status_response.status_code}")
                    print(f"Error: {status_response.text}")
            else:
                print(f"❌ Failed to complete pairing: {auth_response.status_code}")
                print(f"Error: {auth_response.text}")
        else:
            print(f"❌ Failed to get pairing code: {response.status_code}")
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_delete_with_auth()

if __name__ == "__main__":
    test_delete_with_auth()