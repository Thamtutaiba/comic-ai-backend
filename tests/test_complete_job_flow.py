#!/usr/bin/env python3
"""Test complete job flow with model loading and path handling."""

import sys
import os
sys.path.append('pc-backend')

from app.repository import get_job_repository
from app.ai.job_processor import get_ai_job_processor
from app.ai.model_manager import ModelInfo, ModelType
from pathlib import Path
import time
import tempfile

def test_complete_job_flow():
    """Test complete job flow from model loading to job processing."""
    print("🔄 Testing Complete Job Flow")
    print("=" * 50)
    
    repository = get_job_repository()
    ai_processor = get_ai_job_processor()
    
    # Initialize AI processor
    print("🤖 Initializing AI processor...")
    if not ai_processor.initialize():
        print("❌ Failed to initialize AI processor")
        return
    
    print("✅ AI processor initialized")
    
    # Check if model exists and load it
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    model_file = models_dir / "TinyLlama_v1.1-Q4_K_M.gguf"
    
    if model_file.exists():
        print(f"📦 Loading model: {model_file}")
        
        model_info = ModelInfo(
            name="TinyLlama 1.1B Test",
            model_type=ModelType.LLAMA,
            path=str(model_file),
            quantization="Q4_K_M",
            context_length=2048,
            parameter_count=1100000000,
            vision_enabled=False
        )
        
        success = ai_processor.model_manager.load_model(model_info)
        if success:
            print("✅ Model loaded successfully")
        else:
            print("❌ Failed to load model")
            return
    else:
        print(f"❌ Model file not found: {model_file}")
        print("💡 Run 'python download_test_model.py' first")
        return
    
    # Create device
    device_id = f"test-device-{int(time.time())}"
    repository.create_paired_device(device_id, "Test Device")
    print(f"✅ Created device: {device_id}")
    
    # Test 1: Android path - should fail with proper error
    print("\n🧪 Test 1: Android path handling...")
    
    job1, _ = repository.create_job(
        device_id=device_id,
        comic_folders=[{
            "name": "Android Comic",
            "path": "/storage/emulated/0/Download/HENT COMIC/test"
        }],
        processing_options={"analysis_depth": "basic"},
        idempotency_key=f"android-test-{int(time.time())}"
    )
    
    print(f"📋 Created job with Android path: {job1.job_id}")
    
    # Process the job - should fail with Android path error
    result1 = ai_processor.process_job(job1)
    print(f"🔍 Processing result: {result1}")
    
    # Check job status
    updated_job1 = repository.get_job(job1.job_id)
    print(f"📊 Job status: {updated_job1.status}")
    if updated_job1.error_message:
        print(f"❌ Error message: {updated_job1.error_message}")
        print(f"🏷️ Error category: {updated_job1.error_category}")
    
    # Test 2: PC path - should work or fail for different reasons
    print("\n🧪 Test 2: PC path handling...")
    
    # Create a test directory with some files
    test_dir = tempfile.mkdtemp(prefix="comic_test_")
    
    # Create some test files
    for i in range(3):
        test_file = os.path.join(test_dir, f"page_{i}.txt")
        with open(test_file, 'w') as f:
            f.write(f"Test comic page {i} content")
    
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
    
    # Process the job
    result2 = ai_processor.process_job(job2)
    print(f"🔍 Processing result: {result2}")
    
    # Check job status
    updated_job2 = repository.get_job(job2.job_id)
    print(f"📊 Job status: {updated_job2.status}")
    if updated_job2.error_message:
        print(f"❌ Error message: {updated_job2.error_message}")
        print(f"🏷️ Error category: {updated_job2.error_category}")
    
    # Test 3: Non-existent PC path
    print("\n🧪 Test 3: Non-existent PC path...")
    
    job3, _ = repository.create_job(
        device_id=device_id,
        comic_folders=[{
            "name": "Missing Comic",
            "path": "C:/NonExistent/Path/Comic"
        }],
        processing_options={"analysis_depth": "basic"},
        idempotency_key=f"missing-test-{int(time.time())}"
    )
    
    print(f"📋 Created job with non-existent path: {job3.job_id}")
    
    # Process the job
    result3 = ai_processor.process_job(job3)
    print(f"🔍 Processing result: {result3}")
    
    # Check job status
    updated_job3 = repository.get_job(job3.job_id)
    print(f"📊 Job status: {updated_job3.status}")
    if updated_job3.error_message:
        print(f"❌ Error message: {updated_job3.error_message}")
        print(f"🏷️ Error category: {updated_job3.error_category}")
    
    print(f"\n✅ Complete job flow test finished!")
    
    # Summary
    print(f"\n📊 Test Summary:")
    print(f"   Android path job: {updated_job1.status}")
    print(f"   PC path job: {updated_job2.status}")
    print(f"   Missing path job: {updated_job3.status}")
    
    # Cleanup
    import shutil
    shutil.rmtree(test_dir, ignore_errors=True)

if __name__ == "__main__":
    test_complete_job_flow()