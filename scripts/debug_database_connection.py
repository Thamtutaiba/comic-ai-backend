#!/usr/bin/env python3
"""
Debug database connection to see if repository is using the same database.
"""

import sys
import os
import sqlite3

# Add the pc-backend directory to the path
sys.path.insert(0, 'pc-backend')

def check_database_paths():
    """Check what database paths are being used."""
    
    try:
        from app.repository import get_job_repository
        from app.database import get_database_manager
        
        repository = get_job_repository()
        db_manager = get_database_manager()
        
        print(f"📍 Repository database path: {repository.db.db_path}")
        print(f"📍 Database manager path: {db_manager.db_path}")
        
        # Check if files exist
        repo_exists = os.path.exists(repository.db.db_path)
        db_exists = os.path.exists(db_manager.db_path)
        
        print(f"📁 Repository DB exists: {repo_exists}")
        print(f"📁 Database manager DB exists: {db_exists}")
        
        # Check file sizes
        if repo_exists:
            repo_size = os.path.getsize(repository.db.db_path)
            print(f"📊 Repository DB size: {repo_size} bytes")
        
        if db_exists:
            db_size = os.path.getsize(db_manager.db_path)
            print(f"📊 Database manager DB size: {db_size} bytes")
        
        return repository.db.db_path
        
    except Exception as e:
        print(f"❌ Database path check error: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return None

def compare_job_counts(db_path):
    """Compare job counts between direct connection and repository."""
    
    try:
        # Direct connection
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM jobs")
        direct_count = cursor.fetchone()[0]
        conn.close()
        
        print(f"📊 Direct connection job count: {direct_count}")
        
        # Repository connection
        from app.repository import get_job_repository
        repository = get_job_repository()
        
        with repository.db.get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM jobs")
            repo_count = cursor.fetchone()[0]
        
        print(f"📊 Repository connection job count: {repo_count}")
        
        if direct_count == repo_count:
            print(f"✅ Job counts match - same database")
        else:
            print(f"❌ Job counts differ - different databases!")
        
        return direct_count == repo_count
        
    except Exception as e:
        print(f"❌ Job count comparison error: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return False

def test_repository_connection():
    """Test if repository can execute basic queries."""
    
    try:
        from app.repository import get_job_repository
        repository = get_job_repository()
        
        print(f"\n🔍 Testing repository database connection...")
        
        with repository.db.get_connection() as conn:
            cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            print(f"📋 Tables in repository DB: {tables}")
            
            cursor = conn.execute("SELECT id FROM jobs LIMIT 3")
            jobs = [row[0] for row in cursor.fetchall()]
            print(f"📋 Sample job IDs: {jobs}")
        
        return True
        
    except Exception as e:
        print(f"❌ Repository connection test error: {e}")
        import traceback
        print(f"   Full error: {traceback.format_exc()}")
        return False

def test_specific_job_query(job_id):
    """Test querying a specific job both ways."""
    
    db_path = 'pc-backend/data/pc_backend.db'
    
    print(f"\n🔍 Testing specific job query: {job_id}")
    
    # Direct query
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, status FROM jobs WHERE id = ?", (job_id,))
        direct_result = cursor.fetchone()
        conn.close()
        
        if direct_result:
            print(f"✅ Direct query found: {direct_result[0]} ({direct_result[1]})")
        else:
            print(f"❌ Direct query found nothing")
    except Exception as e:
        print(f"❌ Direct query error: {e}")
    
    # Repository query
    try:
        from app.repository import get_job_repository
        repository = get_job_repository()
        
        with repository.db.get_connection() as conn:
            cursor = conn.execute("SELECT id, status FROM jobs WHERE id = ?", (job_id,))
            repo_result = cursor.fetchone()
        
        if repo_result:
            print(f"✅ Repository query found: {repo_result[0]} ({repo_result[1]})")
        else:
            print(f"❌ Repository query found nothing")
    except Exception as e:
        print(f"❌ Repository query error: {e}")

def main():
    print("🔍 DATABASE CONNECTION DEBUG")
    print("=" * 50)
    
    # 1. Check database paths
    print("1. Checking database paths...")
    db_path = check_database_paths()
    if not db_path:
        return
    
    # 2. Compare job counts
    print(f"\n2. Comparing job counts...")
    if not compare_job_counts(db_path):
        print("❌ Different databases detected!")
        return
    
    # 3. Test repository connection
    print(f"\n3. Testing repository connection...")
    if not test_repository_connection():
        return
    
    # 4. Test specific job query
    print(f"\n4. Testing specific job query...")
    # Get a known job ID
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM jobs LIMIT 1")
    job_row = cursor.fetchone()
    conn.close()
    
    if job_row:
        test_specific_job_query(job_row[0])
    else:
        print("❌ No jobs found to test with")

if __name__ == "__main__":
    main()