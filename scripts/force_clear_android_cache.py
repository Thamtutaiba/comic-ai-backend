#!/usr/bin/env python3
"""
Force clear Android cache via WebSocket debug command
"""

import asyncio
import websockets
import json

async def force_clear_cache():
    print("🧹 FORCE CLEAR ANDROID CACHE")
    print("=" * 50)
    
    try:
        # Connect to WebSocket debug endpoint
        uri = "ws://192.168.1.7:8888/ws/debug"
        print(f"Connecting to {uri}...")
        
        async with websockets.connect(uri) as websocket:
            print("✅ Connected to WebSocket")
            
            # Send clear cache command
            clear_command = {
                "type": "clear_mobile_cache",
                "force": True,
                "clear_jobs": True,
                "clear_chat": True
            }
            
            await websocket.send(json.dumps(clear_command))
            print("📤 Sent clear cache command")
            
            # Wait for response
            response = await websocket.recv()
            print(f"📥 Response: {response}")
            
            print("✅ Cache clear command sent successfully")
            
    except Exception as e:
        print(f"❌ WebSocket clear failed: {e}")
        print("\n🔧 Alternative solutions:")
        print("1. In Android app: Settings > Clear App Data")
        print("2. In Android app: Look for 'Clear Cache' or 'Reset' button")
        print("3. Restart Android app completely")

if __name__ == "__main__":
    asyncio.run(force_clear_cache())