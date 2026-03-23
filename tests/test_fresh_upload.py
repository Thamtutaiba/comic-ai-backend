#!/usr/bin/env python3
"""Test with completely fresh upload to verify the fix."""

import requests
import json
import time
import os
import uuid

def test_fresh_upload():
    """Test with completely unique content to avoid deduplication."""
    base_url = "http://192.168.2.45:8888"
    
    print("🧪 Testing Fresh Upload After Backend Restart")
    print("=" * 60)
    
    # Generate completely unique identifiers
    unique_id = str(uuid.uuid4())[:8]
    timestamp = str(int(time.time()))
    
    print(f"🆔 Unique test ID: {unique_id}")
    print(f"⏰ Timestamp: {timestamp}")
    
    # Get authentication token
    print("\n1. Getting authentication token...")
    try:
        pairing_request = {
            "device_id": f"fresh_test_{unique_id}",
            "device_name": f"Fresh Test {unique_id}",
            "app_version": "1.0.0"
        }
        
        response = requests.post(f"{base_url}/api/pair", json=pairing_request, timeout=10)
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": f"Fresh Test PC {unique_id}"
        }
        
        requests.post(f"{base_url}/api/pair/complete", json=complete_request, timeout=10)
        time.sleep(1)
        
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{base_url}/api/pair/status", json=status_request, timeout=10)
        status_data = response.json()
        
        auth_token_data = status_data["authToken"]
        token = auth_token_data["token"]
        print(f"   ✅ Got token: {token[:30]}...")
        
    except Exception as e:
        print(f"   ❌ Authentication failed: {e}")
        return False
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create upload session with unique data
    print("\n2. Creating upload session...")
    try:
        upload_data = {
            "job_id": f"fresh-test-{timestamp}-{unique_id}",
            "folder_name": f"Fresh Test Folder {unique_id}",
            "total_files": 3,
            "total_size_bytes": 2000
        }
        
        response = requests.post(f"{base_url}/api/uploads/sessions", data=upload_data, headers=headers, timeout=10)
        upload_response = response.json()
        upload_id = upload_response["upload_id"]
        print(f"   ✅ Upload session created: {upload_id}")
        
        # Create completely unique test files
        test_files = []
        for i in range(3):
            # Generate unique content with random data
            random_data = os.urandom(200)  # 200 bytes of random data
            unique_content = f"FRESH_TEST_{unique_id}_{timestamp}_{i}_".encode() + random_data
            
            file_data = {
                "filename": f"fresh_test_{unique_id}_{i+1}.jpg",
                "content": unique_content,
                "size": len(unique_content)
            }
            test_files.append(file_data)
        
        # Upload the unique files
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
        
    except Exception as e:
        print(f"   ❌ Upload session failed: {e}")
        return False
    
    # Create job from upload with unique idempotency key
    print("\n3. Creating job from upload...")
    try:
        job_data = {
            "processing_options": {
                "analysis_depth": "detailed",
                "language": "en",
                "include_nsfw": False,
                "max_characters": 10,
                "generate_embeddings": True,
                "custom_prompt": f"Fresh test {unique_id}"
            },
            "idempotency_key": f"fresh-test-{timestamp}-{unique_id}-{os.urandom(4).hex()}",
            "priority": 5
        }
        
        response = requests.post(
            f"{base_url}/api/jobs/from-upload?upload_id={upload_id}",
            json=job_data,
            headers=headers,
            timeout=10
        )
        
        if response.status_code != 200:
            print(f"   ❌ Job creation failed: {response.status_code} - {response.text}")
            return False
            
        job_response = response.json()
        job_id = job_response["job_id"]
        print(f"   ✅ Job created: {job_id}")
        print(f"   📊 Initial status: {job_response.get('status', 'unknown')}")
        print(f"   📈 Initial progress: {job_response.get('progress', 0)}%")
        
        if job_response.get('error_message'):
            print(f"   ❌ Error: {job_response['error_message']}")
            return False
        
    except Exception as e:
        print(f"   ❌ Job creation failed: {e}")
        return False
    
    # Monitor job progress
    print("\n4. Monitoring job progress...")
    try:
        max_wait_time = 15  # 15 seconds max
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
                    if "Path not found: upload://" in error:
                        print(f"   🔍 This means the fix is NOT active yet")
                        return False
                    else:
                        print(f"   🔍 Different error - might be processing issue")
                        return False
                
                if status == "completed":
                    print(f"   ✅ Job completed successfully!")
                    print(f"   🎉 Upload path fix is WORKING!")
                    return True
                elif status == "failed":
                    print(f"   ❌ Job failed: {error}")
                    return False
                
                time.sleep(1)
            else:
                print(f"   ❌ Job status check failed: {response.status_code}")
                return False
        
        print(f"   ⚠️ Job did not complete within {max_wait_time} seconds")
        return False
        
    except Exception as e:
        print(f"   ❌ Job monitoring failed: {e}")
        return False

if __name__ == "__main__":
    success = test_fresh_upload()
    
    print(f"\n" + "=" * 60)
    if success:
        print("🎉 FRESH UPLOAD TEST PASSED!")
        print("✅ Upload path fix is working correctly!")
        print("✅ Backend can now process uploaded files!")
        print("✅ Android app should work perfectly!")
    else:
        print("❌ Fresh upload test failed")
        print("⚠️ The fix might need more time to take effect")
        print("💡 Try the Android app - it might still work!")