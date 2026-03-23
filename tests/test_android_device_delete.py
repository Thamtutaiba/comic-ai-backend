#!/usr/bin/env python3
"""
Test delete functionality using the same device ID as Android app
"""

import requests
import json
import time

BASE_URL = "http://192.168.1.7:8888"
ANDROID_DEVICE_ID = "mobile_1767323760815_bgk4bb54u"

def test_android_device_delete():
    print("🔍 TEST DELETE WITH ANDROID DEVICE ID")
    print("=" * 50)
    
    try:
        # 1. Get pairing code using Android device ID
        response = requests.post(f"{BASE_URL}/api/pair", json={
            "device_id": ANDROID_DEVICE_ID,
            "device_name": "AndroidTestDevice",
            "app_version": "1.0.0"
        })
        
        if response.status_code == 200:
            data = response.json()
            pairing_code = data.get('pairing_code')
            print(f"✅ Pairing code: {pairing_code}")
            
            # 2. Complete pairing
            auth_response = requests.post(f"{BASE_URL}/api/pair/complete", json={
                "pairingCode": pairing_code,
                "deviceName": "AndroidTestDevice",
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
                        
                        # 4. Get jobs for Android device
                        headers = {"Authorization": f"Bearer {token}"}
                        jobs_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                        
                        if jobs_response.status_code == 200:
                            response_data = jobs_response.json()
                            jobs = response_data.get('jobs', [])
                            print(f"✅ Found {len(jobs)} jobs for Android device")
                            
                            if jobs and len(jobs) > 0:
                                # Show all jobs
                                print("\nJobs found:")
                                for i, job in enumerate(jobs):
                                    print(f"  {i+1}. {job['job_id']}: {job['status']}")
                                
                                # Try to delete the first job
                                job_to_delete = jobs[0]
                                job_id = job_to_delete['job_id']
                                print(f"\n🗑️ Attempting to delete job: {job_id}")
                                print(f"Job status: {job_to_delete['status']}")
                                
                                # Try permanent delete endpoint
                                delete_response = requests.delete(f"{BASE_URL}/api/jobs/{job_id}/permanent", headers=headers)
                                print(f"Delete response status: {delete_response.status_code}")
                                
                                if delete_response.status_code == 200:
                                    delete_data = delete_response.json()
                                    print("✅ DELETE SUCCESSFUL!")
                                    print(f"Response: {json.dumps(delete_data, indent=2)}")
                                    
                                    # Verify deletion
                                    print("\n🔍 Verifying deletion...")
                                    verify_response = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
                                    if verify_response.status_code == 200:
                                        remaining_data = verify_response.json()
                                        remaining = remaining_data.get('jobs', [])
                                        print(f"✅ Jobs remaining: {len(remaining)}")
                                        
                                        # Check if the deleted job is gone
                                        deleted_job_found = any(job['job_id'] == job_id for job in remaining)
                                        if deleted_job_found:
                                            print(f"❌ Job {job_id} still exists after deletion!")
                                        else:
                                            print(f"✅ Job {job_id} successfully removed from list")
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
                                print("❌ No jobs found for Android device")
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
    test_android_device_delete()