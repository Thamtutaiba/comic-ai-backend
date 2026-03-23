#!/usr/bin/env python3
"""
Check uploads table schema
"""

import sqlite3

DB_PATH = "pc-backend/data/pc_backend.db"

def check_uploads_schema():
    print("🔍 CHECK UPLOADS TABLE SCHEMA")
    print("=" * 50)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if uploads table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='uploads'")
        table_exists = cursor.fetchone()
        
        if table_exists:
            print("✅ uploads table exists")
            
            # Get table schema
            cursor.execute("PRAGMA table_info(uploads)")
            columns = cursor.fetchall()
            print("\nColumns:")
            for col in columns:
                print(f"   {col[1]} ({col[2]})")
                
            # Count records
            cursor.execute("SELECT COUNT(*) FROM uploads")
            count = cursor.fetchone()[0]
            print(f"\nTotal records: {count}")
            
        else:
            print("❌ uploads table does not exist")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_uploads_schema()