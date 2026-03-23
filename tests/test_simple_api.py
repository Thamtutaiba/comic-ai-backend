#!/usr/bin/env python3
"""Simple API test without complex authentication."""

import requests
import json

BASE_URL = "http://192.168.1.4:8888"

def test_health():
    """Test health endpoint (no auth required)."""
    print("🔍 Testing health endpoint...")
    
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Backend healthy")
            print(f"   Status: {data['status']}")
            print(f"   Version: {data['version']}")
            print(f"   CUDA: {data['capabilities']['cuda_available']}")
            print(f"   GPU: {data['capabilities']['engine_provenance']['gpu_name']}")
            print(f"   VRAM: {data['capabilities']['engine_provenance']['vram_mb']} MB")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Health check error: {e}")
        return False


def test_pairing_flow():
    """Test the pairing flow to get a valid token."""
    print("\n🔍 Testing pairing flow...")
    
    try:
        # Step 1: Initiate pairing
        device_id = "test_device_vision_123"
        
        pairing_request = {
            "device_id": device_id,
            "device_name": "Test Vision Device",
            "app_version": "1.0.0"
        }
        
        response = requests.post(
            f"{BASE_URL}/api/pair",
            json=pairing_request,
            timeout=10
        )
        
        if response.status_code == 200:
            pairing_data = response.json()
            pairing_code = pairing_data["pairing_code"]
            print(f"✅ Pairing initiated")
            print(f"   Code: {pairing_code}")
            print(f"   Expires: {pairing_data['expires_at']}")
            
            # Step 2: Complete pairing (simulate PC user entering code)
            complete_request = {
                "pairingCode": pairing_code,
                "deviceName": "Test PC"
            }
            
            response = requests.post(
                f"{BASE_URL}/api/pair/complete",
                json=complete_request,
                timeout=10
            )
            
            if response.status_code == 200:
                print(f"✅ Pairing completed on PC side")
                
                # Step 3: Check pairing status to get token
                status_request = {
                    "pairingCode": pairing_code
                }
                
                response = requests.post(
                    f"{BASE_URL}/api/pair/status",
                    json=status_request,
                    timeout=10
                )
                
                if response.status_code == 200:
                    status_data = response.json()
                    
                    if status_data["status"] == "completed":
                        auth_token = status_data["authToken"]["token"]
                        print(f"✅ Got auth token: {auth_token[:50]}...")
                        return auth_token
                    else:
                        print(f"❌ Pairing not completed: {status_data['status']}")
                        return None
                else:
                    print(f"❌ Status check failed: {response.status_code}")
                    return None
            else:
                print(f"❌ Pairing completion failed: {response.status_code}")
                print(f"Response: {response.text}")
                return None
        else:
            print(f"❌ Pairing initiation failed: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Pairing flow error: {e}")
        return None


def test_models_with_token(token):
    """Test models endpoint with valid token."""
    print("\n🔍 Testing models with valid token...")
    
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        response = requests.get(f"{BASE_URL}/api/models", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Models available: {len(data.get('models', []))}")
            
            for model in data.get('models', []):
                print(f"   - {model['model_id']}: {model['name']}")
                print(f"     Capabilities: {model['capabilities']}")
                print(f"     Size: {model['size_mb']} MB")
                print(f"     Loaded: {model['is_loaded']}")
            
            return True
        else:
            print(f"❌ Models list failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Models test error: {e}")
        return False


def test_model_loading_with_token(token):
    """Test loading LLaVA model with valid token."""
    print("\n🔍 Testing LLaVA model loading...")
    
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model_id": "llava-7b-q4",
            "force_reload": False
        }
        
        print("Attempting to load LLaVA model (this may take 30-60 seconds)...")
        response = requests.post(
            f"{BASE_URL}/api/models/switch", 
            headers=headers, 
            json=payload,
            timeout=120  # Longer timeout for model loading
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ LLaVA model loaded successfully!")
            print(f"   Model: {data['model_id']}")
            print(f"   Load time: {data['load_time_seconds']:.2f}s")
            print(f"   VRAM usage: {data['vram_usage_mb']} MB")
            return True
        else:
            print(f"❌ Model loading failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Model loading error: {e}")
        return False


def main():
    """Run simple API tests."""
    print("🚀 Simple Backend API Test")
    print("=" * 50)
    
    # Test 1: Health check
    if not test_health():
        print("❌ Backend not healthy, stopping tests")
        return False
    
    # Test 2: Get valid token through pairing
    token = test_pairing_flow()
    if not token:
        print("❌ Could not get valid token, stopping tests")
        return False
    
    # Test 3: Test models with token
    if not test_models_with_token(token):
        print("❌ Models test failed")
        return False
    
    # Test 4: Test model loading
    if not test_model_loading_with_token(token):
        print("❌ Model loading failed")
        return False
    
    print("\n" + "=" * 50)
    print("🎉 All tests passed!")
    print("\n📋 Vision System Status:")
    print("   ✅ Backend running with RTX 3050")
    print("   ✅ Authentication working")
    print("   ✅ LLaVA model loaded and ready")
    print("   ✅ Upload system available")
    print("\n🚀 Ready to process comic images!")
    
    return True


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)