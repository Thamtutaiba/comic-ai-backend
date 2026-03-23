#!/usr/bin/env python3
"""Check available models on the backend."""

import requests
import json

def get_token():
    """Get a valid token."""
    device_id = "test_device_123"
    
    # Initiate pairing
    pairing_request = {
        "device_id": device_id,
        "device_name": "Test Device",
        "app_version": "1.0.0"
    }
    
    response = requests.post("http://192.168.2.45:8888/api/pair", json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data["pairing_code"]
    
    # Complete pairing
    complete_request = {
        "pairingCode": pairing_code,
        "deviceName": "Test PC"
    }
    
    requests.post("http://192.168.2.45:8888/api/pair/complete", json=complete_request, timeout=10)
    
    # Get token
    status_request = {"pairingCode": pairing_code}
    response = requests.post("http://192.168.2.45:8888/api/pair/status", json=status_request, timeout=10)
    
    status_data = response.json()
    return status_data["authToken"]["token"]


def check_models():
    """Check available models."""
    print("🔍 Checking Available Models")
    print("=" * 40)
    
    # Get token
    token = get_token()
    print(f"✅ Got token: {token[:30]}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Check available models
    print("\n📋 Available Models:")
    response = requests.get(
        "http://192.168.2.45:8888/api/models/available",
        headers=headers,
        timeout=10
    )
    
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        models_data = response.json()
        models = models_data.get('models', [])
        
        if models:
            for i, model in enumerate(models):
                print(f"\n📋 Model {i+1}:")
                print(f"   Name: {model.get('name', 'Unknown')}")
                print(f"   Path: {model.get('path', 'Unknown')}")
                print(f"   Type: {model.get('model_type', 'Unknown')}")
                print(f"   Vision: {model.get('vision_enabled', False)}")
                print(f"   Size: {model.get('parameter_count', 'Unknown')} parameters")
        else:
            print("📭 No models found")
    else:
        print(f"❌ Error: {response.text}")
    
    # Check currently loaded model
    print(f"\n🔄 Currently Loaded Model:")
    response = requests.get(
        "http://192.168.2.45:8888/api/models/status",
        headers=headers,
        timeout=10
    )
    
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        status_data = response.json()
        if status_data.get('model_loaded'):
            print(f"✅ Loaded: {status_data.get('model_name', 'Unknown')}")
            print(f"   Vision: {status_data.get('vision_enabled', False)}")
            print(f"   GPU: {status_data.get('gpu_enabled', False)}")
        else:
            print("❌ No model currently loaded")
    else:
        print(f"❌ Error: {response.text}")


if __name__ == "__main__":
    check_models()