#!/usr/bin/env python3
"""Load LLaVA model via API."""

import requests
import json
import time

BASE_URL = "http://192.168.1.4:8888"

def get_token():
    """Get a valid token."""
    device_id = "test_device_123"
    
    # Initiate pairing
    pairing_request = {
        "device_id": device_id,
        "device_name": "Test Device",
        "app_version": "1.0.0"
    }
    
    response = requests.post(f"{BASE_URL}/api/pair", json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data["pairing_code"]
    
    # Complete pairing
    complete_request = {
        "pairingCode": pairing_code,
        "deviceName": "Test PC"
    }
    
    requests.post(f"{BASE_URL}/api/pair/complete", json=complete_request, timeout=10)
    
    # Get token
    status_request = {"pairingCode": pairing_code}
    response = requests.post(f"{BASE_URL}/api/pair/status", json=status_request, timeout=10)
    
    status_data = response.json()
    return status_data["authToken"]["token"]


def load_llava_model():
    """Load LLaVA model."""
    print("🤖 Loading LLaVA 1.5 7B Model")
    print("=" * 40)
    
    # Get token
    token = get_token()
    print(f"✅ Got token: {token[:30]}...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Load LLaVA model
    print("\n🔄 Loading LLaVA model...")
    
    model_data = {
        "name": "LLaVA 1.5 7B Vision",
        "model_type": "llava",
        "path": "C:\\Users\\conan\\.cache\\pc-backend-models\\llava-v1.5-7b-q4_k_m.gguf",
        "clip_model_path": "C:\\Users\\conan\\.cache\\pc-backend-models\\mmproj-model-f16.gguf",
        "quantization": "Q4_K_M",
        "context_length": 4096,
        "parameter_count": 7000000000,
        "vision_enabled": True
    }
    
    response = requests.post(
        f"{BASE_URL}/api/models/load",
        headers=headers,
        json=model_data,
        timeout=60  # Loading can take time
    )
    
    print(f"Load Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ LLaVA model loaded successfully!")
        print(f"   Model: {result.get('model_name', 'Unknown')}")
        print(f"   Vision: {result.get('vision_enabled', False)}")
        print(f"   GPU: {result.get('gpu_enabled', False)}")
        
        # Test vision capability
        print(f"\n🧪 Testing vision capability...")
        
        test_data = {
            "prompt": "Describe what you see in this image.",
            "image_path": "test_image.jpg",  # This would be a real image path
            "max_tokens": 100
        }
        
        # Note: This endpoint might not exist, but we're testing
        test_response = requests.post(
            f"{BASE_URL}/api/models/generate/vision",
            headers=headers,
            json=test_data,
            timeout=30
        )
        
        if test_response.status_code == 200:
            print("✅ Vision capability working!")
        else:
            print(f"⚠️ Vision test failed: {test_response.status_code}")
            
    else:
        print(f"❌ Failed to load LLaVA model: {response.text}")


if __name__ == "__main__":
    load_llava_model()