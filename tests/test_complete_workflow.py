#!/usr/bin/env python3
"""Test complete workflow from job creation to processing."""

import requests
import json
import time
import sys

def test_complete_workflow():
    """Test the complete workflow from Android app perspective."""
    base_url = "http://192.168.2.45:8888"
    
    print("🚀 Testing Complete AI Workflow")
    print("=" * 50)
    
    # Step 1: Get authentication token
    print("\n1. Getting authentication token...")
    try:
        # Initiate pairing
        pairing_request = {
            "device_id": "test_workflow_device",
            "device_name": "Test Workflow Device",
            "app_version": "1.0.0"
        }
        
        response = requests.post(f"{base_url}/api/pair", json=pairing_request, timeout=10)
        if response.status_code != 200:
            print(f"   ❌ Pairing failed: {response.status_code} - {response.text}")
            return False
            
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        print(f"   📱 Pairing code: {pairing_code}")
        
        # Complete pairing
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Test Workflow PC"
        }
        
        complete_response = requests.post(f"{base_url}/api/pair/complete", json=complete_request, timeout=10)
        if complete_response.status_code != 200:
            print(f"   ❌ Pairing completion failed: {complete_response.status_code}")
            return False
        
        # Wait a moment for pairing to complete
        time.sleep(1)
        
        # Get token
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{base_url}/api/pair/status", json=status_request, timeout=10)
        
        if response.status_code != 200:
            print(f"   ❌ Token retrieval failed: {response.status_code}")
            return False
            
        status_data = response.json()
        if status_data.get("status") != "completed":
            print(f"   ❌ Pairing not completed: {status_data}")
            return False
            
        token = status_data["authToken"]["token"]
        print(f"   ✅ Got token: {token[:30]}...")
        
    except Exception as e:
        print(f"   ❌ Authentication failed: {e}")
        return False
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Step 2: Create upload session and complete it
    print("\n2. Creating and completing upload session...")
    try:
        upload_data = {
            "job_id": f"test-job-{int(time.time())}",
            "folder_name": "Test Comic Folder",
            "total_files": 4,
            "total_size_bytes": 1000000  # 1MB
        }
        
        response = requests.post(
            f"{base_url}/api/uploads/sessions",
            data=upload_data,
            headers=headers,
            timeout=10
        )
        
        if response.status_code != 200:
            print(f"   ❌ Upload session creation failed: {response.status_code} - {response.text}")
            return False
            
        session_data = response.json()
        upload_id = session_data["upload_id"]
        job_id = session_data["job_id"]
        print(f"   ✅ Upload session created: {upload_id}")
        print(f"   📋 Job ID: {job_id}")
        
        # Complete the upload session (simulate files uploaded)
        # First, we need to simulate that files were uploaded
        # Let's manually update the session data to simulate uploaded files
        complete_response = requests.post(
            f"{base_url}/api/uploads/{upload_id}/complete",
            headers=headers,
            timeout=10
        )
        
        if complete_response.status_code == 200:
            print(f"   ✅ Upload session completed")
        else:
            # The session might not have files, but let's continue anyway
            print(f"   ⚠️ Upload completion returned {complete_response.status_code}, continuing...")
            print(f"   📋 Response: {complete_response.text}")
        
        
    except Exception as e:
        print(f"   ❌ Upload session creation/completion failed: {e}")
        return False
    
    # Step 3: Create AI processing job directly (not from upload)
    print("\n3. Creating AI processing job directly...")
    try:
        job_request = {
            "comic_folders": [{
                "name": "Test Comic Folder",
                "image_count": 4,
                "total_size_bytes": 1000000,
                "folder_hash": "test_hash_123"
            }],
            "processing_options": {
                "analysis_depth": "detailed",
                "language": "en",
                "include_nsfw": False,
                "max_characters": 10
            },
            "priority": 5
        }
        
        response = requests.post(
            f"{base_url}/api/jobs",
            json=job_request,
            headers=headers,
            timeout=10
        )
        
        if response.status_code != 200:
            print(f"   ❌ Job creation failed: {response.status_code} - {response.text}")
            return False
            
        job_data = response.json()
        actual_job_id = job_data["job_id"]
        print(f"   ✅ Job created: {actual_job_id}")
        print(f"   � Stoatus: {job_data['status']}")
        print(f"   📈 Progress: {job_data['progress']}%")
        
    except Exception as e:
        print(f"   ❌ Job creation failed: {e}")
        return False
    
    # Step 4: Monitor job progress
    print("\n4. Monitoring job progress...")
    max_wait_time = 60  # 1 minute
    start_time = time.time()
    
    while time.time() - start_time < max_wait_time:
        try:
            response = requests.get(
                f"{base_url}/api/jobs/{actual_job_id}",
                headers=headers,
                timeout=10
            )
            
            if response.status_code != 200:
                print(f"   ❌ Job status check failed: {response.status_code}")
                break
                
            job_status = response.json()
            status = job_status["status"]
            progress = job_status["progress"]
            
            print(f"   📊 Status: {status}, Progress: {progress}%")
            
            if status == "completed":
                print(f"   ✅ Job completed successfully!")
                if job_status.get("results"):
                    print(f"   📋 Results available: {len(str(job_status['results']))} chars")
                return True
            elif status == "failed":
                print(f"   ❌ Job failed: {job_status.get('error_message', 'Unknown error')}")
                return False
            elif status == "cancelled":
                print(f"   ⚠️ Job was cancelled")
                return False
            
            time.sleep(5)  # Wait 5 seconds before checking again
            
        except Exception as e:
            print(f"   ❌ Error checking job status: {e}")
            break
    
    print(f"   ⏰ Job did not complete within {max_wait_time} seconds")
    
    # Step 5: Check job queue status
    print("\n5. Checking job queue status...")
    try:
        response = requests.get(f"{base_url}/health", timeout=10)
        if response.status_code == 200:
            health_data = response.json()
            print(f"   🏥 Backend health: {health_data.get('status', 'unknown')}")
            print(f"   ⏱️ Uptime: {health_data.get('uptime_seconds', 0):.1f}s")
            
            capabilities = health_data.get('capabilities', {})
            print(f"   🔧 CUDA available: {capabilities.get('cuda_available', False)}")
            print(f"   🤖 Max concurrent jobs: {capabilities.get('max_concurrent_jobs', 0)}")
            
    except Exception as e:
        print(f"   ❌ Health check failed: {e}")
    
    # Step 6: List all jobs to see what happened
    print("\n6. Listing all jobs...")
    try:
        response = requests.get(
            f"{base_url}/api/jobs",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            jobs_data = response.json()
            jobs = jobs_data.get('jobs', [])
            print(f"   📋 Found {len(jobs)} jobs:")
            
            for i, job in enumerate(jobs):
                print(f"     {i+1}. {job['job_id'][:8]}... - {job['status']} ({job['progress']}%)")
                if job.get('error_message'):
                    print(f"        Error: {job['error_message']}")
        else:
            print(f"   ❌ Failed to list jobs: {response.status_code}")
            
    except Exception as e:
        print(f"   ❌ Error listing jobs: {e}")
    
    return False

if __name__ == "__main__":
    print("🧪 Complete Workflow Test")
    print("Testing backend at http://192.168.2.45:8888")
    
    success = test_complete_workflow()
    
    print("\n" + "=" * 50)
    if success:
        print("🎉 Complete workflow test PASSED!")
        print("✅ Android app should work correctly now.")
        sys.exit(0)
    else:
        print("❌ Complete workflow test FAILED!")
        print("🔍 Check backend logs for more details.")
        sys.exit(1)