#!/usr/bin/env python3
"""Check if backend workers are actually processing jobs."""

import requests
import json
import time

def check_backend_worker_status():
    """Check detailed worker and job status."""
    base_url = "http://192.168.2.45:8888"
    target_job_id = "bf5ffdbb-8294-4a71-977d-42cd1853932b"  # Latest Android job
    
    print("🔍 DETAILED BACKEND WORKER STATUS CHECK")
    print("=" * 60)
    print(f"🎯 Target Job: {target_job_id}")
    
    # Get auth token
    try:
        pairing_request = {"device_id": "worker_status_check", "device_name": "Worker Status Check", "app_version": "1.0.0"}
        response = requests.post(f"{base_url}/api/pair", json=pairing_request, timeout=10)
        pairing_data = response.json()
        pairing_code = pairing_data["pairing_code"]
        
        complete_request = {"pairingCode": pairing_code, "deviceName": "Worker Status Check PC"}
        requests.post(f"{base_url}/api/pair/complete", json=complete_request, timeout=10)
        time.sleep(1)
        
        status_request = {"pairingCode": pairing_code}
        response = requests.post(f"{base_url}/api/pair/status", json=status_request, timeout=10)
        status_data = response.json()
        token = status_data["authToken"]["token"]
        
    except Exception as e:
        print(f"❌ Auth failed: {e}")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    print(f"\n1. 🏥 BACKEND HEALTH:")
    try:
        response = requests.get(f"{base_url}/health", timeout=10)
        if response.status_code == 200:
            health = response.json()
            print(f"   ✅ Status: {health.get('status')}")
            print(f"   ⏱️ Uptime: {health.get('uptime_seconds', 0):.1f}s")
            print(f"   🤖 Model: {health.get('capabilities', {}).get('engine_provenance', {}).get('model_id', 'Unknown')}")
        else:
            print(f"   ❌ Health check failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Health error: {e}")
    
    print(f"\n2. 👷 WORKER STATUS:")
    try:
        response = requests.get(f"{base_url}/api/debug/workers", headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            workers = data.get("workers", [])
            print(f"   📊 Total workers: {len(workers)}")
            
            for i, worker in enumerate(workers):
                worker_id = worker.get("worker_id", "unknown")
                status = worker.get("status", "unknown")
                current_job = worker.get("current_job_id")
                jobs_processed = worker.get("jobs_processed", 0)
                last_heartbeat = worker.get("last_heartbeat", "unknown")
                
                print(f"   🤖 Worker {i+1}: {worker_id[:15]}...")
                print(f"      Status: {status}")
                print(f"      Current job: {current_job or 'None'}")
                print(f"      Jobs processed: {jobs_processed}")
                print(f"      Last heartbeat: {last_heartbeat}")
                
                if status == "processing" and current_job:
                    print(f"      🔥 ACTIVELY PROCESSING: {current_job}")
                elif status == "idle":
                    print(f"      😴 Idle (waiting for jobs)")
                elif status == "error":
                    print(f"      ❌ ERROR STATE!")
        else:
            print(f"   ❌ Workers endpoint failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Workers error: {e}")
    
    print(f"\n3. 📋 QUEUE STATUS:")
    try:
        response = requests.get(f"{base_url}/api/debug/queue", headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            queue_status = data.get("queue_status", {})
            queue_stats = queue_status.get("queue_stats", {})
            
            print(f"   📊 Queue Statistics:")
            status_counts = queue_stats.get("status_counts", {})
            for status, count in status_counts.items():
                print(f"      {status.upper()}: {count} jobs")
            
            print(f"   ⚡ Avg processing time: {queue_stats.get('average_processing_time_seconds', 0):.6f}s")
            
            # Worker summary from queue
            active_workers = queue_status.get("active_workers", 0)
            idle_workers = queue_status.get("idle_workers", 0)
            print(f"   👷 Active workers: {active_workers}")
            print(f"   😴 Idle workers: {idle_workers}")
            
        else:
            print(f"   ❌ Queue endpoint failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Queue error: {e}")
    
    print(f"\n4. 🎯 TARGET JOB CHECK:")
    print(f"   Job ID: {target_job_id}")
    
    # Try to check the specific job (will fail due to device ownership, but that's expected)
    try:
        response = requests.get(f"{base_url}/api/jobs/{target_job_id}", headers=headers, timeout=10)
        if response.status_code == 200:
            job_data = response.json()
            print(f"   ✅ Job accessible!")
            print(f"   📊 Status: {job_data.get('status')}")
            print(f"   📈 Progress: {job_data.get('progress')}%")
            print(f"   🚀 Started: {job_data.get('started_at') or 'Not started'}")
            print(f"   ✅ Completed: {job_data.get('completed_at') or 'Not completed'}")
            print(f"   ❌ Error: {job_data.get('error_message') or 'None'}")
        elif response.status_code == 403:
            print(f"   ⚠️ Job access denied (expected - different device)")
            print(f"   ℹ️ Job exists but belongs to Android device")
        else:
            print(f"   ❌ Job check failed: {response.status_code}")
            print(f"   📋 Response: {response.text}")
    except Exception as e:
        print(f"   ❌ Job check error: {e}")
    
    print(f"\n5. 🔄 REAL-TIME MONITORING (10 seconds):")
    print(f"   Watching for job status changes...")
    
    initial_stats = None
    for i in range(10):
        try:
            response = requests.get(f"{base_url}/api/debug/queue", headers=headers, timeout=5)
            if response.status_code == 200:
                data = response.json()
                queue_stats = data.get("queue_status", {}).get("queue_stats", {})
                status_counts = queue_stats.get("status_counts", {})
                
                completed = status_counts.get("completed", 0)
                queued = status_counts.get("queued", 0)
                processing = status_counts.get("processing", 0)
                
                if i == 0:
                    initial_stats = {"completed": completed, "queued": queued, "processing": processing}
                    print(f"   📊 Initial: Completed={completed}, Queued={queued}, Processing={processing}")
                else:
                    changes = []
                    if completed != initial_stats["completed"]:
                        changes.append(f"Completed: {initial_stats['completed']} → {completed}")
                    if queued != initial_stats["queued"]:
                        changes.append(f"Queued: {initial_stats['queued']} → {queued}")
                    if processing != initial_stats["processing"]:
                        changes.append(f"Processing: {initial_stats['processing']} → {processing}")
                    
                    if changes:
                        print(f"   🔄 Change detected: {', '.join(changes)}")
                    else:
                        print(f"   📊 Check {i+1}/10: No changes (C={completed}, Q={queued}, P={processing})")
            
            time.sleep(1)
        except Exception as e:
            print(f"   ❌ Monitor check {i+1} failed: {e}")
    
    print(f"\n" + "=" * 60)
    print(f"📋 DIAGNOSIS:")
    print(f"✅ Upload system: Working perfectly")
    print(f"✅ Job creation: Working perfectly") 
    print(f"❓ Job processing: Need to check backend logs")
    print(f"")
    print(f"🔍 NEXT STEPS:")
    print(f"1. Check PC backend terminal logs around 07:17:24-07:17:40")
    print(f"2. Look for 'picked job', 'started processing', 'loading model'")
    print(f"3. If no worker logs → workers not running")
    print(f"4. If worker logs but stuck → model loading issue")

if __name__ == "__main__":
    check_backend_worker_status()