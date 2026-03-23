#!/usr/bin/env python3
"""
Check specific job IDs from Android logs
"""

import sqlite3

DB_PATH = "pc-backend/data/pc_backend.db"

# Job IDs from Android logs
ANDROID_JOB_IDS = [
    '98ee2214-0001-4351-9367-df415a417ee5',
    '46d2a8c2-e788-4861-b48b-371fb3a0a9ad', 
    'bf5ffdbb-8294-4a71-977d-42cd1853932b',
    'c7058dfd-7df6-47b7-a9b5-3c95ea0e22cf',
    'd1c469ee-aff7-4bfc-8051-7f29731bfc19',
    '9bbae833-4807-4c71-a150-e93ed96489cd'
]

def check_specific_jobs():
    print("🔍 CHECK SPECIFIC JOBS FROM ANDROID")
    print("=" * 60)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        print(f"\nChecking {len(ANDROID_JOB_IDS)} job IDs from Android logs:")
        
        found_count = 0
        missing_count = 0
        
        for job_id in ANDROID_JOB_IDS:
            cursor.execute("SELECT id, status, device_id FROM jobs WHERE id = ?", (job_id,))
            result = cursor.fetchone()
            
            if result:
                print(f"✅ {job_id}: {result[1]} (device: {result[2]})")
                found_count += 1
            else:
                print(f"❌ {job_id}: NOT FOUND")
                missing_count += 1
        
        print(f"\n📊 Summary:")
        print(f"   Found in DB: {found_count}")
        print(f"   Missing from DB: {missing_count}")
        
        # Check if there are other jobs in DB not in Android list
        print(f"\n🔍 All jobs in database:")
        cursor.execute("SELECT id, status FROM jobs ORDER BY created_at DESC")
        all_jobs = cursor.fetchall()
        
        android_set = set(ANDROID_JOB_IDS)
        db_only = []
        
        for job_id, status in all_jobs:
            if job_id in android_set:
                print(f"✅ {job_id}: {status} (in Android)")
            else:
                print(f"🔶 {job_id}: {status} (DB only)")
                db_only.append(job_id)
        
        print(f"\n📊 Database vs Android:")
        print(f"   Total DB jobs: {len(all_jobs)}")
        print(f"   Android jobs: {len(ANDROID_JOB_IDS)}")
        print(f"   DB-only jobs: {len(db_only)}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_specific_jobs()