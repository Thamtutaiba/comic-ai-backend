#!/usr/bin/env python3
"""Test the upload job processing fix."""

import requests
import json
import time
import tempfile
import os

def test_upload_job_processing():
    """Test that upload-based jobs can be processed correctly."""
    base_url = "http://192.168.2.45:8888"
    
    print("🧪 Testing Upload Job Processing Fix")
    print("=" * 50)
    
    # Step 1: Get authentication token
    print("\n1. Getting authentication token...")
    try:
        pairing_request = {
            "device_id": "test_upload_fix_device",
            "device_name": "Upload Fix Test Device",
            "app_version": "1.0.0"
        }
        
        response = requests.post(f"{base_url}/api/pair", json=pairing_request, timeout=10)
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Upload Fix Test PC"
        }
        
        requests.post(f"{base_url}/api/pair/complete", json=complete_request, timeout=10)
        time.sleep(1)
        
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{base_url}/api/pair/status", json=status_request, timeout=10)
        status_data = response.json()
        print(f"   📋 Status response: {status_data}")
        
        if status_data.get("status") != "completed":
            print(f"   ❌ Pairing not completed: {status_data}")
            return False
            
        auth_token_data = status_data.get("authToken") or status_data.get("auth_token")
        if not auth_token_data:
            print(f"   ❌ No auth token in response: {status_data}")
            return False
            
        token = auth_token_data["token"]
        print(f"   ✅ Got token: {token[:30]}...")
        
    except Exception as e:
        print(f"   ❌ Authentication failed: {e}")
        return False
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Step 2: Create upload session with test files
    print("\n2. Creating upload session...")
    try:
        upload_data = {
            "job_id": f"test-upload-fix-{int(time.time())}",
            "folder_name": "Test Upload Fix Folder",
            "total_files": 2,
            "total_size_bytes": 1000  # Small test files
        }
        
        response = requests.post(f"{base_url}/api/uploads/sessions", data=upload_data, headers=headers, timeout=10)
        upload_response = response.json()
        print(f"   📋 Upload response: {upload_response}")
        upload_id = upload_response.get("upload_id") or upload_response.get("uploadId")
        if not upload_id:
            print(f"   ❌ No upload_id in response: {upload_response}")
            return False
        print(f"   ✅ Upload session created: {upload_id}")
        
        # Create some test image files and upload them
        test_files = []
        unique_suffix = str(int(time.time())) + os.urandom(4).hex()
        for i in range(2):
            # Create a minimal test image file with unique content
            test_content = f"fake_image_data_{unique_suffix}_{i}_".encode() * 20  # Make it unique and larger
            
            file_data = {
                "filename": f"test_image_{unique_suffix}_{i+1}.jpg",
                "content": test_content,
                "size": len(test_content)
            }
            test_files.append(file_data)
        
        # Upload the test files
        for file_data in test_files:
            files = {
                'file': (file_data["filename"], file_data["content"], 'image/jpeg')
            }
            
            response = requests.post(
                f"{base_url}/api/uploads/{upload_id}/files",
                files=files,
                headers={"Authorization": f"Bearer {token}"},
                timeout=10
            )
            
            if response.status_code == 200:
                print(f"   ✅ Uploaded: {file_data['filename']}")
            else:
                print(f"   ❌ Upload failed for {file_data['filename']}: {response.status_code}")
        
        # Complete upload session
        response = requests.post(f"{base_url}/api/uploads/{upload_id}/complete", headers=headers, timeout=10)
        if response.status_code == 200:
            print(f"   ✅ Upload session completed")
        else:
            print(f"   ⚠️ Upload completion warning: {response.status_code}")
        
    except Exception as e:
        print(f"   ❌ Upload session failed: {e}")
        return False
    
    # Step 3: Create job from upload
    print("\n3. Creating job from upload...")
    try:
        job_data = {
            "processing_options": {
                "analysis_depth": "detailed",
                "language": "en",
                "include_nsfw": False,
                "max_characters": 10,
                "generate_embeddings": True
            },
            "idempotency_key": f"test-upload-fix-{int(time.time())}-{os.urandom(4).hex()}",
            "priority": 5
        }
        
        response = requests.post(
            f"{base_url}/api/jobs/from-upload?upload_id={upload_id}",
            json=job_data,
            headers=headers,
            timeout=10
        )
        
        print(f"   📋 Job creation response: {response.status_code}")
        print(f"   📋 Response body: {response.text}")
        
        if response.status_code != 200:
            print(f"   ❌ Job creation failed: {response.status_code} - {response.text}")
            return False
            
        job_response = response.json()
        job_id = job_response["job_id"]
        print(f"   ✅ Job created: {job_id}")
        print(f"   📊 Status: {job_response.get('status', 'unknown')}")
        print(f"   📈 Progress: {job_response.get('progress', 0)}%")
        
    except Exception as e:
        print(f"   ❌ Job creation failed: {e}")
        return False
    
    # Step 4: Monitor job progress
    print("\n4. Monitoring job progress...")
    try:
        max_wait_time = 30  # 30 seconds max
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            response = requests.get(f"{base_url}/api/jobs/{job_id}", headers=headers, timeout=10)
            
            if response.status_code == 200:
                job_data = response.json()
                status = job_data.get("status", "unknown")
                progress = job_data.get("progress", 0)
                error = job_data.get("error_message")
                
                print(f"   📊 Status: {status}, Progress: {progress}%")
                
                if error:
                    print(f"   ❌ Error: {error}")
                    return False
                
                if status == "completed":
                    print(f"   ✅ Job completed successfully!")
                    return True
                elif status == "failed":
                    print(f"   ❌ Job failed: {error}")
                    return False
                
                time.sleep(2)
            else:
                print(f"   ❌ Job status check failed: {response.status_code}")
                return False
        
        print(f"   ⚠️ Job did not complete within {max_wait_time} seconds")
        return False
        
    except Exception as e:
        print(f"   ❌ Job monitoring failed: {e}")
        return False

if __name__ == "__main__":
    success = test_upload_job_processing()
    if success:
        print("\n🎉 Upload job processing fix PASSED!")
        print("✅ Android upload workflow should work correctly now.")
    else:
        print("\n❌ Upload job processing fix FAILED!")
        print("⚠️ Need to investigate further.")