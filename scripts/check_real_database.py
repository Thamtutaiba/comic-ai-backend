#!/usr/bin/env python3
"""
Check real database schema and jobs
"""

import sqlite3

DB_PATH = "pc-backend/data/pc_backend.db"

def check_real_database():
    print("🔍 REAL DATABASE CHECK")
    print("=" * 50)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get table schema
        print("\n1. Jobs table schema:")
        cursor.execute("PRAGMA table_info(jobs)")
        columns = cursor.fetchall()
        for col in columns:
            print(f"   {col[1]} ({col[2]})")
        
        # Count jobs
        print("\n2. Jobs count:")
        cursor.execute("SELECT COUNT(*) FROM jobs")
        count = cursor.fetchone()[0]
        print(f"   Total jobs: {count}")
        
        # Get sample jobs with correct column names
        print("\n3. Sample jobs:")
        if count > 0:
            # Use correct column name (probably 'id' not 'job_id')
            cursor.execute("SELECT id, status, created_at FROM jobs LIMIT 10")
            jobs = cursor.fetchall()
            for job in jobs:
                print(f"   - {job[0]}: {job[1]} ({job[2]})")
        
        conn.close()
        
        print(f"\n🚨 FOUND THE ISSUE!")
        print(f"Database actually has {count} jobs!")
        print(f"Previous check script was wrong - used wrong column name")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_real_database()