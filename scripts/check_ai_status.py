#!/usr/bin/env python3
"""Check AI engine status."""

import requests

BASE_URL = "http://192.168.2.45:8888"

def check_health():
    """Check backend health and AI status."""
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=10)
        print(f"Health Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Response: {data}")
            
            capabilities = data.get('capabilities', {})
            print(f"\n🔍 AI Capabilities:")
            print(f"  - Has GPU: {capabilities.get('hasGPU', 'Unknown')}")
            print(f"  - Model Loaded: {capabilities.get('modelLoaded', 'Unknown')}")
            print(f"  - Max Concurrent Jobs: {capabilities.get('maxConcurrentJobs', 'Unknown')}")
            print(f"  - Features: {capabilities.get('features', 'Unknown')}")
            
            if not capabilities.get('modelLoaded', False):
                print("\n❌ No AI model loaded - this is why jobs stay at 0%")
            else:
                print("\n✅ AI model is loaded")
                
    except Exception as e:
        print(f"❌ Health check failed: {e}")

def check_models():
    """Check available models."""
    try:
        response = requests.get(f"{BASE_URL}/api/models", timeout=10)
        print(f"\nModels Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Available models: {data}")
        else:
            print(f"Models check failed: {response.text}")
    except Exception as e:
        print(f"❌ Models check failed: {e}")

if __name__ == "__main__":
    print("🔍 Checking AI Backend Status...")
    check_health()
    check_models()