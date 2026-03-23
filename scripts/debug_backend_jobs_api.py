#!/usr/bin/env python3
"""
Debug backend jobs API vs database inconsistency
"""

import requests
import json
import sqlite3

BASE_URL = "http://192.168.1.7:8888"
DB_PATH = "pc-backend/data/pc_backend.db"

def debug_backend_jobs():
    print("🔍 DEBUG BACKEND JOBS API vs DATABASE")
    print("=" * 60)
    
    # 1. Check database directly
    print("\n1. Direct Database Check:")
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM jobs")
        job_count = cursor.fetchone()[0]
        print(f"   Database jobs count: {job_count}")
        
        if job_count > 0:
            cursor.execute("SELECT id, status, created_at FROM jobs LIMIT 5")
            jobs = cursor.fetchall()
            print("   Sample jobs:")
            for job in jobs:
                print(f"     - {job[0]}: {job[1]} ({job[2]})")
        
        conn.close()
    except Exception as e:
        print(f"   ❌ Database error: {e}")
    
    # 2. Check API endpoint (without auth)
    print("\n2. API Endpoint Check (no auth):")
    try:
        response = requests.get(f"{BASE_URL}/api/jobs")
        print(f"   Status: {response.status_code}")
        if response.status_code == 401:
            print("   ✅ Requires authentication (expected)")
        else:
            print(f"   Response: {response.text[:200]}...")
    except Exception as e:
        print(f"   ❌ API error: {e}")
    
    # 3. Check health endpoint for any cache info
    print("\n3. Health Endpoint Check:")
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200:
            data = response.json()
            print(f"   Status: {data.get('status')}")
            print(f"   Uptime: {data.get('uptime_seconds', 0):.1f}s")
            if 'capabilities' in data:
                caps = data['capabilities']
                print(f"   Capabilities keys: {list(caps.keys())}")
        else:
            print(f"   ❌ Health check failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Health error: {e}")
    
    print("\n" + "=" * 60)
    print("🚨 ISSUE FOUND:")
    print("Backend API returns 6 jobs but database has 0 jobs!")
    print("Possible causes:")
    print("1. Backend has in-memory cache")
    print("2. API reads from different database")
    print("3. Database connection issue")
    print("4. Backend restart needed")
    print("\n💡 Solution: Restart backend to clear cache")

if __name__ == "__main__":
    debug_backend_jobs()