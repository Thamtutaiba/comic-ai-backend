#!/usr/bin/env python3
"""Debug database and job queue issues."""

import sqlite3
import sys
import os
import json
from pathlib import Path
from datetime import datetime

# Add the backend path to sys.path so we can import modules
sys.path.insert(0, 'pc-backend')

def check_database():
    """Check database status and content."""
    print("🗄️ Database Status Check")
    print("=" * 50)
    
    # Find database file
    possible_paths = [
        "pc-backend/data/pc_backend.db",
        "pc-backend/pc_backend.db", 
        os.path.expanduser("~/.cache/pc-backend/pc_backend.db"),
        os.path.expanduser("~/AppData/Local/pc-backend/pc_backend.db"),
        "data/pc_backend.db",
        "pc_backend.db"
    ]
    
    db_path = None
    for path in possible_paths:
        if os.path.exists(path):
            db_path = path
            break
    
    if not db_path:
        print("❌ Database file not found in any of these locations:")
        for path in possible_paths:
            print(f"   - {path}")
        return False
    
    print(f"✅ Database found: {db_path}")
    print(f"📊 Size: {os.path.getsize(db_path)} bytes")
    
    try:
        # Connect to database
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        
        # Check tables
        print("\n📋 Database Tables:")
        cursor = conn.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        
        tables = cursor.fetchall()
        for table in tables:
            table_name = table['name']
            
            # Count rows in each table
            count_cursor = conn.execute(f"SELECT COUNT(*) as count FROM {table_name}")
            count = count_cursor.fetchone()['count']
            
            print(f"   ✅ {table_name}: {count} rows")
        
        # Check jobs specifically
        print("\n📋 Jobs Analysis:")
        cursor = conn.execute("""
            SELECT status, COUNT(*) as count 
            FROM jobs 
            GROUP BY status
        """)
        
        status_counts = cursor.fetchall()
        if status_counts:
            for row in status_counts:
                print(f"   📊 {row['status']}: {row['count']} jobs")
        else:
            print("   📭 No jobs found")
        
        # Show recent jobs
        print("\n📋 Recent Jobs (last 5):")
        cursor = conn.execute("""
            SELECT id, device_id, status, progress, created_at, error_message
            FROM jobs 
            ORDER BY created_at DESC 
            LIMIT 5
        """)
        
        recent_jobs = cursor.fetchall()
        for job in recent_jobs:
            print(f"   🔹 {job['id'][:8]}... - {job['status']} ({job['progress']}%)")
            print(f"      Created: {job['created_at']}")
            if job['error_message']:
                print(f"      Error: {job['error_message']}")
        
        # Check job events
        print("\n📋 Job Events (last 10):")
        cursor = conn.execute("""
            SELECT job_id, event_type, sequence_number, created_at
            FROM job_events 
            ORDER BY sequence_number DESC 
            LIMIT 10
        """)
        
        events = cursor.fetchall()
        for event in events:
            print(f"   🔸 {event['job_id'][:8]}... - {event['event_type']} (seq: {event['sequence_number']})")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False

def test_repository():
    """Test repository operations."""
    print("\n🔧 Repository Test")
    print("=" * 50)
    
    try:
        from app.repository import get_job_repository
        from app.database import get_database_manager
        
        # Initialize database
        db_manager = get_database_manager()
        print(f"✅ Database manager initialized")
        print(f"📍 Database path: {db_manager.db_path}")
        
        # Test repository
        repo = get_job_repository()
        print(f"✅ Repository initialized")
        
        # Test basic operations
        print("\n🧪 Testing repository operations...")
        
        # Test job statistics
        try:
            stats = repo.get_job_statistics()
            print(f"✅ Job statistics: {stats}")
        except Exception as e:
            print(f"❌ Job statistics failed: {e}")
        
        # Test listing jobs
        try:
            jobs = repo.list_jobs(limit=5)
            print(f"✅ Listed {len(jobs)} jobs")
            for job in jobs:
                print(f"   🔹 {job.job_id[:8]}... - {job.status} ({job.progress}%)")
        except Exception as e:
            print(f"❌ List jobs failed: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Repository test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_job_queue():
    """Test job queue system."""
    print("\n⚙️ Job Queue Test")
    print("=" * 50)
    
    try:
        from app.job_queue import get_job_queue
        from app.ai.job_processor import get_ai_job_processor
        
        # Test job queue
        job_queue = get_job_queue()
        print(f"✅ Job queue initialized")
        
        # Get queue status
        try:
            status = job_queue.get_queue_status()
            print(f"✅ Queue status: {json.dumps(status, indent=2, default=str)}")
        except Exception as e:
            print(f"❌ Queue status failed: {e}")
        
        # Test AI processor
        try:
            ai_processor = get_ai_job_processor()
            print(f"✅ AI processor initialized")
            
            processor_status = ai_processor.get_status()
            print(f"✅ AI processor status: {json.dumps(processor_status, indent=2, default=str)}")
        except Exception as e:
            print(f"❌ AI processor test failed: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Job queue test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main debug function."""
    print("🔍 PC Backend Debug Tool")
    print("=" * 50)
    
    # Change to the correct directory
    if os.path.exists('pc-backend'):
        os.chdir('pc-backend')
        print("📁 Changed to pc-backend directory")
    
    success = True
    
    # Check database
    if not check_database():
        success = False
    
    # Test repository
    if not test_repository():
        success = False
    
    # Test job queue
    if not test_job_queue():
        success = False
    
    print("\n" + "=" * 50)
    if success:
        print("✅ All tests passed!")
    else:
        print("❌ Some tests failed - check output above")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)