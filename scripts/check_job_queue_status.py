#!/usr/bin/env python3
"""
Check the current job queue and worker status.
"""

import requests
import json

# Use localhost since backend is running locally
BASE_URL = "http://localhost:8888"

def check_queue_status():
    """Check job queue status via debug endpoint."""
    try:
        response = requests.get(f"{BASE_URL}/api/debug/queue", timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Job Queue Status:")
            print(json.dumps(data, indent=2))
            return data
        else:
            print(f"❌ Queue status failed: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Queue status error: {e}")
        return None

def check_worker_status():
    """Check worker status via debug endpoint."""
    try:
        response = requests.get(f"{BASE_URL}/api/debug/workers", timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            print("\n✅ Worker Status:")
            print(json.dumps(data, indent=2))
            return data
        else:
            print(f"❌ Worker status failed: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Worker status error: {e}")
        return None

def check_backend_health():
    """Check if backend is healthy."""
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            health_data = response.json()
            print(f"✅ Backend healthy: {health_data}")
            return True
        else:
            print(f"❌ Backend unhealthy: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Backend health check failed: {e}")
        return False

def main():
    print("🔍 JOB QUEUE STATUS CHECK")
    print("=" * 50)
    
    # 1. Check backend health
    print("\n1. Checking backend health...")
    if not check_backend_health():
        print("❌ Backend is not healthy, exiting")
        return
    
    # 2. Check queue status
    print("\n2. Checking job queue status...")
    queue_status = check_queue_status()
    
    # 3. Check worker status
    print("\n3. Checking worker status...")
    worker_status = check_worker_status()
    
    # 4. Analysis
    print("\n" + "=" * 50)
    print("📊 ANALYSIS:")
    
    if queue_status and worker_status:
        workers = worker_status.get('workers', [])
        if not workers:
            print("❌ No workers found - job processing will not work")
        else:
            idle_workers = [w for w in workers if w.get('status') == 'idle']
            processing_workers = [w for w in workers if w.get('status') == 'processing']
            
            print(f"✅ Found {len(workers)} workers:")
            print(f"   - {len(idle_workers)} idle")
            print(f"   - {len(processing_workers)} processing")
            
            if idle_workers:
                print("✅ Workers are available to process jobs")
            else:
                print("⚠️ No idle workers available")
        
        queue_stats = queue_status.get('queue_statistics', {})
        queued = queue_stats.get('queued', 0)
        processing = queue_stats.get('processing', 0)
        
        print(f"\n📋 Queue: {queued} queued, {processing} processing")
        
        if queued > 0 and len(idle_workers) > 0:
            print("⚠️ Jobs are queued but workers are idle - possible processing issue")
        elif queued > 0:
            print("✅ Jobs are queued and will be processed when workers become available")
        else:
            print("✅ No jobs in queue")
    
    else:
        print("❌ Could not get complete status information")

if __name__ == "__main__":
    main()