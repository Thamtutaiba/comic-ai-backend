#!/usr/bin/env python3
"""Test Android path validation at job creation level."""

import sys
import os
sys.path.append('pc-backend')

from app.api.jobs import create_job
from app.schemas import JobCreateRequest, ComicFolderInfo, ProcessingOptions
from fastapi import HTTPException
import asyncio

async def test_android_path_validation():
    """Test that Android paths are rejected at job creation."""
    print("📱 Testing Android Path Validation")
    print("=" * 50)
    
    # Mock token payload
    mock_token = {"device_id": "test-device"}
    
    # Test 1: Android path should fail
    print("🧪 Test 1: Android path validation...")
    
    android_request = JobCreateRequest(
        comic_folders=["/storage/emulated/0/Download/HENT COMIC/test"],
        processing_options=ProcessingOptions(
            analysis_depth="basic",
            language="en",
            include_nsfw=False,
            max_characters=10
        ),
        idempotency_key="android-test",
        priority=5
    )
    
    try:
        result = await create_job(android_request, mock_token)
        print("❌ Android path was accepted (should have failed)")
        return False
    except HTTPException as e:
        if e.status_code == 400:
            detail = e.detail
            if isinstance(detail, dict):
                error_code = detail.get('error_code')
                message = detail.get('message', '')
                recovery_actions = detail.get('recovery_actions', [])
                
                print("✅ Android path rejected with 400 Bad Request")
                print(f"🚫 Error Code: {error_code}")
                print(f"💬 Message: {message}")
                print("🔧 Recovery Actions:")
                for action in recovery_actions:
                    print(f"   - {action}")
                
                return True
            else:
                print(f"❌ Unexpected error format: {detail}")
                return False
        else:
            print(f"❌ Unexpected status code: {e.status_code}")
            return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False
    
    # Test 2: PC path should work
    print("\n🧪 Test 2: PC path validation...")
    
    pc_request = JobCreateRequest(
        comic_folders=["C:/Test/Comic/Path"],
        processing_options=ProcessingOptions(
            analysis_depth="basic",
            language="en",
            include_nsfw=False,
            max_characters=10
        ),
        idempotency_key="pc-test",
        priority=5
    )
    
    try:
        # This should work (though may fail later during processing if path doesn't exist)
        result = await create_job(pc_request, mock_token)
        print("✅ PC path accepted for job creation")
        print(f"🆔 Job ID: {result.job_id}")
        print(f"📊 Status: {result.status}")
        return True
    except HTTPException as e:
        print(f"❌ PC path rejected: {e.status_code} - {e.detail}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

async def main():
    """Run the validation tests."""
    print("🤖 Testing ChatGPT Fix: Android Path Fail-Fast")
    print("=" * 60)
    
    android_test = await test_android_path_validation()
    
    print(f"\n📊 Test Results:")
    print(f"✅ Android path fail-fast: {'PASS' if android_test else 'FAIL'}")
    
    if android_test:
        print(f"\n🎯 SUCCESS: Android paths now fail immediately at job creation!")
        print(f"📝 This prevents jobs from getting stuck at 'queued 0%'")
    else:
        print(f"\n❌ FAILED: Android path validation not working properly")

if __name__ == "__main__":
    asyncio.run(main())