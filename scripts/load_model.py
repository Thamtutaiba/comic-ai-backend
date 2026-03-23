#!/usr/bin/env python3
"""Load a model via the API."""

import requests
import json

BASE_URL = "http://192.168.1.4:8888"

def get_auth_token():
    """Get authentication token."""
    try:
        # For development, we'll use a simple token request
        # In production, this would be proper authentication
        response = requests.post(f"{BASE_URL}/api/auth/pair", json={
            "device_name": "test-device",
            "device_type": "development"
        })
        
        if response.status_code == 200:
            data = response.json()
            return data.get("access_token")
        else:
            print(f"❌ Auth failed: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Auth error: {e}")
        return None

def list_models(token):
    """List available models."""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{BASE_URL}/api/models", headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            print("📋 Available models:")
            for model in data["models"]:
                status = "✅ LOADED" if model["is_loaded"] else "⭕ Available"
                print(f"  - {model['model_id']}: {model['name']} ({status})")
                print(f"    Size: {model['size_mb']}MB, VRAM: {model['vram_required_mb']}MB")
            
            print(f"\n💾 VRAM Usage: {data['used_vram_mb']}/{data['total_vram_mb']}MB")
            if data["current_model"]:
                print(f"🎯 Current model: {data['current_model']}")
            else:
                print("🎯 No model currently loaded")
                
            return data["models"]
        else:
            print(f"❌ Failed to list models: {response.status_code} - {response.text}")
            return []
            
    except Exception as e:
        print(f"❌ Error listing models: {e}")
        return []

def load_model(token, model_id):
    """Load a specific model."""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "model_id": model_id,
            "force_reload": False
        }
        
        print(f"🚀 Loading model: {model_id}...")
        response = requests.post(f"{BASE_URL}/api/models/switch", 
                               headers=headers, 
                               json=payload)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Model loaded successfully!")
            print(f"   Model: {data['model_id']}")
            print(f"   Load time: {data['load_time_seconds']:.2f}s")
            print(f"   VRAM usage: {data['vram_usage_mb']}MB")
            if data["previous_model"]:
                print(f"   Previous model: {data['previous_model']}")
            return True
        else:
            print(f"❌ Failed to load model: {response.status_code}")
            try:
                error_data = response.json()
                print(f"   Error: {error_data}")
            except:
                print(f"   Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error loading model: {e}")
        return False

def main():
    """Main function."""
    print("🤖 PC Backend AI Model Loader")
    print("=" * 40)
    
    # Get auth token
    print("🔐 Getting authentication token...")
    token = get_auth_token()
    if not token:
        print("❌ Failed to get auth token")
        return
    
    print("✅ Authentication successful")
    
    # List available models
    models = list_models(token)
    if not models:
        print("❌ No models available")
        return
    
    # Find a model to load (prefer smallest one for testing)
    available_models = [m for m in models if not m["is_loaded"]]
    if not available_models:
        print("✅ All models are already loaded")
        return
    
    # Load the first available model (TinyLlama)
    model_to_load = available_models[0]["model_id"]
    print(f"\n🎯 Selected model: {model_to_load}")
    
    success = load_model(token, model_to_load)
    
    if success:
        print("\n🎉 Model loading complete!")
        print("🔄 Checking status...")
        
        # List models again to confirm
        list_models(token)
    else:
        print("\n❌ Model loading failed")

if __name__ == "__main__":
    main()