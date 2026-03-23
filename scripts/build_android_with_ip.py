#!/usr/bin/env python3
"""
Build Android app with updated backend IP configuration.
"""

import subprocess
import os
import sys

def get_current_backend_ip():
    """Get current backend IP."""
    import socket
    import requests
    
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        
        # Test if backend is accessible
        response = requests.get(f"http://{local_ip}:8888/health", timeout=3)
        if response.status_code == 200:
            return local_ip
    except:
        pass
    
    return None

def update_backend_ip_in_code(ip_address):
    """Update backend IP in RemoteAIService.ts"""
    
    service_file = "ComicReaderApp/services/RemoteAIService.ts"
    
    if os.path.exists(service_file):
        try:
            with open(service_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Update the IP in addCurrentBackend method
            import re
            pattern = r"addManualBackend\('[\d\.]+', 8888\)"
            replacement = f"addManualBackend('{ip_address}', 8888)"
            
            if re.search(pattern, content):
                updated_content = re.sub(pattern, replacement, content)
                
                with open(service_file, 'w', encoding='utf-8') as f:
                    f.write(updated_content)
                
                print(f"✅ Updated RemoteAIService.ts with IP: {ip_address}")
                return True
            else:
                print(f"⚠️ IP pattern not found in {service_file}")
                return False
                
        except Exception as e:
            print(f"❌ Error updating {service_file}: {e}")
            return False
    else:
        print(f"❌ File not found: {service_file}")
        return False

def build_android_app():
    """Build Android app."""
    
    print("📱 Building Android app...")
    
    try:
        # Change to Android app directory
        os.chdir("ComicReaderApp")
        
        # Install dependencies
        print("📦 Installing dependencies...")
        result = subprocess.run(['npm', 'install'], capture_output=True, text=True)
        if result.returncode != 0:
            print(f"❌ npm install failed: {result.stderr}")
            return False
        
        # Build for Android
        print("🔨 Building Android app...")
        result = subprocess.run(['npx', 'react-native', 'run-android'], capture_output=True, text=True)
        if result.returncode != 0:
            print(f"❌ Android build failed: {result.stderr}")
            print(f"Stdout: {result.stdout}")
            return False
        
        print("✅ Android app built successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Build error: {e}")
        return False
    finally:
        # Change back to original directory
        os.chdir("..")

def main():
    print("📱 ANDROID APP BUILD WITH IP UPDATE")
    print("=" * 50)
    
    # 1. Get current backend IP
    print("1. Detecting current backend IP...")
    current_ip = get_current_backend_ip()
    
    if not current_ip:
        print("❌ Cannot detect backend IP. Make sure backend is running.")
        print("   Start backend: cd pc-backend && python -m app.main")
        return
    
    print(f"✅ Backend detected at: {current_ip}:8888")
    
    # 2. Update IP in code
    print(f"\n2. Updating Android app code...")
    if not update_backend_ip_in_code(current_ip):
        print("⚠️ Failed to update IP in code, but continuing with build...")
    
    # 3. Build Android app
    print(f"\n3. Building Android app...")
    if build_android_app():
        print(f"\n✅ SUCCESS!")
        print(f"📱 Android app built with backend IP: {current_ip}:8888")
        print(f"🚀 Install and run the app on your device")
    else:
        print(f"\n❌ BUILD FAILED!")
        print(f"💡 Try building manually:")
        print(f"   cd ComicReaderApp")
        print(f"   npm install")
        print(f"   npx react-native run-android")
    
    print(f"\n📋 Backend IP: {current_ip}:8888")
    print(f"💡 If IP changes again, run: python fix_android_connection.py")

if __name__ == "__main__":
    main()