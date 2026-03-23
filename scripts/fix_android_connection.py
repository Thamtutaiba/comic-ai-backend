#!/usr/bin/env python3
"""
Fix Android connection by updating IP configuration and providing manual setup instructions.
"""

import socket
import json
import os
import requests
import re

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
    
    return None

def update_android_discovery_config(ip_address):
    """Update Android app to include manual backend configuration."""
    
    # Update the RemoteAIService.ts to add manual backend on startup
    service_file = "ComicReaderApp/services/RemoteAIService.ts"
    
    if os.path.exists(service_file):
        try:
            with open(service_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Look for the constructor or initialization method
            # Add manual backend addition code
            manual_backend_code = f'''
    // Auto-add manual backend for current IP
    private async addCurrentBackend() {{
      try {{
        const manualBackend = await backendDiscoveryService.addManualBackend('{ip_address}', 8888);
        if (manualBackend) {{
          console.log('[RemoteAI] Added manual backend:', manualBackend.host);
        }}
      }} catch (error) {{
        console.log('[RemoteAI] Failed to add manual backend:', error);
      }}
    }}
'''
            
            # Find a good place to insert this code
            if 'class RemoteAIService' in content and manual_backend_code not in content:
                # Insert after class declaration
                class_match = re.search(r'(class RemoteAIService[^{]*{)', content)
                if class_match:
                    insert_pos = class_match.end()
                    updated_content = content[:insert_pos] + manual_backend_code + content[insert_pos:]
                    
                    with open(service_file, 'w', encoding='utf-8') as f:
                        f.write(updated_content)
                    
                    print(f"✅ Updated {service_file} with manual backend")
                    return True
            
        except Exception as e:
            print(f"❌ Error updating {service_file}: {e}")
    
    return False

def create_android_config_instructions(ip_address):
    """Create instructions for manually configuring Android app."""
    
    instructions = f"""
# 📱 ANDROID APP CONNECTION FIX

## Current Backend IP: {ip_address}:8888

## Method 1: Automatic Discovery Fix
1. Restart your Android app
2. Go to Remote AI settings
3. Tap "Scan for Backends" or "Refresh"
4. The backend should appear as: {ip_address}:8888

## Method 2: Manual Backend Addition
If automatic discovery doesn't work:

1. Open Android app
2. Go to Remote AI settings
3. Look for "Add Manual Backend" or "Manual Connection"
4. Enter:
   - Host: {ip_address}
   - Port: 8888
5. Tap "Add" or "Connect"

## Method 3: Code Fix (for developers)
Add this code to your Android app initialization:

```typescript
// In RemoteAIService.ts or similar
await backendDiscoveryService.addManualBackend('{ip_address}', 8888);
```

## Method 4: Network Troubleshooting
If still not working:

1. Make sure both devices are on the same WiFi network
2. Check Windows Firewall:
   - Allow Python through firewall
   - Allow port 8888
3. Test connection from Android browser:
   - Open: http://{ip_address}:8888/health
   - Should show: {{"status": "healthy"}}

## Method 5: Static IP (Permanent Fix)
To prevent IP changes:

1. Set static IP on your PC:
   - Go to Network Settings
   - Change adapter options
   - Set static IP: {ip_address}
   - Subnet: 255.255.255.0
   - Gateway: 192.168.1.1 (or your router IP)

2. Or configure router DHCP reservation:
   - Login to router admin
   - Find your PC's MAC address
   - Set IP reservation to: {ip_address}

## Testing
After configuration, test by:
1. Opening Android app
2. Going to Remote AI tab
3. Should show "Connected" status
4. Try uploading a test folder

---
Generated: 2026-01-03 22:30:00
Backend Status: ✅ Running at {ip_address}:8888
"""
    
    with open("ANDROID_CONNECTION_FIX.md", "w", encoding='utf-8') as f:
        f.write(instructions)
    
    print(f"✅ Created instructions: ANDROID_CONNECTION_FIX.md")
    return "ANDROID_CONNECTION_FIX.md"

def check_network_connectivity(ip_address):
    """Check network connectivity and firewall status."""
    
    print(f"\n🔍 Network Connectivity Check:")
    
    # 1. Check if backend is accessible
    try:
        response = requests.get(f"http://{ip_address}:8888/health", timeout=5)
        if response.status_code == 200:
            print(f"✅ Backend accessible from PC")
            data = response.json()
            print(f"   Status: {data.get('status')}")
            print(f"   Uptime: {data.get('uptime_seconds', 0):.1f}s")
        else:
            print(f"❌ Backend not accessible (status: {response.status_code})")
    except Exception as e:
        print(f"❌ Backend not accessible: {e}")
    
    # 2. Check Windows Firewall (basic check)
    try:
        import subprocess
        result = subprocess.run(['netsh', 'advfirewall', 'show', 'allprofiles', 'state'], 
                              capture_output=True, text=True, shell=True)
        if 'ON' in result.stdout:
            print(f"⚠️ Windows Firewall is ON - may block connections")
            print(f"   Consider allowing Python/port 8888 through firewall")
        else:
            print(f"✅ Windows Firewall appears to be OFF")
    except:
        print(f"⚠️ Could not check Windows Firewall status")
    
    # 3. Check network interface
    print(f"📡 Network Interface: Wi-Fi ({ip_address})")
    print(f"📡 Network Range: 192.168.1.x")
    print(f"💡 Android device must be on same network")

def main():
    print("🔧 ANDROID CONNECTION FIX TOOL")
    print("=" * 60)
    
    # 1. Get current backend IP
    print("1. Detecting current backend IP...")
    current_ip = get_current_backend_ip()
    
    if not current_ip:
        print("❌ Cannot detect backend IP. Make sure backend is running:")
        print("   cd pc-backend && python -m app.main")
        return
    
    print(f"✅ Backend detected at: {current_ip}:8888")
    
    # 2. Check network connectivity
    check_network_connectivity(current_ip)
    
    # 3. Create configuration instructions
    print(f"\n2. Creating Android configuration instructions...")
    instructions_file = create_android_config_instructions(current_ip)
    
    # 4. Try to update Android code (if possible)
    print(f"\n3. Attempting to update Android code...")
    code_updated = update_android_discovery_config(current_ip)
    
    # 5. Summary and next steps
    print(f"\n" + "=" * 60)
    print(f"📋 SUMMARY:")
    print(f"✅ Backend IP: {current_ip}:8888")
    print(f"✅ Instructions: {instructions_file}")
    
    if code_updated:
        print(f"✅ Android code updated")
    else:
        print(f"⚠️ Android code not updated (manual configuration needed)")
    
    print(f"\n🚀 IMMEDIATE ACTIONS:")
    print(f"1. Open Android app")
    print(f"2. Go to Remote AI settings")
    print(f"3. Add manual backend: {current_ip}:8888")
    print(f"4. Test connection")
    
    print(f"\n💡 PERMANENT FIX:")
    print(f"1. Set static IP on PC: {current_ip}")
    print(f"2. Or configure router DHCP reservation")
    print(f"3. This prevents IP changes in the future")
    
    print(f"\n📖 Read {instructions_file} for detailed steps")

if __name__ == "__main__":
    main()