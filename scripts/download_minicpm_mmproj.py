#!/usr/bin/env python3
"""
Download MiniCPM-V mmproj (vision projector) file.
This is REQUIRED for MiniCPM-V to actually see and analyze images!
"""

import os
import sys
import requests
from pathlib import Path
from tqdm import tqdm

def download_file(url: str, filepath: Path, expected_size: int = None):
    """Download file with progress bar."""
    print(f"Downloading {filepath.name}...")
    
    response = requests.get(url, stream=True)
    response.raise_for_status()
    
    total_size = int(response.headers.get('content-length', 0))
    
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    with open(filepath, 'wb') as f, tqdm(
        desc=filepath.name,
        total=total_size,
        unit='B',
        unit_scale=True,
        unit_divisor=1024,
    ) as pbar:
        for chunk in response.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
                pbar.update(len(chunk))
    
    print(f"✅ Downloaded: {filepath}")

def main():
    """Download MiniCPM-V mmproj file."""
    
    # Model cache directory
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    models_dir.mkdir(parents=True, exist_ok=True)
    
    print("🚀 Downloading MiniCPM-V Vision Projector (mmproj)")
    print("=" * 50)
    print("This file is REQUIRED for MiniCPM-V to see images!")
    print("Without it, the model cannot analyze images at all.")
    print()
    
    # mmproj file to download
    mmproj_file = {
        "name": "minicpm-mmproj-model-f16.gguf",
        "url": "https://huggingface.co/koboldcpp/mmproj/resolve/main/minicpm-mmproj-model-f16.gguf",
        "description": "MiniCPM-V vision projector (required for image analysis)"
    }
    
    filepath = models_dir / mmproj_file["name"]
    
    print(f"📁 Download directory: {models_dir}")
    print(f"📦 File: {mmproj_file['name']}")
    print()
    
    if filepath.exists():
        print(f"✅ {mmproj_file['name']} already exists!")
        print(f"   Location: {filepath}")
        return True
        
    try:
        download_file(mmproj_file["url"], filepath)
    except Exception as e:
        print(f"❌ Failed to download: {e}")
        return False
    
    print()
    print("🎉 MiniCPM-V mmproj download completed!")
    print()
    print(f"📍 File location: {filepath}")
    print()
    print("📋 Next steps:")
    print("1. Restart the backend")
    print("2. The model should now be able to see and analyze images!")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
