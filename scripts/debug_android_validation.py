#!/usr/bin/env python3
"""Debug Android path validation."""

import sys
import os
sys.path.append('pc-backend')

from app.api.jobs import create_job
from app.schemas import JobCreateRequest, ProcessingOptions
from fastapi import HTTPException
import asyncio
import traceback

async def debug_validation():
    """Debug the validation logic."""
    print("🐛 Debugging Android Path Validation")
    print("=" * 50)
    
    # Mock token payload
    mock_token = {"device_id": "test-device"}
    
    # Create a simple request
    try:
        request = JobCreateRequest(
            comic_folders=["/storage/emulated/0/test"],
            processing_options=ProcessingOptions(
                analysis_depth="basic",
                language="en"
            ),
            idempotency_key="debug-test",
            priority=5
        )
        
        print("📋 Request created successfully")
        print(f"📁 Folders: {request.comic_folders}")
        
        # Try to create job
        result = await create_job(request, mock_token)
        print("❌ Job creation succeeded (should have failed)")
        
    except HTTPException as e:
        print(f"✅ HTTPException caught: {e.status_code}")
        print(f"📄 Detail: {e.detail}")
        
    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        print("📄 Traceback:")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_validation())