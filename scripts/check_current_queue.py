#!/usr/bin/env python3
"""
Quick script to check current job queue status.
"""

import requests
import json
import sys

# Configuration
BASE_URL = "http://192.168.2.45:8888"
DEVICE_ID = "mobile_1767323760815_bgk4bb54u"  # Your actual mobile device ID

def get_auth_token():
    """Get authentication token."""
    try:
        # Use your actual device ID for pairing
        pair_response = requests.post(f"{BASE_URL}/api/auth/pair", json={
            "device_id": DEVICE_ID,
            "device_name": "Mobile Device",
            "device_type": "mobile"
        })
        
        if pair_response.status_code == 200:
            pair_data = pair_response.json()
            return pair_data.get("access_token")
        else:
            print(f"Failed to pair device: {pair_response.status_code}")
            return None
            
    except Exception as e:
        print(f"Error getting auth token: {e}")
        return None

def check_queue_status():
    """Check current queue status."""
    print("🔍 Checking current job queue status...")
    
    token = get_auth_token()
    if not token:
        print("❌ Failed to get authentication token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    try:
        # Get queue status
        response = requests.get(f"{BASE_URL}/api/jobs/queue/status", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            queue_status = data.get("queue_status", {})
            
            print("📊 Current Queue Status:")
            print(f"  📝 Total jobs: {queue_status.get('total_jobs', 0)}")
            print(f"  ⏳ Queued (waiting): {queue_status.get('queued', 0)}")
            print(f"  🔄 Processing: {queue_status.get('processing', 0)}")
            print(f"  ✅ Completed: {queue_status.get('completed', 0)}")
            print(f"  ❌ Failed: {queue_status.get('failed', 0)}")
            print(f"  🚫 Cancelled: {queue_status.get('cancelled', 0)}")
            
            current_job = queue_status.get("current_processing_job")
            if current_job:
                print(f"\n🔄 Currently Processing:")
                print(f"  Job ID: {current_job['job_id']}")
                print(f"  Progress: {current_job['progress']}%")
                print(f"  Current Task: {current_job.get('current_task', 'N/A')}")
                print(f"  Started: {current_job.get('started_at', 'N/A')}")
            
            queue_positions = queue_status.get("queue_position", {})
            if queue_positions:
                print(f"\n⏳ Queue Positions:")
                for job_id, position in queue_positions.items():
                    print(f"  #{position}: {job_id}")
            
            estimated_wait = queue_status.get("estimated_wait_time_minutes", 0)
            if estimated_wait > 0:
                print(f"\n⏰ Estimated wait time: {estimated_wait} minutes")
            
        else:
            print(f"❌ Failed to get queue status: {response.status_code}")
            print(response.text)
            
    except Exception as e:
        print(f"❌ Error checking queue: {e}")

def list_all_jobs():
    """List all jobs with details."""
    print("\n📋 Listing all jobs...")
    
    token = get_auth_token()
    if not token:
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    try:
        response = requests.get(f"{BASE_URL}/api/jobs?page_size=50", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            jobs = data.get("jobs", [])
            
            if not jobs:
                print("  📭 No jobs found")
                return
            
            print(f"  📊 Found {len(jobs)} jobs:")
            
            for i, job in enumerate(jobs, 1):
                status_emoji = {
                    "queued": "⏳",
                    "processing": "🔄", 
                    "completed": "✅",
                    "failed": "❌",
                    "cancelled": "🚫"
                }.get(job["status"], "❓")
                
                print(f"  {i:2d}. {status_emoji} {job['job_id'][:8]}... | {job['status']:10} | {job['progress']:5.1f}% | {job['created_at'][:19]}")
                
                # Show comic folders
                folders = job.get("comic_folders", [])
                if folders:
                    folder_names = [f.get("name", "Unknown") for f in folders]
                    print(f"      📁 Folders: {', '.join(folder_names[:2])}" + ("..." if len(folder_names) > 2 else ""))
        
        else:
            print(f"❌ Failed to list jobs: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error listing jobs: {e}")

def main():
    """Main function."""
    print("🚀 Checking Current Job Queue...")
    print("=" * 60)
    
    check_queue_status()
    list_all_jobs()
    
    print("\n" + "=" * 60)
    print("💡 To manage the queue:")
    print("  - Delete specific job: DELETE /api/jobs/{job_id}/permanent")
    print("  - Clear entire queue: DELETE /api/jobs/queue/clear?confirm=true")
    print("  - Check status: GET /api/jobs/queue/status")

if __name__ == "__main__":
    main()