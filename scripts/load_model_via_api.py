#!/usr/bin/env python3
"""Load model via API endpoint."""

import requests
import json

BASE_URL = "http://192.168.1.4:8888"

def check_model_status():
    """Check current model status."""
    try:
        response = requests.get(f"{BASE_URL}/api/test/model-status")
        
        if response.status_code == 200:
            data = response.json()
            print("📊 Current Model Status:")
            print(f"   Success: {data['success']}")
            
            if data['success']:
                print(f"   Model loaded: {data['model_loaded']}")
                print(f"   Model status: {data['model_status']}")
                
                if data['model_loaded']:
                    print(f"   Model name: {data.get('model_name', 'Unknown')}")
                    print(f"   Model type: {data.get('model_type', 'Unknown')}")
                    print(f"   Quantization: {data.get('quantization', 'Unknown')}")
                    print(f"   Vision enabled: {data.get('vision_enabled', False)}")
                
                memory = data.get('memory_usage', {})
                if memory:
                    print(f"   System RAM: {memory.get('system_memory_available_mb', 0)}MB available")
                    if 'gpu_memory_free_mb' in memory:
                        print(f"   GPU VRAM: {memory.get('gpu_memory_free_mb', 0)}MB free")
            else:
                print(f"   Error: {data.get('error', 'Unknown error')}")
                
            return data
        else:
            print(f"❌ Failed to check status: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Error checking status: {e}")
        return None

def load_model():
    """Load test model."""
    try:
        print("🚀 Loading test model...")
        response = requests.post(f"{BASE_URL}/api/test/load-model")
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Model loaded successfully!")
            print(f"   Model: {data['model_name']}")
            print(f"   Type: {data['model_type']}")
            print(f"   Quantization: {data['quantization']}")
            print(f"   Test generation: '{data['test_generation']}'")
            
            memory = data.get('memory_usage', {})
            if memory:
                print(f"   Estimated memory: {memory.get('estimated_memory_mb', 0)}MB")
            
            return True
        else:
            print(f"❌ Failed to load model: {response.status_code}")
            try:
                error_data = response.json()
                print(f"   Error: {error_data.get('detail', 'Unknown error')}")
            except:
                print(f"   Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error loading model: {e}")
        return False

def test_generation(prompt="Hello, how are you?"):
    """Test text generation."""
    try:
        print(f"🧪 Testing generation with prompt: '{prompt}'")
        
        payload = {
            "prompt": prompt,
            "max_tokens": 30
        }
        
        response = requests.post(f"{BASE_URL}/api/test/test-generation", json=payload)
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Generation successful!")
            print(f"   Prompt: '{data['prompt']}'")
            print(f"   Generated: '{data['generated_text']}'")
            print(f"   Model: {data['model_info']['name']}")
            return True
        else:
            print(f"❌ Generation failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"   Error: {error_data.get('detail', 'Unknown error')}")
            except:
                print(f"   Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error during generation: {e}")
        return False

def main():
    """Main function."""
    print("🤖 PC Backend AI Model Loader (via API)")
    print("=" * 50)
    
    # Check initial status
    print("1️⃣ Checking initial model status...")
    status = check_model_status()
    
    if status and status.get('success') and status.get('model_loaded'):
        print("✅ Model already loaded!")
    else:
        print("\n2️⃣ Loading model...")
        success = load_model()
        
        if not success:
            print("❌ Model loading failed")
            return
    
    print("\n3️⃣ Checking status after loading...")
    check_model_status()
    
    print("\n4️⃣ Testing text generation...")
    test_generation("What is artificial intelligence?")
    
    print("\n🎉 Model loading and testing complete!")
    print("✅ The backend should now be able to process AI jobs")

if __name__ == "__main__":
    main()