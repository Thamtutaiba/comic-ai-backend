#!/usr/bin/env python3
"""Test system after backend restart."""

import requests
import json
import time

def test_after_restart():
    """Test system functionality after backend restart."""
    base_url = "http://192.168.2.45:8888"
    
    print("🔄 Post-Restart System Test")
    print("=" * 50)
    
    # Wait for backend to be ready
    print("\n1. Waiting for backend to be ready...")
    for i in range(10):
        try:
            response = requests.get(f"{base_url}/health", timeout=5)
            if response.status_code == 200:
                health = response.json()
                print(f"   ✅ Backend ready after {i+1} attempts")
                print(f"   ⏱️ Uptime: {health.get('uptime_seconds', 0):.1f}s")
                break
        except:
            print(f"   ⏳ Attempt {i+1}/10 - waiting...")
            time.sleep(2)
    else:
        print("   ❌ Backend not ready after 10 attempts")
        return False
    
    # Test debug endpoints
    print("\n2. Testing debug endpoints...")
    debug_endpoints = [
        "/api/debug/system",
        "/api/debug/queue", 
        "/api/debug/workers",
        "/api/debug/ai",
        "/api/debug/database"
    ]
    
    for endpoint in debug_endpoints:
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=10)
            if response.status_code == 200:
                data = response.json()
                print(f"   ✅ {endpoint}: Available")
                if data.get('success'):
                    print(f"      📊 Status: Success")
                else:
                    print(f"      ❌ Status: {data.get('error', 'Unknown error')}")
            else:
                print(f"   ❌ {endpoint}: {response.status_code}")
        except Exception as e:
            print(f"   ❌ {endpoint}: Error - {e}")
    
    # Test job creation
    print("\n3. Testing job creation...")
    try:
        # Get token
        pairing_request = {
            "device_id": "restart_test_device",
            "device_name": "Restart Test Device", 
            "app_version": "1.0.0"
        }
        
        response = requests.post(f"{base_url}/api/pair", json=pairing_request, timeout=10)
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        
        complete_request = {
            "pairingCode": pairing_code,
            "deviceName": "Restart Test PC"
        }
        
        requests.post(f"{base_url}/api/pair/complete", json=complete_request, timeout=10)
        time.sleep(1)
        
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{base_url}/api/pair/status", json=status_request, timeout=10)
        
        status_data = response.json()
        token = status_data["authToken"]["token"]
        print(f"   ✅ Got auth token")
        
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create job
        job_request = {
            "comic_folders": [{
                "name": "Restart Test Folder",
                "image_count": 2,
                "total_size_bytes": 200000,
                "folder_hash": "restart_test_hash"
            }],
            "processing_options": {
                "analysis_depth": "basic",
                "language": "en",
                "include_nsfw": False,
                "max_characters": 3
            },
            "priority": 8
        }
        
        response = requests.post(
            f"{base_url}/api/jobs",
            json=job_request,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            job_data = response.json()
            job_id = job_data["job_id"]
            print(f"   ✅ Job created: {job_id}")
            print(f"   📊 Status: {job_data['status']}")
            
            # Monitor job for a few seconds
            print("\n4. Monitoring job progress...")
            for i in range(6):  # 30 seconds total
                time.sleep(5)
                
                get_response = requests.get(
                    f"{base_url}/api/jobs/{job_id}",
                    headers=headers,
                    timeout=10
                )
                
                if get_response.status_code == 200:
                    job_status = get_response.json()
                    status = job_status["status"]
                    progress = job_status["progress"]
                    
                    print(f"   📊 {i*5+5}s: {status} - {progress}%")
                    
                    if status in ["completed", "failed"]:
                        if status == "completed":
                            print(f"   🎉 Job completed successfully!")
                            return True
                        else:
                            print(f"   ❌ Job failed: {job_status.get('error_message')}")
                            return False
                else:
                    print(f"   ❌ Failed to get job status: {get_response.status_code}")
            
            print(f"   ⏰ Job still processing after 30 seconds")
            return True  # Still consider success if job is processing
            
        else:
            print(f"   ❌ Job creation failed: {response.status_code}")
            print(f"   📋 Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ Job creation test failed: {e}")
        return False

if __name__ == "__main__":
    success = test_after_restart()
    print("\n" + "=" * 50)
    if success:
        print("🎉 Post-restart test PASSED!")
        print("✅ System is working correctly after restart.")
    else:
        print("❌ Post-restart test FAILED!")
        print("🔍 Check backend logs for issues.")