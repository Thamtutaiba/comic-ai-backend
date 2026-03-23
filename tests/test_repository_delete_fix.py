#!/usr/bin/env python3
"""
Test the repository delete method with a fresh job to isolate the issue.
"""

import sys
import os
import sqlite3

# Add the pc-backend directory to the path
sys.path.insert(0, 'pc-backend')

def create_test_job():
    """Create a test job directly in the database with all required fields."""
    
    db_path = 'pc-backend/data/pc_backend.db'
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create a simple test job with all required fields
        import uuid
        job_id = f"test-delete-job-{uuid.uuid4()}"
        device_id = "test-device-delete"
        
        # Insert job with all required fields
        cursor.execute("""
            INSERT INTO jobs (
                id, device_id, status, priority, created_at, updated_at,
                comic_folders, processing_options, progress, schema_version,
                folder_hashes, batch_hash, retry_count
            ) VALUES (?, ?, ?, ?, datetime('now'), datetime('now'), ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_id, device_id, "completed", 1,
            '[{"name": "test_folder", "path": "test_path", "image_count": 1}]',
            '{"test": true}',
            100.0,
            "1.1",  # schema_version
            '["test_hash"]',  # folder_hashes as JSON array
            "test_batch_hash",  # batch_hash
            0  # retry_count
        ))
        
        # Insert a comic folder
        folder_id = f"test-folder-{uuid.uuid4()}"
        cursor.execute("""
            INSERT INTO comic_folders (
                id, job_id, name, path, image_count, created_at
            ) VALUES (?, ?, ?, ?, ?, datetime('now'))
        """, (
            folder_id, job_id, "test_folder", "test_path", 1
        ))
        
        # Insert a job event
        cursor.execute("""
            INSERT INTO job_events (
                job_id, device_id, event_type, event_data, sequence_number, created_at
            ) VALUES (?, ?, ?, ?, ?, datetime('now'))
        """, (
            job_id, device_id, "job.created", '{"test": true}', 1
        ))
        
        conn.commit()
        conn.close()
        
        print(f"✅ Created test job: {job_id}")
        return job_id
        
    except Exception as e:
        print(f"❌ Failed to create test job: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return None

def test_repository_get_job(job_id):
    """Test if the repository can find the job."""
    
    try:
        from app.repository import get_job_repository
        
        repository = get_job_repository()
        
        print(f"\n🔍 Testing repository.get_job({job_id})...")
        job = repository.get_job(job_id)
        
        if job:
            print(f"✅ Repository found job: {job.job_id}")
            print(f"   Status: {job.status}")
            print(f"   Device: {job.device_id}")
            return True
        else:
            print(f"❌ Repository could not find job")
            return False
            
    except Exception as e:
        print(f"❌ Repository get_job error: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return False

def test_repository_delete(job_id):
    """Test the repository delete method."""
    
    try:
        from app.repository import get_job_repository
        
        repository = get_job_repository()
        
        print(f"\n🗑️ Testing repository.delete_job_permanently({job_id})...")
        success = repository.delete_job_permanently(job_id)
        
        if success:
            print(f"✅ Repository delete succeeded!")
        else:
            print(f"❌ Repository delete failed!")
        
        return success
        
    except Exception as e:
        print(f"❌ Repository delete error: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return False

def verify_job_deleted(job_id):
    """Verify the job was actually deleted from the database."""
    
    db_path = 'pc-backend/data/pc_backend.db'
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM jobs WHERE id = ?", (job_id,))
        job_exists = cursor.fetchone()
        
        cursor.execute("SELECT COUNT(*) FROM comic_folders WHERE job_id = ?", (job_id,))
        folders_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM job_events WHERE job_id = ?", (job_id,))
        events_count = cursor.fetchone()[0]
        
        conn.close()
        
        print(f"\n📊 Verification:")
        print(f"   Job exists: {'Yes' if job_exists else 'No'}")
        print(f"   Comic folders: {folders_count}")
        print(f"   Job events: {events_count}")
        
        if not job_exists and folders_count == 0 and events_count == 0:
            print(f"✅ Job completely deleted!")
            return True
        else:
            print(f"❌ Job not completely deleted!")
            return False
            
    except Exception as e:
        print(f"❌ Verification error: {e}")
        return False

def main():
    print("🔍 REPOSITORY DELETE TEST")
    print("=" * 50)
    
    # 1. Create a test job
    print("1. Creating test job...")
    job_id = create_test_job()
    if not job_id:
        return
    
    # 2. Test if repository can find the job
    print("\n2. Testing repository get_job...")
    if not test_repository_get_job(job_id):
        print("❌ Repository can't find job, skipping delete test")
        return
    
    # 3. Test repository delete
    print("\n3. Testing repository delete...")
    success = test_repository_delete(job_id)
    
    # 4. Verify deletion
    print("\n4. Verifying deletion...")
    verify_job_deleted(job_id)
    
    if success:
        print(f"\n✅ REPOSITORY DELETE WORKING!")
    else:
        print(f"\n❌ REPOSITORY DELETE STILL FAILING")

if __name__ == "__main__":
    main()