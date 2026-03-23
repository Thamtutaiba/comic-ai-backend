#!/usr/bin/env python3
"""
Test direct database deletion to isolate the issue.
"""

import sqlite3
import sys
import os

# Add the pc-backend directory to the path
sys.path.insert(0, 'pc-backend')

def test_direct_delete():
    """Test direct deletion using the same logic as the repository."""
    
    db_path = 'pc-backend/data/pc_backend.db'
    
    if not os.path.exists(db_path):
        print("❌ Database file not found")
        return
    
    try:
        # Get a job to test with
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get the most recent job
        cursor.execute("SELECT id, status, device_id FROM jobs ORDER BY created_at DESC LIMIT 1")
        job = cursor.fetchone()
        
        if not job:
            print("❌ No jobs found to test with")
            return
        
        job_id = job['id']
        print(f"🧪 Testing direct delete with job: {job_id}")
        print(f"   Status: {job['status']}")
        print(f"   Device: {job['device_id']}")
        
        # Start transaction
        conn.execute("BEGIN TRANSACTION")
        
        try:
            # 1. Delete job events
            print(f"\n🔄 Step 1: Deleting job events...")
            cursor.execute("DELETE FROM job_events WHERE job_id = ?", (job_id,))
            events_deleted = cursor.rowcount
            print(f"   ✅ Deleted {events_deleted} job events")
            
            # 2. Delete image files associated with comic folders
            print(f"\n🔄 Step 2: Deleting image files...")
            cursor.execute("""
                DELETE FROM image_files 
                WHERE folder_id IN (
                    SELECT id FROM comic_folders WHERE job_id = ?
                )
            """, (job_id,))
            images_deleted = cursor.rowcount
            print(f"   ✅ Deleted {images_deleted} image files")
            
            # 3. Delete comic folders
            print(f"\n🔄 Step 3: Deleting comic folders...")
            cursor.execute("DELETE FROM comic_folders WHERE job_id = ?", (job_id,))
            folders_deleted = cursor.rowcount
            print(f"   ✅ Deleted {folders_deleted} comic folders")
            
            # 4. Delete uploads if any
            print(f"\n🔄 Step 4: Deleting uploads...")
            cursor.execute("DELETE FROM uploads WHERE job_id = ?", (job_id,))
            uploads_deleted = cursor.rowcount
            print(f"   ✅ Deleted {uploads_deleted} uploads")
            
            # 5. Delete conversations
            print(f"\n🔄 Step 5: Deleting conversations...")
            cursor.execute("DELETE FROM conversations WHERE job_id = ?", (job_id,))
            conversations_deleted = cursor.rowcount
            print(f"   ✅ Deleted {conversations_deleted} conversations")
            
            # 6. Finally, delete the job itself
            print(f"\n🔄 Step 6: Deleting job...")
            cursor.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            job_deleted = cursor.rowcount
            print(f"   ✅ Deleted {job_deleted} job records")
            
            if job_deleted == 0:
                print(f"   ❌ Job was not deleted!")
                # Check if job still exists
                cursor.execute("SELECT id FROM jobs WHERE id = ?", (job_id,))
                exists = cursor.fetchone()
                if exists:
                    print(f"   ❌ Job still exists in database")
                else:
                    print(f"   ⚠️ Job doesn't exist but rowcount was 0")
            
            # Commit the transaction
            conn.commit()
            print(f"\n✅ Transaction committed successfully!")
            
            # Verify deletion
            cursor.execute("SELECT id FROM jobs WHERE id = ?", (job_id,))
            still_exists = cursor.fetchone()
            
            if still_exists:
                print(f"❌ Job still exists after deletion!")
            else:
                print(f"✅ Job successfully deleted from database")
            
        except Exception as e:
            print(f"❌ Delete operation failed: {e}")
            conn.rollback()
            print(f"   Transaction rolled back")
            
            # Print more details about the error
            import traceback
            print(f"   Full error: {traceback.format_exc()}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Database error: {e}")

def test_repository_delete():
    """Test deletion using the repository method."""
    
    print(f"\n" + "=" * 50)
    print(f"🧪 TESTING REPOSITORY DELETE METHOD")
    print(f"=" * 50)
    
    try:
        from app.repository import get_job_repository
        
        repository = get_job_repository()
        
        # Get a job to test with
        conn = sqlite3.connect('pc-backend/data/pc_backend.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM jobs ORDER BY created_at DESC LIMIT 1")
        job = cursor.fetchone()
        conn.close()
        
        if not job:
            print("❌ No jobs found to test with")
            return
        
        job_id = job['id']
        print(f"🧪 Testing repository delete with job: {job_id}")
        
        # Try the repository delete method
        success = repository.delete_job_permanently(job_id)
        
        if success:
            print(f"✅ Repository delete succeeded!")
        else:
            print(f"❌ Repository delete failed!")
        
    except Exception as e:
        print(f"❌ Repository delete error: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")

def main():
    print("🔍 DIRECT DELETE TEST")
    print("=" * 50)
    
    test_direct_delete()
    test_repository_delete()

if __name__ == "__main__":
    main()