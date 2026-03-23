#!/usr/bin/env python3
"""
Debug the database schema to understand the foreign key constraints
that are preventing job deletion.
"""

import sqlite3
import os
import sys

# Add the pc-backend directory to the path
sys.path.insert(0, 'pc-backend')

def check_database_schema():
    """Check the database schema and foreign key constraints."""
    
    # Find the database file
    db_path = None
    possible_paths = [
        'pc-backend/data/pc_backend.db',
        'data/pc_backend.db',
        'pc-backend/pc_backend.db',
        'pc_backend.db'
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            db_path = path
            break
    
    if not db_path:
        print("❌ Database file not found")
        return
    
    print(f"✅ Found database: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        
        print(f"\n📋 Tables in database: {tables}")
        
        # Check each table's schema
        for table in tables:
            print(f"\n🔍 Table: {table}")
            cursor.execute(f"PRAGMA table_info({table})")
            columns = cursor.fetchall()
            
            for col in columns:
                print(f"   - {col['name']}: {col['type']} {'(PK)' if col['pk'] else ''} {'NOT NULL' if col['notnull'] else ''}")
            
            # Check foreign keys
            cursor.execute(f"PRAGMA foreign_key_list({table})")
            fks = cursor.fetchall()
            
            if fks:
                print(f"   🔗 Foreign Keys:")
                for fk in fks:
                    print(f"      - {fk['from']} -> {fk['table']}.{fk['to']}")
        
        # Check if there are any jobs in the database
        print(f"\n📊 Current data:")
        cursor.execute("SELECT COUNT(*) as count FROM jobs")
        job_count = cursor.fetchone()['count']
        print(f"   Jobs: {job_count}")
        
        if job_count > 0:
            cursor.execute("SELECT id, status, device_id FROM jobs LIMIT 5")
            jobs = cursor.fetchall()
            print(f"   Sample jobs:")
            for job in jobs:
                print(f"      - {job['id']}: {job['status']} ({job['device_id']})")
        
        # Check related tables
        for table in ['comic_folders', 'image_files', 'job_events']:
            if table in tables:
                cursor.execute(f"SELECT COUNT(*) as count FROM {table}")
                count = cursor.fetchone()['count']
                print(f"   {table}: {count}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Database error: {e}")

def test_delete_operation():
    """Test a delete operation to see what fails."""
    
    # Find the database file
    db_path = None
    possible_paths = [
        'pc-backend/data/pc_backend.db',
        'data/pc_backend.db',
        'pc-backend/pc_backend.db',
        'pc_backend.db'
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            db_path = path
            break
    
    if not db_path:
        print("❌ Database file not found")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get a job to test with
        cursor.execute("SELECT id FROM jobs LIMIT 1")
        job = cursor.fetchone()
        
        if not job:
            print("❌ No jobs found to test with")
            return
        
        job_id = job['id']
        print(f"\n🧪 Testing delete operation with job: {job_id}")
        
        # Check what would be deleted
        cursor.execute("SELECT COUNT(*) as count FROM job_events WHERE job_id = ?", (job_id,))
        events_count = cursor.fetchone()['count']
        print(f"   Job events to delete: {events_count}")
        
        cursor.execute("""
            SELECT COUNT(*) as count FROM image_files 
            WHERE folder_id IN (
                SELECT id FROM comic_folders WHERE job_id = ?
            )
        """, (job_id,))
        images_count = cursor.fetchone()['count']
        print(f"   Image files to delete: {images_count}")
        
        cursor.execute("SELECT COUNT(*) as count FROM comic_folders WHERE job_id = ?", (job_id,))
        folders_count = cursor.fetchone()['count']
        print(f"   Comic folders to delete: {folders_count}")
        
        # Try the delete operations in order (without committing)
        print(f"\n🔄 Testing delete operations (dry run):")
        
        try:
            # 1. Delete job events
            cursor.execute("DELETE FROM job_events WHERE job_id = ?", (job_id,))
            print(f"   ✅ Job events delete would affect {cursor.rowcount} rows")
            
            # 2. Delete image files
            cursor.execute("""
                DELETE FROM image_files 
                WHERE folder_id IN (
                    SELECT id FROM comic_folders WHERE job_id = ?
                )
            """, (job_id,))
            print(f"   ✅ Image files delete would affect {cursor.rowcount} rows")
            
            # 3. Delete comic folders
            cursor.execute("DELETE FROM comic_folders WHERE job_id = ?", (job_id,))
            print(f"   ✅ Comic folders delete would affect {cursor.rowcount} rows")
            
            # 4. Delete job
            cursor.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            print(f"   ✅ Job delete would affect {cursor.rowcount} rows")
            
            # Rollback to not actually delete
            conn.rollback()
            print(f"   ✅ All delete operations would succeed (rolled back)")
            
        except Exception as e:
            print(f"   ❌ Delete operation failed: {e}")
            conn.rollback()
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Database error: {e}")

def main():
    print("🔍 DATABASE SCHEMA DEBUG")
    print("=" * 50)
    
    check_database_schema()
    test_delete_operation()

if __name__ == "__main__":
    main()