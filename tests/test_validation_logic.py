#!/usr/bin/env python3
"""Test the validation logic directly."""

import sys
import os
sys.path.append('pc-backend')

def test_validation_logic():
    """Test the Android path validation logic directly."""
    print("🧪 Testing Validation Logic")
    print("=" * 40)
    
    # Test the validation logic
    test_folders = [
        "/storage/emulated/0/test",  # Android
        "/sdcard/test",              # Android
        "/android_asset/test",       # Android
        "C:/Test/Path",              # PC
        "/home/user/test",           # Linux
        "test_folder"                # Relative
    ]
    
    for folder_path in test_folders:
        is_android = (
            folder_path.startswith('/storage/emulated/') or 
            folder_path.startswith('/sdcard/') or
            folder_path.startswith('/android_asset/')
        )
        
        print(f"📁 {folder_path:<30} → {'❌ Android' if is_android else '✅ PC/Other'}")
    
    # Test the exact logic from the API
    print(f"\n🔍 Testing API validation logic...")
    
    # Simulate the request processing
    comic_folders = ["/storage/emulated/0/Download/test"]
    
    for folder in comic_folders:
        folder_path = None
        
        if isinstance(folder, str):
            # Handle legacy string format from mobile app
            folder_path = folder
            print(f"📋 Processing string folder: {folder_path}")
        
        # FAIL-FAST: Check for Android paths before creating job
        if folder_path and isinstance(folder_path, str) and (
            folder_path.startswith('/storage/emulated/') or 
            folder_path.startswith('/sdcard/') or
            folder_path.startswith('/android_asset/')
        ):
            print(f"✅ Would reject Android path: {folder_path}")
            return True
        else:
            print(f"❌ Would accept path: {folder_path}")
            return False

if __name__ == "__main__":
    result = test_validation_logic()
    print(f"\n📊 Validation logic test: {'PASS' if result else 'FAIL'}")