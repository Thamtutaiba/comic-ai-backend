#!/usr/bin/env python3
"""
Get current IP address of the backend server.
"""

import socket
import requests

def get_local_ip():
    """Get the local IP address that the backend is using."""
    try:
        # Connect to a remote server to determine which local IP is used
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception as e:
        print(f"❌ Error getting local IP: {e}")
        return None

def get_all_network_interfaces():
    """Get all network interfaces and their IPs."""
    import subprocess
    
    try:
        # Get network interfaces on Windows
        result = subprocess.run(['ipconfig'], capture_output=True, text=True, shell=True)
        
        if result.returncode == 0:
            print("🌐 All Network Interfaces:")
            print(result.stdout)
        else:
            print("❌ Failed to get network interfaces")
            
    except Exception as e:
        print(f"❌ Error getting network interfaces: {e}")

def test_backend_connection(ip):
    """Test if backend is accessible on given IP."""
    try:
        response = requests.get(f"http://{ip}:8888/health", timeout=3)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Backend accessible at {ip}:8888")
            print(f"   Status: {data.get('status')}")
            print(f"   Uptime: {data.get('uptime_seconds', 0):.1f}s")
            return True
        else:
            print(f"❌ Backend not accessible at {ip}:8888 (status: {response.status_code})")
            return False
    except Exception as e:
        print(f"❌ Cannot connect to {ip}:8888 - {e}")
        return False

def main():
    print("🔍 BACKEND IP ADDRESS CHECK")
    print("=" * 50)
    
    # 1. Get current local IP
    print("\n1. Current Local IP:")
    local_ip = get_local_ip()
    if local_ip:
        print(f"   📍 Primary IP: {local_ip}")
        test_backend_connection(local_ip)
    
    # 2. Show all network interfaces
    print(f"\n2. All Network Interfaces:")
    get_all_network_interfaces()
    
    # 3. Test common IPs
    print(f"\n3. Testing Common IP Ranges:")
    common_ips = [
        "192.168.1.7",   # Current from log
        "192.168.2.45",  # Previous from log
        "192.168.1.6",   # Mentioned
        "192.168.1.4",   # Mentioned
        "localhost",
        "127.0.0.1"
    ]
    
    working_ips = []
    for ip in common_ips:
        if test_backend_connection(ip):
            working_ips.append(ip)
    
    print(f"\n" + "=" * 50)
    print(f"📊 SUMMARY:")
    if working_ips:
        print(f"✅ Backend accessible at:")
        for ip in working_ips:
            print(f"   - http://{ip}:8888")
        
        print(f"\n💡 Use this IP in your Android app:")
        print(f"   {working_ips[0]}:8888")
    else:
        print(f"❌ Backend not accessible on any tested IP")
        print(f"💡 Make sure backend is running: python -m app.main")

if __name__ == "__main__":
    main()