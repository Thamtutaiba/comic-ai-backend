#!/usr/bin/env python3
"""Download a small test model for development."""

import os
import requests
from pathlib import Path
from tqdm import tqdm

def download_file(url: str, filepath: Path) -> bool:
    """Download a file with progress bar."""
    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        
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
        return True
        
    except Exception as e:
        print(f"❌ Download failed: {e}")
        if filepath.exists():
            filepath.unlink()
        return False

def main():
    """Download test models."""
    print("🚀 Downloading test models for PC Backend AI System...")
    
    # Create models directory
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    models_dir.mkdir(parents=True, exist_ok=True)
    print(f"📁 Models directory: {models_dir}")
    
    # Small test models (GGUF format for llama-cpp-python)
    models = {
        "TinyLlama_v1.1-Q4_K_M.gguf": {
            "url": "https://huggingface.co/tensorblock/TinyLlama_v1.1-GGUF/resolve/main/TinyLlama_v1.1-Q4_K_M.gguf",
            "size_mb": 668,
            "description": "TinyLlama 1.1B (Q4_K_M) - Small test model"
        }
    }
    
    for filename, info in models.items():
        filepath = models_dir / filename
        
        if filepath.exists():
            print(f"✅ Already exists: {filename}")
            continue
            
        print(f"\n📥 Downloading {info['description']} ({info['size_mb']}MB)...")
        print(f"🔗 URL: {info['url']}")
        
        success = download_file(info['url'], filepath)
        
        if success:
            # Verify file size
            actual_size = filepath.stat().st_size / (1024 * 1024)
            print(f"📊 File size: {actual_size:.1f}MB")
        else:
            print(f"❌ Failed to download {filename}")
    
    print(f"\n🎉 Model download complete!")
    print(f"📁 Models location: {models_dir}")
    
    # List downloaded models
    print(f"\n📋 Available models:")
    for model_file in models_dir.glob("*.gguf"):
        size_mb = model_file.stat().st_size / (1024 * 1024)
        print(f"  - {model_file.name} ({size_mb:.1f}MB)")

if __name__ == "__main__":
    main()