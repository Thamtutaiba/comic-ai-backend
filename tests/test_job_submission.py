#!/usr/bin/env python3
"""Test job submission and processing."""

import requests
import json
import time

BASE_URL = "http://192.168.1.4:8888"

def submit_test_job():
    """Submit test job with PC path."""
    print("📝 Submitting test job...")
    try:
        response = requests.post(f"{BASE_URL}/api/test/submit-test-job")
        print(f"Submit Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Job submitted!")
            print(f"Job ID: {data.get('job_id', 'Unknown')}")
            print(f"Test folder: {data.get('test_folder', 'Unknown')}")
            print(f"Status: {data.get('status', 'Unknown')}")
            return data.get('job_id')
        else:
            print(f"❌ Submit failed: {response.text}")
            return None
            
    except Exception as e:
        print(f"Submit error: {e}")
        return None

def check_job_status(job_id):
    """Check job status."""
    try:
        response = requests.get(f"{BASE_URL}/api/test/job-status/{job_id}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print(f"📊 Job Status:")
                print(f"   Status: {data.get('status', 'Unknown')}")
                print(f"   Progress: {data.get('progress', 0)}%")
                print(f"   Current task: {data.get('current_task', 'None')}")
                print(f"   Claimed by: {data.get('claimed_by', 'None')}")
                print(f"   Started at: {data.get('started_at', 'None')}")
                print(f"   Error: {data.get('error_message', 'None')}")
                return data
            else:
                print(f"❌ Job not found: {data.get('error')}")
                return None
        else:
            print(f"❌ Status check failed: {response.text}")
            return None
            
    except Exception as e:
        print(f"Status check error: {e}")
        return None

def check_workers():
    """Check worker status."""
    try:
        response = requests.get(f"{BASE_URL}/api/test/worker-status")
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                status = data['worker_status']
                print(f"👷 Worker Status:")
                print(f"   Total workers: {status.get('worker_count', 0)}")
                print(f"   Active workers: {status.get('active_workers', 0)}")
                print(f"   Idle workers: {status.get('idle_workers', 0)}")
                
                workers = status.get('workers', [])
                for worker in workers:
                    print(f"   - {worker['worker_id']}: {worker['status']} (jobs: {worker['jobs_processed']})")
                
                return status
            else:
                print(f"❌ Worker check failed: {data.get('error')}")
                return None
        else:
            print(f"❌ Worker check failed: {response.text}")
            return None
            
    except Exception as e:
        print(f"Worker check error: {e}")
        return None

def main():
    """Main test function."""
    print("🧪 Testing Job Submission and Processing")
    print("=" * 50)
    
    # Check workers first
    print("1️⃣ Checking workers...")
    check_workers()
    
    # Submit test job
    print("\n2️⃣ Submitting test job...")
    job_id = submit_test_job()
    
    if not job_id:
        print("❌ Failed to submit job")
        return
    
    # Monitor job for 30 seconds
    print(f"\n3️⃣ Monitoring job {job_id} for 30 seconds...")
    
    for i in range(6):  # Check every 5 seconds for 30 seconds
        print(f"\n--- Check {i+1}/6 ---")
        
        job_status = check_job_status(job_id)
        
        if job_status:
            status = job_status.get('status')
            if status in ['completed', 'failed', 'cancelled']:
                print(f"\n🏁 Job finished with status: {status}")
                break
        
        if i < 5:  # Don't sleep on last iteration
            print("⏳ Waiting 5 seconds...")
            time.sleep(5)
    
    print("\n4️⃣ Final worker check...")
    check_workers()
    
    print("\n🎯 Test complete!")

if __name__ == "__main__":
    main()