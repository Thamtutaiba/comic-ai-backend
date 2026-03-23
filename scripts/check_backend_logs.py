#!/usr/bin/env python3
"""Check backend logs and status."""

import requests
import json

def check_backend_status():
    """Check backend status and logs."""
    base_url = "http://192.168.2.45:8888"
    
    print("🔍 Backend Status Check")
    print("=" * 50)
    
    # Check health
    print("\n1. Health Check...")
    try:
        response = requests.get(f"{base_url}/health", timeout=10)
        if response.status_code == 200:
            health = response.json()
            print(f"   ✅ Status: {health.get('status')}")
            print(f"   ⏱️ Uptime: {health.get('uptime_seconds', 0):.1f}s")
            
            capabilities = health.get('capabilities', {})
            print(f"   🔧 CUDA: {capabilities.get('cuda_available')}")
            print(f"   🤖 Max jobs: {capabilities.get('max_concurrent_jobs')}")
        else:
            print(f"   ❌ Health check failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Health check error: {e}")
    
    # Check if there are any worker status endpoints
    print("\n2. Looking for worker/queue endpoints...")
    endpoints_to_try = [
        "/api/debug",
        "/api/queue",
        "/api/workers", 
        "/api/system",
        "/api/status",
        "/debug",
        "/status",
        "/queue",
        "/workers"
    ]
    
    for endpoint in endpoints_to_try:
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=5)
            if response.status_code == 200:
                print(f"   ✅ {endpoint}: Available")
                try:
                    data = response.json()
                    print(f"      📋 Keys: {list(data.keys())}")
                except:
                    print(f"      📋 Response: {response.text[:100]}...")
            elif response.status_code == 401:
                print(f"   🔒 {endpoint}: Requires auth")
            elif response.status_code != 404:
                print(f"   ⚠️ {endpoint}: {response.status_code}")
        except Exception:
            pass
    
    # Check models endpoint
    print("\n3. Models Status...")
    try:
        response = requests.get(f"{base_url}/api/models", timeout=10)
        if response.status_code == 401:
            print("   🔒 Models endpoint requires authentication")
        elif response.status_code == 200:
            models = response.json()
            print(f"   ✅ Models available: {json.dumps(models, indent=2)[:200]}...")
        else:
            print(f"   ❌ Models check failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Models check error: {e}")

if __name__ == "__main__":
    check_backend_status()