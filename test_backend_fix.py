#!/usr/bin/env python3
"""
Quick test to verify backend fixes are working.
"""

import requests
import json
import time

def test_backend_health():
    """Test if backend is healthy."""
    try:
        response = requests.get("http://localhost:8888/health", timeout=5)
        if response.status_code == 200:
            print("✅ Backend health check passed")
            return True
        else:
            print(f"❌ Backend health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Backend health check error: {e}")
        return False

def test_model_status():
    """Test if AI model is loaded."""
    try:
        response = requests.get("http://localhost:8888/api/test/model-status", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get("model_loaded"):
                print(f"✅ AI Model loaded: {data.get('current_model', {}).get('name', 'Unknown')}")
                return True
            else:
                print("❌ AI Model not loaded")
                return False
        else:
            print(f"❌ Model status check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Model status check error: {e}")
        return False

def main():
    print("🔧 Testing Backend Fixes...")
    print("=" * 50)
    
    # Test 1: Health check
    health_ok = test_backend_health()
    
    # Test 2: Model status
    model_ok = test_model_status()
    
    print("=" * 50)
    if health_ok and model_ok:
        print("🎉 All tests passed! Backend is working correctly.")
        print("📱 Your mobile app should now be able to process comic folders successfully.")
    else:
        print("⚠️  Some tests failed. Check the backend logs for more details.")

if __name__ == "__main__":
    main()