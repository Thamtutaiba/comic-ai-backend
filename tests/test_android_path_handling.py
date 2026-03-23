#!/usr/bin/env python3
"""Test Android path handling in job processing."""

import sys
import os
sys.path.append('pc-backend')

from app.repository import get_job_repository
from app.ai.job_processor import get_ai_job_processor
import time

def test_android_path_handling():
    """Test that Android paths are properly handled with error messages."""
    print("📱 Testing Android Path Handling")
    print("=" * 50)
    
    repository = get_job_repository()
    ai_processor = get_ai_job_processor()
    
    # Create device first
    device_id = f"android-test-{int(time.time())}"
    repository.create_paired_device(device_id, "Android Test Device")
    print(f"✅ Created device: {device_id}")
    
    # Test 1: Android path should fail gracefully
    print("\n🧪 Test 1: Android path handling...")
    
    job1, _ = repository.create_job(
        device_id=device_id,
        comic_folders=[{
            "name": "Test Comic",
            "path": "/storage/emulated/0/Download/HENT COMIC/test"
        }],
        processing_options={"analysis_depth": "basic"},
        idempotency_key=f"android-test-{int(time.time())}"
    )
    
    print(f"📋 Created job with Android path: {job1.job_id}")
    
    # Process the job - should fail with proper error
    result = ai_processor.process_job(job1)
    
    print(f"🔍 Processing result: {result}")
    
    # Check job status after processing
    updated_job = repository.get_job(job1.job_id)
    print(f"📊 Job status: {updated_job.status}")
    print(f"❌ Error message: {updated_job.error_message}")
    print(f"🏷️ Error category: {updated_job.error_category}")
    
    # Test 2: PC path should work (if exists) or fail with different error
    print("\n🧪 Test 2: PC path handling...")
    
    # Create a test directory
    import tempfile
    test_dir = tempfile.mkdtemp(prefix="comic_test_")
    
    # Create some test files
    for i in range(2):
        test_file = os.path.join(test_dir, f"page_{i}.txt")
        with open(test_file, 'w') as f:
            f.write(f"Test comic page {i}")
    
    job2, _ = repository.create_job(
        device_id=device_id,
        comic_folders=[{
            "name": "PC Test Comic",
            "path": test_dir
        }],
        processing_options={"analysis_depth": "basic"},
        idempotency_key=f"pc-test-{int(time.time())}"
    )
    
    print(f"📋 Created job with PC path: {job2.job_id}")
    print(f"📁 Test directory: {test_dir}")
    
    # Process the job - should work or fail for different reasons
    result2 = ai_processor.process_job(job2)
    
    print(f"🔍 Processing result: {result2}")
    
    # Check job status after processing
    updated_job2 = repository.get_job(job2.job_id)
    print(f"📊 Job status: {updated_job2.status}")
    if updated_job2.error_message:
        print(f"❌ Error message: {updated_job2.error_message}")
        print(f"🏷️ Error category: {updated_job2.error_category}")
    
    print(f"\n✅ Android path handling test complete!")
    
    # Cleanup
    import shutil
    shutil.rmtree(test_dir, ignore_errors=True)

if __name__ == "__main__":
    test_android_path_handling()