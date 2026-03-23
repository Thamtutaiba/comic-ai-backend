#!/usr/bin/env python3
"""
Clear completed/failed jobs from database
"""

import sqlite3

DB_PATH = "pc-backend/data/pc_backend.db"

def clear_completed_jobs():
    print("🧹 CLEAR COMPLETED JOBS")
    print("=" * 50)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check current jobs
        print("\n1. Current jobs by status:")
        cursor.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")
        status_counts = cursor.fetchall()
        for status, count in status_counts:
            print(f"   {status}: {count}")
        
        # Ask for confirmation
        print(f"\n⚠️ This will DELETE completed and failed jobs!")
        confirm = input("Continue? (yes/no): ").lower().strip()
        
        if confirm == 'yes':
            # Delete completed and failed jobs
            cursor.execute("DELETE FROM jobs WHERE status IN ('completed', 'failed')")
            deleted = cursor.rowcount
            conn.commit()
            
            print(f"\n✅ Deleted {deleted} completed/failed jobs")
            
            # Check remaining
            cursor.execute("SELECT COUNT(*) FROM jobs")
            remaining = cursor.fetchone()[0]
            print(f"✅ Remaining jobs: {remaining}")
            
        else:
            print("❌ Cancelled")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    clear_completed_jobs()