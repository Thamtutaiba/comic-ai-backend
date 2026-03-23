#!/usr/bin/env python3
"""
Download MiniCPM-V-2.6 GGUF model for uncensored vision analysis.
This model is much better than BakLLaVA for NSFW content analysis.
"""

import os
import sys
import requests
import hashlib
from pathlib import Path
from tqdm import tqdm

def download_file(url: str, filepath: Path, expected_size: int = None):
    """Download file with progress bar."""
    print(f"Downloading {filepath.name}...")
    
    response = requests.get(url, stream=True)
    response.raise_for_status()
    
    total_size = int(response.headers.get('content-length', 0))
    if expected_size and total_size != expected_size:
        print(f"Warning: Expected size {expected_size}, got {total_size}")
    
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
    """Download MiniCPM-V-2.6 model files."""
    
    # Model cache directory
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    models_dir.mkdir(parents=True, exist_ok=True)
    
    print("🚀 Downloading MiniCPM-V-2.6 GGUF Model")
    print("=" * 50)
    print("This model is superior to BakLLaVA for:")
    print("- NSFW content analysis")
    print("- Vision understanding")
    print("- Uncensored responses")
    print("- Better reasoning")
    print()
    
    # Model files to download
    files_to_download = [
        {
            "name": "MiniCPM-V-2_6-Q4_K_M.gguf",
            "url": "https://huggingface.co/bartowski/MiniCPM-V-2_6-GGUF/resolve/main/MiniCPM-V-2_6-Q4_K_M.gguf",
            "size": 4.68 * 1024**3,  # 4.68GB
            "description": "Main model file (Q4_K_M quantization)"
        }
    ]
    
    # Check available space
    import shutil
    free_space = shutil.disk_usage(models_dir).free
    total_size = sum(f["size"] for f in files_to_download)
    
    print(f"📁 Download directory: {models_dir}")
    print(f"💾 Free space: {free_space / 1024**3:.1f} GB")
    print(f"📦 Total download size: {total_size / 1024**3:.1f} GB")
    
    if free_space < total_size * 1.1:  # 10% buffer
        print("❌ Insufficient disk space!")
        return False
    
    print()
    
    # Download files
    for file_info in files_to_download:
        filepath = models_dir / file_info["name"]
        
        if filepath.exists():
            print(f"⏭️  {file_info['name']} already exists, skipping...")
            continue
            
        try:
            download_file(file_info["url"], filepath, int(file_info["size"]))
        except Exception as e:
            print(f"❌ Failed to download {file_info['name']}: {e}")
            return False
    
    print()
    print("🎉 MiniCPM-V-2.6 download completed!")
    print()
    print("📋 Next steps:")
    print("1. Update model_config.json to use MiniCPM-V-2.6")
    print("2. Restart the backend")
    print("3. Test with NSFW content - should be much better!")
    print()
    print("🔧 Model files location:")
    for file_info in files_to_download:
        filepath = models_dir / file_info["name"]
        if filepath.exists():
            print(f"   ✅ {filepath}")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)