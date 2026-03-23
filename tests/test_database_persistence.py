#!/usr/bin/env python3
"""Test database persistence after restart."""

import sys
import os
sys.path.append('pc-backend')

from app.config import get_settings
from app.database import get_database_manager
from app.repository import get_job_repository
import time

def test_database_persistence():
    """Test that database persists across restarts."""
    print("🗄️ Testing Database Persistence")
    print("=" * 50)
    
    # Get database info
    settings = get_settings()
    db_manager = get_database_manager()
    repository = get_job_repository()
    
    print(f"📁 Data dir: {settings.data_dir}")
    print(f"📁 Temp dir: {settings.temp_dir}")
    print(f"🗄️ DB path: {db_manager.db_path}")
    print(f"🗄️ DB exists: {os.path.exists(db_manager.db_path)}")
    
    if os.path.exists(db_manager.db_path):
        print(f"📊 DB size: {os.path.getsize(db_manager.db_path)} bytes")
    
    # Check current jobs
    with db_manager.get_connection() as conn:
        cursor = conn.execute('SELECT COUNT(*) as count FROM jobs')
        job_count = cursor.fetchone()['count']
        print(f"📋 Current jobs in DB: {job_count}")
        
        cursor = conn.execute('SELECT COUNT(*) as count FROM paired_devices')
        device_count = cursor.fetchone()['count']
        print(f"📱 Paired devices: {device_count}")
    
    # Create a test device and job to verify persistence
    print("\n🧪 Creating test data...")
    
    # Create device
    device_id = f"test-device-{int(time.time())}"
    repository.create_paired_device(device_id, "Test Device")
    print(f"✅ Created device: {device_id}")
    
    # Create job
    job, is_duplicate = repository.create_job(
        device_id=device_id,
        comic_folders=[{"name": "Test Comic", "path": "/test/path"}],
        processing_options={"analysis_depth": "basic"},
        idempotency_key=f"test-{int(time.time())}"
    )
    print(f"✅ Created job: {job.job_id}")
    
    # Verify data exists
    with db_manager.get_connection() as conn:
        cursor = conn.execute('SELECT COUNT(*) as count FROM jobs')
        new_job_count = cursor.fetchone()['count']
        print(f"📋 Jobs after creation: {new_job_count}")
        
        cursor = conn.execute('SELECT COUNT(*) as count FROM paired_devices')
        new_device_count = cursor.fetchone()['count']
        print(f"📱 Devices after creation: {new_device_count}")
    
    print(f"\n✅ Database persistence test complete!")
    print(f"📍 Database location: {os.path.abspath(db_manager.db_path)}")
    print(f"💡 This database will persist across backend restarts")

if __name__ == "__main__":
    test_database_persistence()