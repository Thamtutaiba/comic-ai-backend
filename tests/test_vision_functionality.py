#!/usr/bin/env python3
"""Test vision functionality with real LLaVA models."""

import json
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "pc-backend"))

def test_vision_config():
    """Test that vision config is properly loaded."""
    print("Testing vision config...")
    
    # Check if vision config exists
    config_path = "vision_config.json"
    if not os.path.exists(config_path):
        print(f"❌ Vision config not found: {config_path}")
        return False
    
    # Load and validate config
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        required_keys = ['llava_model', 'clip_model', 'vision_enabled']
        for key in required_keys:
            if key not in config:
                print(f"❌ Missing key in vision config: {key}")
                return False
        
        # Check if model files exist
        llava_path = config['llava_model']
        clip_path = config['clip_model']
        
        if not os.path.exists(llava_path):
            print(f"❌ LLaVA model not found: {llava_path}")
            return False
            
        if not os.path.exists(clip_path):
            print(f"❌ CLIP model not found: {clip_path}")
            return False
        
        print(f"✅ Vision config valid")
        print(f"   LLaVA model: {llava_path} ({os.path.getsize(llava_path) / (1024*1024*1024):.1f} GB)")
        print(f"   CLIP model: {clip_path} ({os.path.getsize(clip_path) / (1024*1024):.0f} MB)")
        print(f"   Vision enabled: {config['vision_enabled']}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error loading vision config: {e}")
        return False


def test_model_manager_vision_support():
    """Test that model manager can load vision models."""
    print("\nTesting model manager vision support...")
    
    try:
        from app.api.models import _get_model_path, _available_models
        
        # Test LLaVA model path
        llava_path = _get_model_path("llava-7b-q4")
        print(f"✅ LLaVA model path: {llava_path}")
        
        # Test CLIP model path
        clip_path = _get_model_path("clip-vit-large")
        print(f"✅ CLIP model path: {clip_path}")
        
        # Check available models
        print(f"✅ Available models: {len(_available_models)}")
        for model in _available_models:
            print(f"   - {model['model_id']}: {model['name']}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing model manager: {e}")
        return False


def test_upload_api_structure():
    """Test that upload API is properly structured."""
    print("\nTesting upload API structure...")
    
    try:
        import sys
        sys.path.append("pc-backend")
        
        from app.api.uploads import router, create_upload_session, upload_file
        
        print(f"✅ Upload router created: {router.prefix}")
        print(f"✅ Upload session endpoint available")
        print(f"✅ File upload endpoint available")
        
        # Read constants from file directly
        with open("pc-backend/app/api/uploads.py", "r") as f:
            content = f.read()
            
        if "SUPPORTED_IMAGE_FORMATS" in content:
            print("✅ Supported image formats defined")
        if "MAX_FILE_SIZE" in content:
            print("✅ Max file size defined")
        if "MAX_FILES_PER_BATCH" in content:
            print("✅ Max files per batch defined")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing upload API: {e}")
        return False


def test_job_api_upload_integration():
    """Test that job API supports uploaded files."""
    print("\nTesting job API upload integration...")
    
    try:
        import sys
        sys.path.append("pc-backend")
        
        from app.api.jobs import router, create_job_from_upload
        
        print("✅ Job from upload endpoint available")
        print("✅ Job router configured")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing job API: {e}")
        return False


def main():
    """Run all vision functionality tests."""
    print("🔍 Testing Vision Functionality")
    print("=" * 50)
    
    tests = [
        test_vision_config,
        test_model_manager_vision_support,
        test_upload_api_structure,
        test_job_api_upload_integration
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ Test {test.__name__} failed with exception: {e}")
            results.append(False)
    
    print("\n" + "=" * 50)
    print("📊 Test Results:")
    
    passed = sum(results)
    total = len(results)
    
    for i, (test, result) in enumerate(zip(tests, results)):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {i+1}. {test.__name__}: {status}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All vision functionality tests passed!")
        print("\n📋 Next Steps:")
        print("   1. Start the backend server")
        print("   2. Test model loading via API")
        print("   3. Test file upload functionality")
        print("   4. Test job creation from uploads")
        return True
    else:
        print("⚠️  Some tests failed. Please fix issues before proceeding.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)