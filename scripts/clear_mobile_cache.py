#!/usr/bin/env python3
"""
Clear mobile app cache by sending a special WebSocket message.
This will force the mobile app to clear its local job cache.
"""

import asyncio
import websockets
import json
from datetime import datetime

async def clear_mobile_cache():
    """Send cache clear command to mobile app via WebSocket."""
    
    print("🧹 Clearing Mobile App Cache")
    print("=" * 50)
    
    # WebSocket server details
    ws_host = "192.168.2.45"
    ws_port = 8888
    
    try:
        # Connect to WebSocket server
        uri = f"ws://{ws_host}:{ws_port}/ws/debug"
        print(f"📡 Connecting to WebSocket: {uri}")
        
        async with websockets.connect(uri) as websocket:
            print("✅ Connected to WebSocket server")
            
            # Send cache clear command
            clear_message = {
                "type": "system.cache_clear",
                "payload": {
                    "clear_jobs": True,
                    "clear_chat": True,
                    "clear_provenance": False,
                    "reason": "Manual cache clear",
                    "timestamp": datetime.now().isoformat()
                }
            }
            
            await websocket.send(json.dumps(clear_message))
            print("📤 Sent cache clear command")
            
            # Wait for acknowledgment
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                response_data = json.loads(response)
                print(f"📥 Response: {response_data}")
            except asyncio.TimeoutError:
                print("⏰ No response received (timeout)")
            
            print("✅ Cache clear command sent successfully")
            
    except Exception as e:
        print(f"❌ Failed to clear cache: {e}")
        print("\n💡 Alternative solutions:")
        print("1. In mobile app: Pull down to refresh on 'My Jobs' tab")
        print("2. In mobile app: Use 'Clear Pairing Data (Debug)' button")
        print("3. Restart the mobile app completely")
        print("4. Clear app data from Android settings")

if __name__ == "__main__":
    print(f"🕐 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    asyncio.run(clear_mobile_cache())