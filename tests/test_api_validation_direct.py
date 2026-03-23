#!/usr/bin/env python3
"""Test API validation directly by calling the endpoint function."""

import sys
import os
sys.path.append('pc-backend')

from app.api.jobs import create_job
from app.schemas import JobCreateRequest, ProcessingOptions
from fastapi import HTTPException
import asyncio

async def test_api_validation_direct():
    """Test the API validation by calling the function directly."""
    print("🧪 Testing API Validation - Direct Function Call")
    print("=" * 60)
    
    # Create device first to avoid foreign key issues
    from app.repository import get_job_repository
    repository = get_job_repository()
    device_id = "api-test-device"
    repository.create_paired_device(device_id, "API Test Device")
    print(f"✅ Created device: {device_id}")
    
    # Mock token payload
    mock_token = {"device_id": device_id}
    
    # Test 1: Android path
    print("\n🧪 Test 1: Android path validation...")
    
    android_request = JobCreateRequest(
        comic_folders=["/storage/emulated/0/Download/test"],
        processing_options=ProcessingOptions(
            analysis_depth="basic",
            language="en"
        ),
        idempotency_key="api-android-test",
        priority=5
    )
    
    try:
        result = await create_job(android_request, mock_token)
        print(f"❌ Android path accepted: {result.job_id}")
        print(f"📊 Status: {result.status}")
        return False
    except HTTPException as e:
        if e.status_code == 400:
            print(f"✅ Android path rejected with 400")
            detail = e.detail
            if isinstance(detail, dict):
                print(f"🚫 Error Code: {detail.get('error_code')}")
                print(f"💬 Message: {detail.get('message')}")
            return True
        else:
            print(f"❌ Unexpected status: {e.status_code}")
            return False
    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        return False
    
    # Test 2: PC path
    print("\n🧪 Test 2: PC path validation...")
    
    pc_request = JobCreateRequest(
        comic_folders=["C:/Test/Path"],
        processing_options=ProcessingOptions(
            analysis_depth="basic",
            language="en"
        ),
        idempotency_key="api-pc-test",
        priority=5
    )
    
    try:
        result = await create_job(pc_request, mock_token)
        print(f"✅ PC path accepted: {result.job_id}")
        print(f"📊 Status: {result.status}")
        return True
    except HTTPException as e:
        print(f"❌ PC path rejected: {e.status_code} - {e.detail}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        return False

async def main():
    """Run the direct API test."""
    print("🤖 Testing API Validation - Direct Function Calls")
    print("=" * 70)
    
    result = await test_api_validation_direct()
    
    print(f"\n📊 API Validation Test: {'PASS' if result else 'FAIL'}")
    
    if result:
        print(f"✅ API validation is working correctly")
        print(f"💡 The issue might be in how the mobile app calls the API")
    else:
        print(f"❌ API validation has issues")
        print(f"🔧 Need to debug the validation logic")

if __name__ == "__main__":
    asyncio.run(main())