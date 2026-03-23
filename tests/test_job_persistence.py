#!/usr/bin/env python3
"""Test job persistence across backend restarts."""

import sys
import os
sys.path.append('pc-backend')

from app.repository import get_job_repository
import time

def test_job_persistence():
    """Test that jobs persist in database across restarts."""
    print("💾 Testing Job Persistence")
    print("=" * 50)
    
    repository = get_job_repository()
    
    # Check existing jobs
    with repository.db.get_connection() as conn:
        cursor = conn.execute('SELECT COUNT(*) as count FROM jobs')
        existing_count = cursor.fetchone()['count']
        print(f"📋 Existing jobs in database: {existing_count}")
        
        # List recent jobs
        cursor = conn.execute('''
            SELECT id, device_id, status, created_at, error_message 
            FROM jobs 
            ORDER BY created_at DESC 
            LIMIT 10
        ''')
        jobs = cursor.fetchall()
        
        print(f"\n📋 Recent jobs:")
        for job in jobs:
            job_id = job['id'][:8] + "..."
            status = job['status']
            device = job['device_id']
            created = job['created_at']
            error = job['error_message'][:50] + "..." if job['error_message'] else "None"
            
            print(f"   {job_id} | {status:10} | {device} | {created} | {error}")
    
    # Create a new test job
    device_id = f"persistence-test-{int(time.time())}"
    repository.create_paired_device(device_id, "Persistence Test Device")
    
    job, _ = repository.create_job(
        device_id=device_id,
        comic_folders=[{"name": "Persistence Test Comic", "path": "/test/path"}],
        processing_options={"analysis_depth": "basic"},
        idempotency_key=f"persistence-{int(time.time())}"
    )
    
    print(f"\n✅ Created new test job: {job.job_id}")
    print(f"📱 Device: {device_id}")
    
    # Verify it's in the database
    retrieved_job = repository.get_job(job.job_id)
    if retrieved_job:
        print(f"✅ Job successfully retrieved from database")
        print(f"   Status: {retrieved_job.status}")
        print(f"   Created: {retrieved_job.created_at}")
    else:
        print(f"❌ Job not found in database!")
    
    # Show final count
    with repository.db.get_connection() as conn:
        cursor = conn.execute('SELECT COUNT(*) as count FROM jobs')
        final_count = cursor.fetchone()['count']
        print(f"\n📊 Total jobs in database: {final_count}")
        
        cursor = conn.execute('SELECT COUNT(*) as count FROM paired_devices')
        device_count = cursor.fetchone()['count']
        print(f"📱 Total devices in database: {device_count}")
    
    print(f"\n💡 Database location: {os.path.abspath(repository.db.db_path)}")
    print(f"💾 This data will persist across backend restarts!")
    
    return job.job_id

if __name__ == "__main__":
    job_id = test_job_persistence()
    print(f"\n🔍 To test persistence, restart the backend and check for job: {job_id}")