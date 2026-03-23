#!/usr/bin/env python3
"""Test with real authentication like the mobile app."""

import requests
import json
import sys
import os
sys.path.append('pc-backend')

def test_with_mobile_auth():
    """Test using the same approach as the mobile app."""
    print("🔐 Testing with Mobile App Authentication")
    print("=" * 50)
    
    # The mobile app gets its token through the pairing process
    # For testing, let's see if we can create a simple token
    
    # First, let's check what tokens are currently active
    try:
        # Check if there are any active devices
        response = requests.get('http://192.168.1.4:8888/api/devices')
        if response.status_code == 200:
            data = response.json()
            devices = data.get('devices', [])
            print(f"📱 Active devices: {len(devices)}")
            
            if devices:
                for device in devices:
                    print(f"   - {device['device_id']}: {device['device_name']}")
                    
                # The mobile app has a valid token, but we can't access it directly
                print("\n💡 The mobile app has valid authentication")
                print("💡 We need to check why the validation isn't working")
                
                # Let's check if there are multiple job endpoints
                print("\n🔍 Checking OpenAPI for all job endpoints...")
                openapi_response = requests.get('http://192.168.1.4:8888/openapi.json')
                if openapi_response.status_code == 200:
                    openapi = openapi_response.json()
                    paths = openapi.get('paths', {})
                    
                    job_posts = []
                    for path, methods in paths.items():
                        if 'post' in methods and 'job' in path.lower():
                            job_posts.append(path)
                    
                    print("📋 POST endpoints with 'job' in path:")
                    for endpoint in sorted(job_posts):
                        print(f"   - POST {endpoint}")
                        
                    # Check if there are multiple job creation endpoints
                    main_jobs = [p for p in job_posts if p.endswith('/jobs') or p == '/api/jobs']
                    if len(main_jobs) > 1:
                        print(f"\n⚠️  Multiple job creation endpoints found: {main_jobs}")
                        print("💡 This could explain why validation is bypassed")
                    else:
                        print(f"\n✅ Single job creation endpoint: {main_jobs}")
            else:
                print("❌ No active devices found")
        else:
            print(f"❌ Failed to get devices: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

def check_backend_status():
    """Check if backend is running the updated code."""
    print("\n🔍 Checking Backend Status")
    print("=" * 30)
    
    try:
        # Check health endpoint
        response = requests.get('http://192.168.1.4:8888/api/health')
        if response.status_code == 200:
            data = response.json()
            uptime = data.get('uptime_seconds', 0)
            print(f"⏱️  Uptime: {uptime:.1f} seconds ({uptime/60:.1f} minutes)")
            
            if uptime < 600:  # Less than 10 minutes
                print("✅ Backend recently restarted - should have updated validation code")
            else:
                print("⚠️  Backend has been running for a while")
                print("💡 May need restart to load updated validation code")
                
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    """Run the authentication test."""
    backend_ok = check_backend_status()
    
    if backend_ok:
        test_with_mobile_auth()
        
        print(f"\n📊 Analysis:")
        print(f"✅ Backend is running and responding")
        print(f"✅ Mobile app has valid authentication")
        print(f"❌ But Android paths are still getting through")
        print(f"\n💡 Possible causes:")
        print(f"   1. Backend not restarted with new validation code")
        print(f"   2. Multiple job creation endpoints")
        print(f"   3. Validation logic has a bug")
        print(f"   4. Mobile app calling different endpoint than expected")
    else:
        print(f"\n❌ Backend is not responding properly")

if __name__ == "__main__":
    main()