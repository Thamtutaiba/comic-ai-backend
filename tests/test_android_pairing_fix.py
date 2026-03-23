#!/usr/bin/env python3
"""Test script to verify Android pairing fix works correctly."""

import requests
import json
import time

def test_pairing_flow():
    """Test the complete pairing flow with correct Android app format."""
    base_url = "http://192.168.2.45:8888"
    
    print("🔧 Testing Android Pairing Fix")
    print("=" * 50)
    
    # Step 1: Test pairing request (Android app format)
    print("\n1. Testing pairing request with app_version...")
    pairing_data = {
        "device_id": "android_test_device_123",
        "device_name": "ComicReaderApp",
        "app_version": "1.0.0"
    }
    
    try:
        response = requests.post(
            f"{base_url}/api/pair",
            json=pairing_data,
            headers={"Content-Type": "application/json"}
        )
        
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            pairing_code = data.get("pairing_code")
            expires_at = data.get("expires_at")
            
            print(f"   ✅ Pairing successful!")
            print(f"   📱 Pairing code: {pairing_code}")
            print(f"   ⏰ Expires at: {expires_at}")
            
            # Step 2: Test pairing completion
            print("\n2. Testing pairing completion...")
            complete_data = {
                "pairingCode": pairing_code,
                "deviceName": "ComicReaderApp Test"
            }
            
            complete_response = requests.post(
                f"{base_url}/api/pair/complete",
                json=complete_data,
                headers={"Content-Type": "application/json"}
            )
            
            print(f"   Status: {complete_response.status_code}")
            
            if complete_response.status_code == 200:
                complete_data = complete_response.json()
                print(f"   ✅ Pairing completion successful!")
                print(f"   📋 Response: {json.dumps(complete_data, indent=2)}")
                
                # Step 3: Test pairing status check
                print("\n3. Testing pairing status check...")
                status_data = {"pairingCode": pairing_code}
                
                status_response = requests.post(
                    f"{base_url}/api/pair/status",
                    json=status_data,
                    headers={"Content-Type": "application/json"}
                )
                
                print(f"   Status: {status_response.status_code}")
                
                if status_response.status_code == 200:
                    status_result = status_response.json()
                    print(f"   ✅ Status check successful!")
                    print(f"   📊 Status: {status_result.get('status')}")
                    
                    if status_result.get("authToken"):
                        auth_token = status_result["authToken"]
                        print(f"   🔑 Auth token received!")
                        print(f"   📱 Device ID: {auth_token.get('deviceId')}")
                        print(f"   ⏰ Expires: {auth_token.get('expiresAt')}")
                        
                        return True
                else:
                    print(f"   ❌ Status check failed: {status_response.text}")
            else:
                print(f"   ❌ Pairing completion failed: {complete_response.text}")
        else:
            print(f"   ❌ Pairing failed: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    return False

def test_old_format():
    """Test that old format (device_type) fails as expected."""
    base_url = "http://192.168.2.45:8888"
    
    print("\n🔍 Testing old format (should fail)")
    print("=" * 50)
    
    old_data = {
        "device_id": "old_format_test",
        "device_name": "ComicReaderApp",
        "device_type": "mobile"  # Old format
    }
    
    try:
        response = requests.post(
            f"{base_url}/api/pair",
            json=old_data,
            headers={"Content-Type": "application/json"}
        )
        
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 422:
            print(f"   ✅ Old format correctly rejected!")
            print(f"   📋 Error: {response.json()}")
        else:
            print(f"   ❌ Unexpected response: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Error: {e}")

if __name__ == "__main__":
    print("🚀 Android Pairing Fix Test")
    print("Testing backend at http://192.168.2.45:8888")
    
    # Test new format
    success = test_pairing_flow()
    
    # Test old format
    test_old_format()
    
    print("\n" + "=" * 50)
    if success:
        print("🎉 All tests passed! Android pairing fix is working correctly.")
        print("📱 Android app should now be able to connect successfully.")
    else:
        print("❌ Some tests failed. Check the backend logs for more details.")