#!/usr/bin/env python3
"""
Direct database cleanup for job queue.
WARNING: Only use when backend is stopped!
"""

import sys
import sqlite3
from pathlib import Path
from datetime import datetime

def clear_queue_direct():
    """Clear job queue directly from database."""
    print("⚠️ DIRECT DATABASE QUEUE CLEANUP")
    print("=" * 50)
    print("WARNING: This will permanently delete jobs from the database!")
    print("Make sure the backend is STOPPED before running this.")
    print()
    
    # Find database file
    db_paths = [
        "data/pc_backend.db",
        "pc-backend/data/pc_backend.db", 
        Path.home() / ".cache" / "pc-backend" / "pc_backend.db"
    ]
    
    db_path = None
    for path in db_paths:
        if Path(path).exists():
            db_path = str(path)
            break
    
    if not db_path:
        print("❌ Database file not found.")
        return
    
    print(f"📁 Database: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        
        # Show current status
        cursor = conn.execute("SELECT status, COUNT(*) as count FROM jobs GROUP BY status")
        print("\n📊 Current Status:")
        for row in cursor:
            print(f"  {row['status']}: {row['count']} jobs")
        
        # Get details of jobs to be deleted
        cursor = conn.execute("""
            SELECT id, status, device_id, created_at, comic_folders
            FROM jobs 
            WHERE status IN ('queued', 'processing', 'failed')
            ORDER BY created_at
        """)
        
        jobs_to_delete = cursor.fetchall()
        
        if not jobs_to_delete:
            print("\n✅ No jobs to delete.")
            conn.close()
            return
        
        print(f"\n🗑️ Jobs to be deleted ({len(jobs_to_delete)}):")
        for job in jobs_to_delete:
            job_id = job['id']
            status = job['status']
            created_at = job['created_at']
            
            # Parse comic folders
            import json
            try:
                folders = json.loads(job['comic_folders'] or '[]')
                folder_names = [f.get('name', 'Unknown') for f in folders]
                folder_display = ', '.join(folder_names[:2])
            except:
                folder_display = "Unknown"
            
            status_emoji = {
                "queued": "⏳",
                "processing": "🔄", 
                "failed": "❌"
            }.get(status, "❓")
            
            print(f"  {status_emoji} {job_id[:8]}... | {status:10} | {created_at[:19]} | {folder_display}")
        
        # Confirm deletion
        print(f"\n⚠️ This will DELETE {len(jobs_to_delete)} jobs and all associated data!")
        print("   - Job records")
        print("   - Comic folders")
        print("   - Image files") 
        print("   - Job events")
        print("   - Upload sessions")
        print()
        
        confirm = input("Type 'DELETE' to confirm: ").strip()
        
        if confirm != "DELETE":
            print("❌ Deletion cancelled.")
            conn.close()
            return
        
        print("\n🗑️ Deleting jobs...")
        
        deleted_counts = {
            'jobs': 0,
            'events': 0,
            'folders': 0,
            'images': 0,
            'uploads': 0
        }
        
        for job in jobs_to_delete:
            job_id = job['id']
            
            try:
                # Delete in correct order (foreign key constraints)
                
                # 1. Delete job events
                cursor = conn.execute("DELETE FROM job_events WHERE job_id = ?", (job_id,))
                deleted_counts['events'] += cursor.rowcount
                
                # 2. Delete image files
                cursor = conn.execute("""
                    DELETE FROM image_files 
                    WHERE folder_id IN (
                        SELECT id FROM comic_folders WHERE job_id = ?
                    )
                """, (job_id,))
                deleted_counts['images'] += cursor.rowcount
                
                # 3. Delete comic folders
                cursor = conn.execute("DELETE FROM comic_folders WHERE job_id = ?", (job_id,))
                deleted_counts['folders'] += cursor.rowcount
                
                # 4. Delete upload sessions (if applicable)
                try:
                    folders = json.loads(job['comic_folders'] or '[]')
                    for folder_data in folders:
                        if isinstance(folder_data, dict) and folder_data.get("path", "").startswith("upload://"):
                            upload_id = folder_data["path"].replace("upload://", "")
                            cursor = conn.execute("DELETE FROM uploads WHERE upload_id = ?", (upload_id,))
                            deleted_counts['uploads'] += cursor.rowcount
                except:
                    pass
                
                # 5. Delete the job itself
                cursor = conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
                deleted_counts['jobs'] += cursor.rowcount
                
                print(f"  ✅ Deleted {job_id[:8]}...")
                
            except Exception as e:
                print(f"  ❌ Failed to delete {job_id[:8]}...: {e}")
        
        # Commit all changes
        conn.commit()
        
        print(f"\n✅ Cleanup completed!")
        print(f"   📝 Jobs deleted: {deleted_counts['jobs']}")
        print(f"   📁 Folders deleted: {deleted_counts['folders']}")
        print(f"   🖼️ Images deleted: {deleted_counts['images']}")
        print(f"   📋 Events deleted: {deleted_counts['events']}")
        print(f"   📤 Uploads deleted: {deleted_counts['uploads']}")
        
        # Show final status
        cursor = conn.execute("SELECT status, COUNT(*) as count FROM jobs GROUP BY status")
        print(f"\n📊 Final Status:")
        for row in cursor:
            print(f"  {row['status']}: {row['count']} jobs")
        
        conn.close()
        
        print(f"\n🚀 Queue cleared! You can now restart the backend.")
        
    except Exception as e:
        print(f"❌ Error during cleanup: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Main function."""
    clear_queue_direct()

if __name__ == "__main__":
    main()