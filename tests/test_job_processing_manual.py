#!/usr/bin/env python3
"""Manually test job processing components."""

import sys
import os
import sqlite3
from datetime import datetime

# Add the backend path to sys.path
sys.path.insert(0, 'pc-backend')

def test_job_processing():
    """Test job processing components manually."""
    print("🔧 Manual Job Processing Test")
    print("=" * 50)
    
    # Change to backend directory
    if os.path.exists('pc-backend'):
        os.chdir('pc-backend')
        print("📁 Changed to pc-backend directory")
    
    # Test 1: Check database directly
    print("\n1. Database Direct Check...")
    try:
        db_path = "data/pc_backend.db"
        if not os.path.exists(db_path):
            db_path = "../data/pc_backend.db"
        
        if os.path.exists(db_path):
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            
            # Count jobs by status
            cursor = conn.execute("""
                SELECT status, COUNT(*) as count 
                FROM jobs 
                GROUP BY status
            """)
            
            status_counts = cursor.fetchall()
            print(f"   📊 Job counts by status:")
            for row in status_counts:
                print(f"      {row['status']}: {row['count']}")
            
            # Show jobs that should be processable
            cursor = conn.execute("""
                SELECT id, status, progress, claimed_at, claimed_by, error_message
                FROM jobs 
                WHERE status IN ('queued', 'processing')
                ORDER BY created_at ASC
                LIMIT 5
            """)
            
            processable_jobs = cursor.fetchall()
            print(f"   📋 Processable jobs:")
            for job in processable_jobs:
                print(f"      🔹 {job['id'][:8]}... - {job['status']} (claimed by: {job['claimed_by']})")
                if job['error_message']:
                    print(f"         Error: {job['error_message']}")
            
            conn.close()
        else:
            print(f"   ❌ Database not found at {db_path}")
    except Exception as e:
        print(f"   ❌ Database check failed: {e}")
    
    # Test 2: Try to import and test components
    print("\n2. Component Import Test...")
    try:
        # Test repository
        from app.repository import get_job_repository
        repo = get_job_repository()
        print(f"   ✅ Repository imported successfully")
        
        # Test job queue
        from app.job_queue import get_job_queue
        queue = get_job_queue()
        print(f"   ✅ Job queue imported successfully")
        
        # Test AI processor
        from app.ai.job_processor import get_ai_job_processor
        ai_processor = get_ai_job_processor()
        print(f"   ✅ AI processor imported successfully")
        
    except Exception as e:
        print(f"   ❌ Component import failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 3: Check job queue status
    print("\n3. Job Queue Status Test...")
    try:
        queue_status = queue.get_queue_status()
        print(f"   📊 Queue status:")
        print(f"      Workers: {queue_status.get('worker_count', 0)}")
        print(f"      Active: {queue_status.get('active_workers', 0)}")
        print(f"      Idle: {queue_status.get('idle_workers', 0)}")
        
        workers = queue_status.get('workers', [])
        for i, worker in enumerate(workers):
            print(f"      Worker {i+1}: {worker.get('status', 'unknown')} - {worker.get('worker_id', 'no-id')}")
            if worker.get('current_job_id'):
                print(f"         Processing: {worker['current_job_id']}")
        
    except Exception as e:
        print(f"   ❌ Queue status failed: {e}")
        import traceback
        traceback.print_exc()
    
    # Test 4: Check AI processor status
    print("\n4. AI Processor Status Test...")
    try:
        ai_status = ai_processor.get_status()
        print(f"   📊 AI processor status:")
        print(f"      Initialized: {ai_status.get('initialized', False)}")
        print(f"      Model loaded: {ai_status.get('model_status', {}).get('model_loaded', False)}")
        print(f"      Hardware: {ai_status.get('hardware_backend', 'unknown')}")
        
        if 'error' in ai_status:
            print(f"      ❌ Error: {ai_status['error']}")
        
    except Exception as e:
        print(f"   ❌ AI processor status failed: {e}")
        import traceback
        traceback.print_exc()
    
    # Test 5: Try to manually claim a job
    print("\n5. Manual Job Claim Test...")
    try:
        # Try to claim a job like a worker would
        claimed_job = repo.claim_next_job("test_worker_manual")
        
        if claimed_job:
            print(f"   ✅ Successfully claimed job: {claimed_job.job_id}")
            print(f"      Status: {claimed_job.status}")
            print(f"      Progress: {claimed_job.progress}")
            print(f"      Claimed by: {claimed_job.claimed_by}")
        else:
            print(f"   📭 No jobs available to claim")
        
    except Exception as e:
        print(f"   ❌ Job claim failed: {e}")
        import traceback
        traceback.print_exc()
    
    return True

if __name__ == "__main__":
    success = test_job_processing()
    print("\n" + "=" * 50)
    if success:
        print("✅ Manual job processing test completed!")
    else:
        print("❌ Manual job processing test failed!")
    
    sys.exit(0 if success else 1)