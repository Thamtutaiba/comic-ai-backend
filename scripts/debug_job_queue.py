#!/usr/bin/env python3
"""Debug job queue and worker status."""

import requests
import json

def debug_job_queue():
    """Debug job queue status."""
    base_url = "http://192.168.2.45:8888"
    
    print("🔍 Debugging Job Queue Status")
    print("=" * 50)
    
    # Check health endpoint
    print("\n1. Backend Health Check...")
    try:
        response = requests.get(f"{base_url}/health", timeout=10)
        if response.status_code == 200:
            health = response.json()
            print(f"   ✅ Status: {health.get('status')}")
            print(f"   ⏱️ Uptime: {health.get('uptime_seconds', 0):.1f}s")
            
            capabilities = health.get('capabilities', {})
            print(f"   🔧 CUDA: {capabilities.get('cuda_available')}")
            print(f"   🤖 Max jobs: {capabilities.get('max_concurrent_jobs')}")
            print(f"   📊 Active jobs: {capabilities.get('active_jobs', 'unknown')}")
            print(f"   📋 Queued jobs: {capabilities.get('queued_jobs', 'unknown')}")
        else:
            print(f"   ❌ Health check failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Health check error: {e}")
    
    # Check if there are any debug endpoints
    print("\n2. Checking Debug Endpoints...")
    debug_endpoints = [
        "/api/debug/queue",
        "/api/debug/workers", 
        "/api/debug/jobs",
        "/api/queue/status",
        "/api/workers/status",
        "/debug/queue",
        "/debug/workers"
    ]
    
    for endpoint in debug_endpoints:
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=5)
            if response.status_code == 200:
                print(f"   ✅ {endpoint}: Available")
                data = response.json()
                print(f"      📋 Response: {json.dumps(data, indent=2)[:200]}...")
            elif response.status_code == 404:
                print(f"   ❌ {endpoint}: Not found")
            else:
                print(f"   ⚠️ {endpoint}: {response.status_code}")
        except Exception as e:
            print(f"   ❌ {endpoint}: Error - {e}")
    
    # Try to get system status
    print("\n3. System Status Check...")
    try:
        response = requests.get(f"{base_url}/api/status", timeout=10)
        if response.status_code == 200:
            status = response.json()
            print(f"   ✅ System status available")
            print(f"   📋 Status: {json.dumps(status, indent=2)}")
        else:
            print(f"   ❌ System status failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ System status error: {e}")
    
    # Check model status
    print("\n4. Model Status Check...")
    try:
        response = requests.get(f"{base_url}/api/models", timeout=10)
        if response.status_code == 200:
            models = response.json()
            print(f"   ✅ Models endpoint available")
            print(f"   📋 Models: {json.dumps(models, indent=2)[:300]}...")
        else:
            print(f"   ❌ Models check failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Models check error: {e}")

if __name__ == "__main__":
    debug_job_queue()