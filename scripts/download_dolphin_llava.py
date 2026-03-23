#!/usr/bin/env python3
"""Download Dolphin-LLaVA model for uncensored vision analysis."""

import requests
import os
from pathlib import Path
from tqdm import tqdm

def download_file(url: str, filename: str, target_dir: Path) -> bool:
    """Download a file with progress bar."""
    target_path = target_dir / filename
    
    if target_path.exists():
        print(f"✅ {filename} already exists")
        return True
    
    print(f"📥 Downloading {filename}...")
    
    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        
        with open(target_path, 'wb') as f:
            with tqdm(total=total_size, unit='B', unit_scale=True, desc=filename) as pbar:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        pbar.update(len(chunk))
        
        print(f"✅ Downloaded {filename}")
        return True
        
    except Exception as e:
        print(f"❌ Failed to download {filename}: {e}")
        if target_path.exists():
            target_path.unlink()
        return False

def main():
    """Download Dolphin-LLaVA model."""
    # Model cache directory
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    models_dir.mkdir(parents=True, exist_ok=True)
    
    print("🐬 Downloading Dolphin-LLaVA-7B (Uncensored Vision Model)")
    print(f"📁 Target directory: {models_dir}")
    
    # Dolphin-LLaVA model URLs
    downloads = [
        {
            "url": "https://huggingface.co/TheBloke/dolphin-llava-7b-v0-GGUF/resolve/main/dolphin-llava-7b-v0.Q4_K_M.gguf",
            "filename": "dolphin-llava-7b-v0.Q4_K_M.gguf",
            "description": "Dolphin-LLaVA 7B Q4_K_M (~4.1GB)"
        }
    ]
    
    # We'll reuse the existing projector from BakLLaVA
    projector_path = models_dir / "mmproj-model-f16.gguf"
    if not projector_path.exists():
        downloads.append({
            "url": "https://huggingface.co/mys/ggml_bakllava-1/resolve/main/mmproj-model-f16.gguf",
            "filename": "mmproj-model-f16.gguf", 
            "description": "Vision projector (~595MB)"
        })
    
    success_count = 0
    for download in downloads:
        if download_file(download["url"], download["filename"], models_dir):
            success_count += 1
    
    if success_count == len(downloads):
        print("\n🎉 Dolphin-LLaVA download completed successfully!")
        print("\n📋 Next steps:")
        print("1. Update model_config.json to use dolphin-llava profile")
        print("2. Restart backend")
        print("3. Test with NSFW content")
        
        # Show file sizes
        print("\n📊 Downloaded files:")
        for download in downloads:
            file_path = models_dir / download["filename"]
            if file_path.exists():
                size_mb = file_path.stat().st_size / (1024 * 1024)
                print(f"  • {download['filename']}: {size_mb:.1f}MB")
    else:
        print(f"\n❌ Download failed. {success_count}/{len(downloads)} files downloaded.")

if __name__ == "__main__":
    main()