#!/usr/bin/env python3
"""Check if jobs are being processed."""

import requests
import json
import time

def get_token():
    """Get a valid token."""
    device_id = "test_device_123"
    
    # Initiate pairing
    pairing_request = {
        "device_id": device_id,
        "device_name": "Test Device",
        "app_version": "1.0.0"
    }
    
    response = requests.post("http://192.168.1.4:8888/api/pair", json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data["pairing_code"]
    
    # Complete pairing
    complete_request = {
        "pairingCode": pairing_code,
        "deviceName": "Test PC"
    }
    
    requests.post("http://192.168.1.4:8888/api/pair/complete", json=complete_request, timeout=10)
    
    # Get token
    status_request = {"pairingCode": pairing_code}
    response = requests.post("http://192.168.1.4:8888/api/pair/status", json=status_request, timeout=10)
    
    status_data = response.json()
    return status_data["authToken"]["token"]


def check_job_processing():
    """Check job processing status."""
    print("🔍 Checking Job Processing")
    print("=" * 30)
    
    # Get token
    token = get_token()
    print(f"✅ Got token: {token[:30]}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create a test job to see what happens
    print("\n📋 Creating test job with uploaded files...")
    
    job_data = {
        "processing_options": {
            "analysis_depth": "detailed",
            "language": "en",
            "include_nsfw": False,
            "max_characters": 10,
            "generate_embeddings": True
        },
        "idempotency_key": f"test-job-{int(time.time())}",
        "priority": 5
    }
    
    # Try to create job from the recent upload
    upload_id = "d3189082-4db2-4350-94d9-121f40a0d7b9"  # From recent logs
    
    response = requests.post(
        f"http://192.168.1.4:8888/api/jobs/from-upload?upload_id={upload_id}",
        headers=headers,
        json=job_data,
        timeout=10
    )
    
    print(f"Job Creation Status: {response.status_code}")
    
    if response.status_code == 200:
        job_data = response.json()
        job_id = job_data.get('job_id')
        print(f"✅ Job created: {job_id}")
        print(f"   Status: {job_data.get('status')}")
        print(f"   Progress: {job_data.get('progress', 0)}%")
        
        # Monitor job for a few seconds
        print(f"\n⏱️ Monitoring job progress...")
        
        for i in range(5):
            time.sleep(2)
            
            status_response = requests.get(
                f"http://192.168.1.4:8888/api/jobs/{job_id}",
                headers=headers,
                timeout=10
            )
            
            if status_response.status_code == 200:
                status_data = status_response.json()
                print(f"   {i*2+2}s: Status={status_data.get('status')}, Progress={status_data.get('progress', 0)}%")
                
                if status_data.get('status') in ['completed', 'failed']:
                    break
            else:
                print(f"   {i*2+2}s: Failed to get status")
                
    else:
        print(f"❌ Failed to create job: {response.text}")
    
    # Check backend capabilities
    print(f"\n🔧 Backend Capabilities:")
    
    health_response = requests.get("http://192.168.1.4:8888/health", timeout=10)
    if health_response.status_code == 200:
        health_data = health_response.json()
        capabilities = health_data.get('capabilities', {})
        
        print(f"   GPU: {capabilities.get('hasGPU', False)}")
        print(f"   Model Loaded: {capabilities.get('modelLoaded', False)}")
        print(f"   Max Jobs: {capabilities.get('maxConcurrentJobs', 0)}")
        print(f"   Formats: {capabilities.get('supportedFormats', 'unknown')}")
        print(f"   Features: {capabilities.get('features', 'unknown')}")
        
        # Check engine provenance
        engine_prov = capabilities.get('engine_provenance', {})
        if engine_prov:
            print(f"\n🤖 Engine Info:")
            print(f"   Engine: {engine_prov.get('engine', 'unknown')}")
            print(f"   Model: {engine_prov.get('model_id', 'unknown')}")
            print(f"   Hardware: {engine_prov.get('hardware', 'unknown')}")
            print(f"   Backend ID: {engine_prov.get('backend_id', 'unknown')}")


if __name__ == "__main__":
    check_job_processing()