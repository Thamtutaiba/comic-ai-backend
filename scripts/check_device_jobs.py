#!/usr/bin/env python3
"""
Check what device IDs have jobs in the database
"""

import sqlite3

DB_PATH = "pc-backend/data/pc_backend.db"

def check_device_jobs():
    print("🔍 CHECK DEVICE JOBS")
    print("=" * 30)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get device IDs and job counts
        cursor.execute("""
            SELECT device_id, COUNT(*) as job_count, 
                   MIN(created_at) as first_job,
                   MAX(created_at) as last_job
            FROM jobs 
            GROUP BY device_id
            ORDER BY job_count DESC
        """)
        
        devices = cursor.fetchall()
        print(f"Found {len(devices)} devices with jobs:")
        
        for device_id, job_count, first_job, last_job in devices:
            print(f"  - {device_id}: {job_count} jobs ({first_job} to {last_job})")
        
        # Get sample job IDs for the device with most jobs
        if devices:
            main_device = devices[0][0]
            print(f"\nSample jobs for device {main_device}:")
            cursor.execute("""
                SELECT id, status, created_at 
                FROM jobs 
                WHERE device_id = ? 
                ORDER BY created_at DESC 
                LIMIT 5
            """, (main_device,))
            
            jobs = cursor.fetchall()
            for job_id, status, created_at in jobs:
                print(f"  - {job_id}: {status} ({created_at})")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_device_jobs()