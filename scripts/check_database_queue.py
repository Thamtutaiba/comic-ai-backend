#!/usr/bin/env python3
"""
Direct database check for job queue status.
"""

import sys
import sqlite3
from pathlib import Path
from datetime import datetime

# Add pc-backend to path
sys.path.insert(0, str(Path(__file__).parent / "pc-backend"))

def check_database_queue():
    """Check job queue directly from database."""
    print("🔍 Checking job queue from database...")
    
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
        print("❌ Database file not found. Tried:")
        for path in db_paths:
            print(f"  - {path}")
        return
    
    print(f"📁 Using database: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        
        # Get job statistics
        cursor = conn.execute("""
            SELECT status, COUNT(*) as count 
            FROM jobs 
            GROUP BY status
            ORDER BY status
        """)
        
        stats = {}
        total_jobs = 0
        
        print("\n📊 Job Statistics:")
        for row in cursor:
            status = row['status']
            count = row['count']
            stats[status] = count
            total_jobs += count
            
            status_emoji = {
                "queued": "⏳",
                "processing": "🔄", 
                "completed": "✅",
                "failed": "❌",
                "cancelled": "🚫"
            }.get(status, "❓")
            
            print(f"  {status_emoji} {status:12}: {count:3d} jobs")
        
        print(f"  📝 Total jobs: {total_jobs}")
        
        # Show queued jobs in detail
        if stats.get("queued", 0) > 0:
            print(f"\n⏳ Queued Jobs (FIFO order):")
            cursor = conn.execute("""
                SELECT id, device_id, created_at, comic_folders, progress
                FROM jobs 
                WHERE status = 'queued'
                ORDER BY created_at ASC
            """)
            
            for i, row in enumerate(cursor, 1):
                job_id = row['id']
                device_id = row['device_id']
                created_at = row['created_at']
                progress = row['progress'] or 0
                
                # Parse comic folders to get names
                import json
                try:
                    folders = json.loads(row['comic_folders'] or '[]')
                    folder_names = [f.get('name', 'Unknown') for f in folders]
                    folder_display = ', '.join(folder_names[:2])
                    if len(folder_names) > 2:
                        folder_display += f" (+{len(folder_names)-2} more)"
                except:
                    folder_display = "Unknown folders"
                
                print(f"  #{i:2d}. {job_id[:8]}... | {device_id[:15]}... | {progress:5.1f}% | {created_at[:19]}")
                print(f"       📁 {folder_display}")
        
        # Show currently processing job
        cursor = conn.execute("""
            SELECT id, device_id, started_at, progress, current_task, comic_folders
            FROM jobs 
            WHERE status = 'processing'
            ORDER BY started_at ASC
            LIMIT 1
        """)
        
        processing_job = cursor.fetchone()
        if processing_job:
            print(f"\n🔄 Currently Processing:")
            job_id = processing_job['id']
            progress = processing_job['progress'] or 0
            current_task = processing_job['current_task'] or 'N/A'
            started_at = processing_job['started_at'] or 'N/A'
            
            # Parse comic folders
            import json
            try:
                folders = json.loads(processing_job['comic_folders'] or '[]')
                folder_names = [f.get('name', 'Unknown') for f in folders]
                folder_display = ', '.join(folder_names[:2])
            except:
                folder_display = "Unknown folders"
            
            print(f"  Job ID: {job_id}")
            print(f"  Progress: {progress:.1f}%")
            print(f"  Current Task: {current_task}")
            print(f"  Started: {started_at}")
            print(f"  📁 Folders: {folder_display}")
        
        # Show recent failed jobs
        if stats.get("failed", 0) > 0:
            print(f"\n❌ Recent Failed Jobs:")
            cursor = conn.execute("""
                SELECT id, error_message, updated_at
                FROM jobs 
                WHERE status = 'failed'
                ORDER BY updated_at DESC
                LIMIT 3
            """)
            
            for row in cursor:
                job_id = row['id']
                error = row['error_message'] or 'No error message'
                updated_at = row['updated_at']
                
                print(f"  🔸 {job_id[:8]}... | {updated_at[:19]}")
                print(f"     💬 {error[:80]}{'...' if len(error) > 80 else ''}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error checking database: {e}")
        import traceback
        traceback.print_exc()

def show_management_commands():
    """Show commands to manage the queue."""
    print("\n" + "=" * 60)
    print("💡 Queue Management Commands:")
    print()
    print("🔧 Start backend:")
    print("  cd pc-backend && python -m app.main")
    print()
    print("🗑️ Delete specific job (via API):")
    print("  curl -X DELETE 'http://192.168.2.45:8888/api/jobs/{job_id}/permanent' \\")
    print("       -H 'Authorization: Bearer {token}'")
    print()
    print("🧹 Clear entire queue (via API):")
    print("  curl -X DELETE 'http://192.168.2.45:8888/api/jobs/queue/clear?confirm=true' \\")
    print("       -H 'Authorization: Bearer {token}'")
    print()
    print("📊 Check queue status (via API):")
    print("  curl 'http://192.168.2.45:8888/api/jobs/queue/status' \\")
    print("       -H 'Authorization: Bearer {token}'")
    print()
    print("⚠️ Direct database cleanup (DANGEROUS - stop backend first):")
    print("  DELETE FROM jobs WHERE status = 'queued';")

def main():
    """Main function."""
    print("🚀 Direct Database Queue Check")
    print("=" * 60)
    
    check_database_queue()
    show_management_commands()

if __name__ == "__main__":
    main()