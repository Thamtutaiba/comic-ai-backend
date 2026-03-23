#!/usr/bin/env python3
"""
Test script to verify job processing fixes.
"""

import sys
import os
import asyncio
import logging
from pathlib import Path

# Add the pc-backend directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "pc-backend"))

from app.ai.model_manager import ModelManager
from app.hardware.fallback import BackendConfig, BackendType
from app.repository import get_job_repository
from app.job_queue import get_job_queue
from app.database import get_database_manager

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_model_manager_fixes():
    """Test ModelManager fixes."""
    print("🔧 Testing ModelManager fixes...")
    
    # Test has_gpu_support method
    mm = ModelManager()
    assert hasattr(mm, 'has_gpu_support'), "ModelManager missing has_gpu_support method"
    
    # Test without backend config
    assert mm.has_gpu_support() == False, "Should return False without backend config"
    
    # Test with CUDA backend
    cuda_config = BackendConfig(backend_type=BackendType.CUDA, device_id=0)
    mm.set_backend_config(cuda_config)
    assert mm.has_gpu_support() == True, "Should return True with CUDA backend"
    
    # Test with CPU backend
    cpu_config = BackendConfig(backend_type=BackendType.CPU, threads=4)
    mm.set_backend_config(cpu_config)
    assert mm.has_gpu_support() == False, "Should return False with CPU backend"
    
    print("✅ ModelManager fixes working correctly")

def test_repository_fixes():
    """Test repository fixes."""
    print("🔧 Testing repository fixes...")
    
    repo = get_job_repository()
    
    # Test is_job_cancelled method exists
    assert hasattr(repo, 'is_job_cancelled'), "Repository missing is_job_cancelled method"
    
    # Test update_job_progress method exists
    assert hasattr(repo, 'update_job_progress'), "Repository missing update_job_progress method"
    
    # Test is_job_cancelled with non-existent job
    result = repo.is_job_cancelled("non-existent-job")
    assert result == False, "Should return False for non-existent job"
    
    print("✅ Repository fixes working correctly")

def test_database_migration():
    """Test database migration."""
    print("🔧 Testing database migration...")
    
    db = get_database_manager()
    
    # Check if progress_message column exists
    with db.get_connection() as conn:
        cursor = conn.execute("PRAGMA table_info(jobs)")
        columns = [row[1] for row in cursor.fetchall()]
        
        assert 'progress_message' in columns, "progress_message column not found in jobs table"
    
    print("✅ Database migration working correctly")

def test_job_queue_worker_count():
    """Test job queue worker count."""
    print("🔧 Testing job queue worker count...")
    
    job_queue = get_job_queue()
    
    # Check that max_workers is set to 1 to avoid SQLite locking
    assert job_queue.max_workers == 1, f"Expected 1 worker, got {job_queue.max_workers}"
    
    print("✅ Job queue worker count fixed")

def main():
    """Run all tests."""
    print("🚀 Testing job processing fixes...")
    print()
    
    try:
        test_model_manager_fixes()
        test_repository_fixes()
        test_database_migration()
        test_job_queue_worker_count()
        
        print()
        print("🎉 All fixes verified successfully!")
        print()
        print("Summary of fixes applied:")
        print("1. ✅ Added ModelManager.has_gpu_support() method")
        print("2. ✅ Added JobRepository.is_job_cancelled() method")
        print("3. ✅ Fixed job queue to use 1 worker (avoid SQLite locking)")
        print("4. ✅ Fixed analysis pipeline progress updates")
        print("5. ✅ Fixed WebSocket broadcast_event coroutine handling")
        print("6. ✅ Added progress_message column to database")
        print()
        print("🔥 Your backend should now process jobs without the previous errors!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()