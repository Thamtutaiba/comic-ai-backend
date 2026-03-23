#!/usr/bin/env python3
"""
Debug the repository get_job method to see why it can't find jobs.
"""

import sys
import os
import sqlite3

# Add the pc-backend directory to the path
sys.path.insert(0, 'pc-backend')

def check_job_in_database(job_id):
    """Check if job exists directly in database."""
    
    db_path = 'pc-backend/data/pc_backend.db'
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        row = cursor.fetchone()
        
        if row:
            print(f"✅ Job found in database:")
            for key in row.keys():
                value = row[key]
                if isinstance(value, str) and len(value) > 100:
                    value = value[:100] + "..."
                print(f"   {key}: {value}")
            return True
        else:
            print(f"❌ Job not found in database")
            return False
            
    except Exception as e:
        print(f"❌ Database check error: {e}")
        return False

def test_repository_get_job_debug(job_id):
    """Test repository get_job with detailed debugging."""
    
    try:
        from app.repository import get_job_repository
        
        repository = get_job_repository()
        
        print(f"\n🔍 Testing repository.get_job with debugging...")
        
        # Get the database connection directly
        with repository.db.get_connection() as conn:
            cursor = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
            row = cursor.fetchone()
            
            if row:
                print(f"✅ Raw database query found job")
                
                # Try to convert to JobMetadata
                try:
                    job_metadata = repository._row_to_job_metadata(row)
                    print(f"✅ Successfully converted to JobMetadata: {job_metadata.job_id}")
                    return job_metadata
                except Exception as e:
                    print(f"❌ Failed to convert to JobMetadata: {e}")
                    import traceback
                    print(f"   Full error: {traceback.format_exc()}")
                    return None
            else:
                print(f"❌ Raw database query found no job")
                return None
        
    except Exception as e:
        print(f"❌ Repository debug error: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return None

def create_minimal_test_job():
    """Create a minimal test job that should work with the repository."""
    
    db_path = 'pc-backend/data/pc_backend.db'
    
    try:
        # First, let's see what a real job looks like
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs LIMIT 1")
        sample_job = cursor.fetchone()
        
        if sample_job:
            print(f"📋 Sample job structure:")
            for key in sample_job.keys():
                value = sample_job[key]
                if isinstance(value, str) and len(value) > 50:
                    value = value[:50] + "..."
                print(f"   {key}: {value} ({type(sample_job[key]).__name__})")
        
        # Create a new job based on the sample
        import uuid
        job_id = f"test-minimal-{uuid.uuid4()}"
        device_id = "test-device-minimal"
        
        # Use the same structure as the sample job
        cursor.execute("""
            INSERT INTO jobs (
                id, device_id, status, priority, 
                created_at, updated_at,
                comic_folders, processing_options, 
                progress, schema_version, folder_hashes, 
                batch_hash, retry_count, idempotency_key,
                duplicate_of, started_at, completed_at,
                claimed_at, claimed_by, results,
                current_task, estimated_completion,
                error_message, error_category,
                cancel_requested, cancel_reason,
                custom_metadata, tags, progress_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_id, device_id, "completed", 1,
            "2026-01-03T10:00:00", "2026-01-03T10:00:00",  # ISO format timestamps
            '[{"name": "test_folder", "path": "test_path", "image_count": 1}]',
            '{"test": true}',
            100.0, "1.1", '["test_hash"]',
            "test_batch_hash", 0, None,
            None, None, None,
            None, None, None,
            None, None,
            None, None,
            False, None,
            '{}', '[]', None
        ))
        
        conn.commit()
        conn.close()
        
        print(f"\n✅ Created minimal test job: {job_id}")
        return job_id
        
    except Exception as e:
        print(f"❌ Failed to create minimal test job: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return None

def main():
    print("🔍 REPOSITORY GET_JOB DEBUG")
    print("=" * 50)
    
    # 1. Create a minimal test job
    print("1. Creating minimal test job...")
    job_id = create_minimal_test_job()
    if not job_id:
        return
    
    # 2. Check if job exists in database
    print(f"\n2. Checking job in database...")
    if not check_job_in_database(job_id):
        return
    
    # 3. Test repository get_job with debugging
    print(f"\n3. Testing repository get_job...")
    job = test_repository_get_job_debug(job_id)
    
    if job:
        print(f"\n✅ REPOSITORY GET_JOB WORKING!")
        
        # Now test delete
        print(f"\n4. Testing repository delete...")
        try:
            from app.repository import get_job_repository
            repository = get_job_repository()
            success = repository.delete_job_permanently(job_id)
            
            if success:
                print(f"✅ REPOSITORY DELETE WORKING!")
            else:
                print(f"❌ Repository delete failed")
                
        except Exception as e:
            print(f"❌ Repository delete error: {e}")
    else:
        print(f"\n❌ REPOSITORY GET_JOB STILL FAILING")

if __name__ == "__main__":
    main()