#!/usr/bin/env python3
"""Test Android path validation directly through the job manager."""

import sys
import os
sys.path.append('pc-backend')

from app.job_schema import get_job_manager
from app.repository import get_job_repository
import time

def test_android_path_direct():
    """Test Android path handling directly through job manager (bypassing API auth)."""
    print("🧪 Testing Android Path Handling - Direct Job Manager")
    print("=" * 60)
    
    repository = get_job_repository()
    job_manager = get_job_manager()
    
    # Create device first
    device_id = f"direct-test-{int(time.time())}"
    repository.create_paired_device(device_id, "Direct Test Device")
    print(f"✅ Created device: {device_id}")
    
    # Test 1: Try to create job with Android path directly
    print("\n🧪 Test 1: Android path through job manager...")
    
    try:
        job, is_duplicate = job_manager.create_job(
            device_id=device_id,
            comic_folders=[{
                "name": "Android Comic",
                "path": "/storage/emulated/0/Download/test"
            }],
            processing_options={"analysis_depth": "basic"},
            idempotency_key=f"android-direct-{int(time.time())}"
        )
        
        print(f"❌ Android path job created successfully: {job.job_id}")
        print(f"📊 Status: {job.status}")
        print("💡 This means the validation is NOT in the job manager level")
        
        return job.job_id
        
    except Exception as e:
        print(f"✅ Android path rejected: {type(e).__name__}: {e}")
        return None

def test_job_creation_flow():
    """Test the complete job creation flow to see where validation should be."""
    print("\n🔍 Analyzing Job Creation Flow")
    print("=" * 40)
    
    print("📋 Job creation path:")
    print("  1. Mobile app → POST /api/jobs")
    print("  2. jobs.py:create_job() → validates request")
    print("  3. job_manager.create_job() → creates job")
    print("  4. repository.create_job() → stores in DB")
    
    print("\n💡 Validation should be in step 2 (API level)")
    print("💡 If job manager accepts Android paths, API validation failed")

def main():
    """Run the direct test."""
    job_id = test_android_path_direct()
    test_job_creation_flow()
    
    if job_id:
        print(f"\n⚠️  ISSUE CONFIRMED: Android path validation is NOT working")
        print(f"📋 Job {job_id} was created with Android path")
        print(f"🔧 Need to check why API validation is not catching this")
    else:
        print(f"\n✅ Android path validation is working at job manager level")

if __name__ == "__main__":
    main()