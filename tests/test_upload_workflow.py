#!/usr/bin/env python3
"""Test the complete upload workflow from Android app perspective."""

import requests
import json
import time
import os
from pathlib import Path

BASE_URL = "http://192.168.1.4:8888"

def create_test_token():
    """Create a valid token through pairing."""
    print("🔍 Creating test token...")
    
    # Step 1: Initiate pairing
    device_id = "test_upload_device_123"
    
    pairing_request = {
        "device_id": device_id,
        "device_name": "Test Upload Device",
        "app_version": "1.0.0"
    }
    
    response = requests.post(f"{BASE_URL}/api/pair", json=pairing_request, timeout=10)
    
    if response.status_code == 200:
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        
        # Step 2: Complete pairing
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Test PC"
        }
        
        requests.post(f"{BASE_URL}/api/pair/complete", json=complete_request, timeout=10)
        
        # Step 3: Get token
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{BASE_URL}/api/pair/status", json=status_request, timeout=10)
        
        if response.status_code == 200:
            status_data = response.json()
            if status_data["status"] == "completed":
                token = status_data["authToken"]["token"]
                print(f"✅ Token created: {token[:50]}...")
                return token
    
    raise Exception("Failed to create token")


def test_upload_workflow():
    """Test complete upload workflow."""
    print("🚀 Testing Upload Workflow")
    print("=" * 50)
    
    # Get token
    token = create_test_token()
    
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    # Step 1: Create upload session
    print("\n📋 Step 1: Creating upload session...")
    
    data = {
        "job_id": "test-upload-job-123",
        "folder_name": "Test Comic Upload",
        "total_files": 2,
        "total_size_bytes": 1024000  # 1MB
    }
    
    response = requests.post(
        f"{BASE_URL}/api/uploads/sessions",
        headers=headers,
        data=data,
        timeout=10
    )
    
    if response.status_code != 200:
        print(f"❌ Upload session failed: {response.status_code}")
        print(f"Response: {response.text}")
        return False
    
    session_data = response.json()
    upload_id = session_data['upload_id']
    print(f"✅ Upload session created: {upload_id}")
    
    # Step 2: Create test image files
    print("\n📋 Step 2: Creating test image files...")
    
    test_dir = Path("test_images")
    test_dir.mkdir(exist_ok=True)
    
    # Create simple test images (1x1 pixel PNG)
    png_data = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\tpHYs\x00\x00\x0b\x13\x00\x00\x0b\x13\x01\x00\x9a\x9c\x18\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xdd\x8d\xb4\x1c\x00\x00\x00\x00IEND\xaeB`\x82'
    
    test_files = []
    for i in range(2):
        file_path = test_dir / f"test_image_{i+1}.png"
        with open(file_path, "wb") as f:
            f.write(png_data)
        test_files.append(file_path)
        print(f"   Created: {file_path}")
    
    # Step 3: Upload files
    print("\n📋 Step 3: Uploading files...")
    
    for i, file_path in enumerate(test_files):
        print(f"   Uploading {i+1}/{len(test_files)}: {file_path.name}")
        
        with open(file_path, "rb") as f:
            files = {
                'file': (file_path.name, f, 'image/png')
            }
            
            response = requests.post(
                f"{BASE_URL}/api/uploads/{upload_id}/files",
                headers={"Authorization": f"Bearer {token}"},
                files=files,
                timeout=30
            )
            
            if response.status_code != 200:
                print(f"❌ File upload failed: {response.status_code}")
                print(f"Response: {response.text}")
                return False
            
            upload_result = response.json()
            print(f"   ✅ Uploaded: {upload_result['filename']} ({upload_result['size_bytes']} bytes)")
    
    # Step 4: Check upload progress
    print("\n📋 Step 4: Checking upload progress...")
    
    response = requests.get(
        f"{BASE_URL}/api/uploads/{upload_id}/progress",
        headers=headers,
        timeout=10
    )
    
    if response.status_code == 200:
        progress = response.json()
        print(f"✅ Upload progress: {progress['progress_percent']:.1f}%")
        print(f"   Files: {progress['uploaded_files']}/{progress['total_files']}")
        print(f"   Bytes: {progress['uploaded_bytes']}/{progress['total_bytes']}")
    
    # Step 5: Complete upload session
    print("\n📋 Step 5: Completing upload session...")
    
    response = requests.post(
        f"{BASE_URL}/api/uploads/{upload_id}/complete",
        headers=headers,
        json={},
        timeout=10
    )
    
    if response.status_code != 200:
        print(f"❌ Upload completion failed: {response.status_code}")
        print(f"Response: {response.text}")
        return False
    
    completion_data = response.json()
    print(f"✅ Upload completed: {completion_data['uploaded_files']} files")
    print(f"   File paths available for processing")
    
    # Step 6: Create job from upload
    print("\n📋 Step 6: Creating job from upload...")
    
    job_data = {
        "processing_options": {
            "analysis_depth": "detailed",
            "language": "en",
            "include_nsfw": False,
            "max_characters": 10,
            "generate_embeddings": True
        },
        "idempotency_key": "test-upload-job-123",
        "priority": 5
    }
    
    response = requests.post(
        f"{BASE_URL}/api/jobs/from-upload?upload_id={upload_id}",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=job_data,
        timeout=10
    )
    
    if response.status_code == 200:
        job_result = response.json()
        print(f"✅ Job created from upload!")
        print(f"   Job ID: {job_result.get('job_id', 'N/A')}")
        print(f"   Status: {job_result.get('status', 'N/A')}")
    else:
        print(f"❌ Job creation failed: {response.status_code}")
        print(f"Response: {response.text}")
        return False
    
    # Cleanup
    print("\n📋 Cleanup: Removing test files...")
    for file_path in test_files:
        file_path.unlink()
    test_dir.rmdir()
    
    print("\n🎉 Upload workflow test completed successfully!")
    print("\n📋 Summary:")
    print("   ✅ Upload session creation")
    print("   ✅ File upload (multiple files)")
    print("   ✅ Progress tracking")
    print("   ✅ Upload completion")
    print("   ✅ Job creation from upload")
    print("\n🚀 Android app can now bypass path restrictions!")
    
    return True


if __name__ == "__main__":
    try:
        success = test_upload_workflow()
        exit(0 if success else 1)
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        exit(1)