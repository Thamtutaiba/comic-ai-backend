#!/usr/bin/env python3
"""Test the path resolution logic."""

import os
from pathlib import Path

def resolve_folder_path(folder_path: str) -> str:
    """
    Resolve folder path, handling special upload:// paths.
    
    Args:
        folder_path: Original folder path (may be upload:// format)
        
    Returns:
        Resolved file system path
    """
    if folder_path.startswith('upload://'):
        # Extract upload session ID
        upload_id = folder_path.replace('upload://', '')
        
        # Get upload directory (same as in uploads.py)
        upload_dir = Path.home() / ".cache" / "pc-backend-uploads" / upload_id
        
        print(f"Resolved upload path {folder_path} -> {upload_dir}")
        return str(upload_dir)
    
    return folder_path

def test_path_resolution():
    """Test path resolution with actual upload directories."""
    print("🧪 Testing Path Resolution Logic")
    print("=" * 50)
    
    # Test with the upload ID from the Android logs
    android_upload_id = "fad33a00-ece6-4f1a-a51f-807141721fed"
    upload_path = f"upload://{android_upload_id}"
    
    print(f"\n1. Testing Android upload path: {upload_path}")
    resolved_path = resolve_folder_path(upload_path)
    print(f"   Resolved to: {resolved_path}")
    print(f"   Exists: {os.path.exists(resolved_path)}")
    
    if os.path.exists(resolved_path):
        try:
            files = os.listdir(resolved_path)
            print(f"   Files found: {len(files)}")
            for file in files[:5]:  # Show first 5 files
                print(f"     - {file}")
        except Exception as e:
            print(f"   Error listing files: {e}")
    
    # Test with the test upload ID
    test_upload_id = "dceb6d7d-13a3-4192-a744-da4bb09cd11e"
    test_upload_path = f"upload://{test_upload_id}"
    
    print(f"\n2. Testing test upload path: {test_upload_path}")
    resolved_path = resolve_folder_path(test_upload_path)
    print(f"   Resolved to: {resolved_path}")
    print(f"   Exists: {os.path.exists(resolved_path)}")
    
    if os.path.exists(resolved_path):
        try:
            files = os.listdir(resolved_path)
            print(f"   Files found: {len(files)}")
            for file in files:
                print(f"     - {file}")
        except Exception as e:
            print(f"   Error listing files: {e}")
    
    # Test with regular path
    regular_path = "C:\\Users\\test\\folder"
    print(f"\n3. Testing regular path: {regular_path}")
    resolved_path = resolve_folder_path(regular_path)
    print(f"   Resolved to: {resolved_path}")
    print(f"   Should be unchanged: {regular_path == resolved_path}")

if __name__ == "__main__":
    test_path_resolution()