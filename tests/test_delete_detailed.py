#!/usr/bin/env python3
"""
Detailed test to debug delete functionality
"""

import requests
import json
import time

BASE_URL = "http://192.168.1.7:8888"

def test_delete_detailed():
    print("🔍 DETAILED DELETE TEST")
    print("=" * 40)
    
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
            print(f"✅ Pairing code: {pairing_code}")
            
            # 2. Complete pairing
            auth_response = requests.post(f"{BASE_URL}/api/pair/complete", json={
                "pairingCode": pairing_code,
                "deviceName": "TestDevice",
                "deviceType": "mobile"
            })
            
            if auth_response.status_code == 200:
                print("✅ Pairing completed")
                
                # 3. Get token
                status_response = requests.post(f"{BASE_URL}/api/pair/status", json={
                    "pairingCode": pairing_code
                })
                
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    if status_data.get('status') == 'completed':
                        token = status_data['authToken']['token']
                        print(f"✅ Got token")
                        
                        # 4. Get jobs
                        headers = {"Authorization": f"Bearer {token}"}
                        jobs_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                        
                        print(f"Jobs response status: {jobs_response.status_code}")
                        print(f"Jobs response headers: {dict(jobs_response.headers)}")
                        
                        if jobs_response.status_code == 200:
                            response_data = jobs_response.json()
                            jobs = response_data.get('jobs', [])
                            print(f"✅ Found {len(jobs)} jobs")
                            print(f"Jobs data: {json.dumps(response_data, indent=2)}")
                            
                            if jobs and len(jobs) > 0:
                                job_id = jobs[0]['job_id']
                                print(f"\n🗑️ Attempting to delete job: {job_id}")
                                
                                # Try permanent delete endpoint
                                delete_response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}/permanent", headers=headers)
                                print(f"Delete response status: {delete_response.status_code}")
                                print(f"Delete response text: {delete_response.text}")
                                
                                if delete_response.status_code == 200:
                                    print("✅ DELETE SUCCESSFUL!")
                                    
                                    # Verify deletion
                                    verify_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                                    if verify_response.status_code == 200:
                                        remaining_data = verify_response.json()
                                        remaining = remaining_data.get('jobs', [])
                                        print(f"✅ Jobs remaining: {len(remaining)}")
                                    else:
                                        print(f"❌ Failed to verify: {verify_response.status_code}")
                                else:
                                    print(f"❌ Delete failed: {delete_response.status_code}")
                                    try:
                                        error_data = delete_response.json()
                                        print(f"Error details: {json.dumps(error_data, indent=2)}")
                                    except:
                                        print(f"Raw error: {delete_response.text}")
                            else:
                                print("❌ No jobs found to delete")
                        else:
                            print(f"❌ Failed to get jobs: {jobs_response.status_code}")
                            print(f"Error: {jobs_response.text}")
                    else:
                        print(f"❌ Pairing not completed: {status_data.get('status')}")
                else:
                    print(f"❌ Failed to get status: {status_response.status_code}")
            else:
                print(f"❌ Failed to complete pairing: {auth_response.status_code}")
                print(f"Error: {auth_response.text}")
        else:
            print(f"❌ Failed to get pairing code: {response.status_code}")
            print(f"Error: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_delete_detailed()