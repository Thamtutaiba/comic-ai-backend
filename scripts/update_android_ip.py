#!/usr/bin/env python3
"""
Automatically update Android app with current backend IP address.
"""

import socket
import json
import os
import requests

def get_current_backend_ip():
    """Get current IP where backend is accessible."""
    
    # Try to get local IP
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        
        # Test if backend is accessible on this IP
        response = requests.get(f"http://{local_ip}:8888/health", timeout=3)
        if response.status_code == 200:
            return local_ip
    except:
        pass
    
    # Fallback: try common IP ranges
    import subprocess
    try:
        result = subprocess.run(['ipconfig'], capture_output=True, text=True, shell=True)
        lines = result.stdout.split('\n')
        
        for line in lines:
            if 'IPv4 Address' in line and '192.168.' in line:
                ip = line.split(':')[-1].strip()
                try:
                    response = requests.get(f"http://{ip}:8888/health", timeout=2)
                    if response.status_code == 200:
                        return ip
                except:
                    continue
    except:
        pass
    
    return None

def update_android_config(ip_address):
    """Update Android app configuration with new IP."""
    
    config_files = [
        "ComicReaderApp/services/RemoteAIService.ts",
        "ComicReaderApp/components/FolderList/components/RemoteAITabContent.tsx"
    ]
    
    updated_files = []
    
    for config_file in config_files:
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Find and replace IP addresses
                import re
                
                # Pattern to match IP addresses in the format http://192.168.x.x:8888
                pattern = r'http://192\.168\.\d+\.\d+:8888'
                new_url = f'http://{ip_address}:8888'
                
                if re.search(pattern, content):
                    updated_content = re.sub(pattern, new_url, content)
                    
                    with open(config_file, 'w', encoding='utf-8') as f:
                        f.write(updated_content)
                    
                    updated_files.append(config_file)
                    print(f"✅ Updated {config_file}")
                else:
                    print(f"⚠️ No IP pattern found in {config_file}")
                    
            except Exception as e:
                print(f"❌ Error updating {config_file}: {e}")
        else:
            print(f"⚠️ File not found: {config_file}")
    
    return updated_files

def create_ip_config_file(ip_address):
    """Create a configuration file with current IP."""
    
    config = {
        "backend_ip": ip_address,
        "backend_port": 8888,
        "backend_url": f"http://{ip_address}:8888",
        "last_updated": "2026-01-03T22:30:00Z"
    }
    
    config_path = "backend_ip_config.json"
    
    try:
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=2)
        
        print(f"✅ Created config file: {config_path}")
        return config_path
    except Exception as e:
        print(f"❌ Error creating config file: {e}")
        return None

def show_qr_code(ip_address):
    """Generate QR code for easy mobile configuration."""
    
    try:
        import qrcode
        
        # Create QR code with backend URL
        backend_url = f"http://{ip_address}:8888"
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(backend_url)
        qr.make(fit=True)
        
        print(f"\n📱 QR Code for mobile app:")
        qr.print_ascii()
        print(f"URL: {backend_url}")
        
    except ImportError:
        print(f"\n📱 Install qrcode for QR generation: pip install qrcode[pil]")
        print(f"Backend URL: http://{ip_address}:8888")

def main():
    print("🔄 ANDROID IP UPDATE TOOL")
    print("=" * 50)
    
    # 1. Get current backend IP
    print("1. Detecting current backend IP...")
    current_ip = get_current_backend_ip()
    
    if not current_ip:
        print("❌ Cannot detect backend IP. Make sure backend is running.")
        return
    
    print(f"✅ Backend detected at: {current_ip}:8888")
    
    # 2. Update Android configuration files
    print(f"\n2. Updating Android app configuration...")
    updated_files = update_android_config(current_ip)
    
    if updated_files:
        print(f"✅ Updated {len(updated_files)} files")
    else:
        print(f"⚠️ No files were updated")
    
    # 3. Create config file
    print(f"\n3. Creating configuration file...")
    config_file = create_ip_config_file(current_ip)
    
    # 4. Show QR code for easy mobile setup
    print(f"\n4. Mobile setup information...")
    show_qr_code(current_ip)
    
    print(f"\n" + "=" * 50)
    print(f"📋 SUMMARY:")
    print(f"✅ Backend IP: {current_ip}:8888")
    print(f"✅ Config file: backend_ip_config.json")
    
    if updated_files:
        print(f"✅ Updated files:")
        for file in updated_files:
            print(f"   - {file}")
    
    print(f"\n💡 Next steps:")
    print(f"1. Rebuild Android app with updated IP")
    print(f"2. Or manually set IP in app to: {current_ip}")
    print(f"3. Test connection from mobile device")

if __name__ == "__main__":
    main()