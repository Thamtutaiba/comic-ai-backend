#!/usr/bin/env python3
"""Test that the double submission fix works."""

import asyncio
import json
from unittest.mock import Mock, patch

# Mock the Android app's submitJob behavior
class MockRemoteAIService:
    def __init__(self):
        self.inflightUploads = set()
        self.submission_count = 0
    
    def isAndroidPath(self, path):
        return path.startswith('/storage/emulated/') or path.startswith('/sdcard/')
    
    async def submitJob(self, comicFolders, options=None):
        """Simulate the fixed submitJob method with inflight guard."""
        # Create inflight key from folders and options to prevent duplicate submissions
        inflightKey = json.dumps({
            "folders": sorted(comicFolders),
            "idempotencyKey": options.get('idempotencyKey') if options else None
        })

        # Check if this exact submission is already in progress
        if inflightKey in self.inflightUploads:
            print(f"🚫 Duplicate submission detected, ignoring")
            raise Exception('Job submission already in progress for these folders')

        # Add to inflight set
        self.inflightUploads.add(inflightKey)
        self.submission_count += 1
        
        try:
            print(f"✅ Submission {self.submission_count}: Processing {len(comicFolders)} folders")
            
            # Check if any paths are Android paths that need upload
            hasAndroidPaths = any(self.isAndroidPath(path) for path in comicFolders)
            
            if hasAndroidPaths:
                print("📱 Android paths detected, using upload workflow")
                return await self.submitJobWithUpload(comicFolders, options)
            else:
                print("💻 PC paths detected, using direct submission")
                return await self.submitJobDirect(comicFolders, options)
        finally:
            # Always remove from inflight set when done
            self.inflightUploads.discard(inflightKey)
    
    async def submitJobWithUpload(self, comicFolders, options):
        """Simulate upload workflow."""
        await asyncio.sleep(0.1)  # Simulate upload time
        return {
            "id": f"upload-job-{self.submission_count}",
            "type": "vision",
            "status": "queued",
            "comicFolders": comicFolders
        }
    
    async def submitJobDirect(self, comicFolders, options):
        """Simulate direct submission."""
        await asyncio.sleep(0.05)  # Simulate processing time
        return {
            "id": f"direct-job-{self.submission_count}",
            "type": "vision", 
            "status": "queued",
            "comicFolders": comicFolders
        }


async def test_double_submission_prevention():
    """Test that double submissions are prevented."""
    print("🧪 Testing Double Submission Prevention")
    print("=" * 50)
    
    service = MockRemoteAIService()
    
    # Test data
    android_folders = ["/storage/emulated/0/Download/HENT COMIC/test"]
    options = {"idempotencyKey": "test-key-123"}
    
    print(f"📱 Testing with Android paths: {android_folders}")
    
    # Test 1: Single submission should work
    print("\n🧪 Test 1: Single submission")
    try:
        result = await service.submitJob(android_folders, options)
        print(f"✅ Single submission successful: {result['id']}")
    except Exception as e:
        print(f"❌ Single submission failed: {e}")
    
    # Test 2: Rapid double submission should be blocked
    print("\n🧪 Test 2: Rapid double submission")
    
    async def submit_job():
        try:
            result = await service.submitJob(android_folders, options)
            return f"Success: {result['id']}"
        except Exception as e:
            return f"Blocked: {str(e)}"
    
    # Submit two jobs simultaneously
    results = await asyncio.gather(
        submit_job(),
        submit_job(),
        return_exceptions=True
    )
    
    print(f"   First submission: {results[0]}")
    print(f"   Second submission: {results[1]}")
    
    # Check results
    success_count = sum(1 for r in results if "Success:" in str(r))
    blocked_count = sum(1 for r in results if "Blocked:" in str(r))
    
    print(f"\n📊 Results:")
    print(f"   ✅ Successful submissions: {success_count}")
    print(f"   🚫 Blocked submissions: {blocked_count}")
    print(f"   📈 Total submission attempts: {service.submission_count}")
    
    if success_count == 1 and blocked_count == 1:
        print("\n🎉 SUCCESS: Double submission prevention is working!")
    else:
        print("\n❌ FAILED: Double submission prevention is not working properly")
    
    # Test 3: Different folders should not be blocked
    print("\n🧪 Test 3: Different folders should not be blocked")
    different_folders = ["/storage/emulated/0/Download/OTHER COMIC/test"]
    different_options = {"idempotencyKey": "different-key-456"}
    
    try:
        result = await service.submitJob(different_folders, different_options)
        print(f"✅ Different folders submission successful: {result['id']}")
    except Exception as e:
        print(f"❌ Different folders submission failed: {e}")
    
    print(f"\n📈 Final submission count: {service.submission_count}")


if __name__ == "__main__":
    asyncio.run(test_double_submission_prevention())