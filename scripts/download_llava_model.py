#!/usr/bin/env python3
"""Download LLaVA model for vision analysis."""

import os
import requests
from pathlib import Path
from tqdm import tqdm
import hashlib

def download_file_with_progress(url: str, filepath: Path, expected_size: int = None):
    """Download file with progress bar."""
    print(f"📥 Downloading {filepath.name}...")
    print(f"🔗 URL: {url}")
    
    response = requests.get(url, stream=True)
    response.raise_for_status()
    
    total_size = int(response.headers.get('content-length', 0))
    if expected_size and total_size != expected_size:
        print(f"⚠️  Warning: Expected {expected_size} bytes, got {total_size} bytes")
    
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
    print(f"📊 Size: {filepath.stat().st_size / (1024*1024):.1f} MB")

def verify_file_integrity(filepath: Path, expected_hash: str = None):
    """Verify file integrity with SHA256."""
    if not expected_hash:
        return True
        
    print(f"🔍 Verifying {filepath.name}...")
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256_hash.update(chunk)
    
    actual_hash = sha256_hash.hexdigest()
    if actual_hash == expected_hash:
        print(f"✅ File integrity verified")
        return True
    else:
        print(f"❌ Hash mismatch!")
        print(f"   Expected: {expected_hash}")
        print(f"   Actual:   {actual_hash}")
        return False

def download_llava_model():
    """Download LLaVA model for vision analysis."""
    print("🎯 Downloading LLaVA Model for Vision Analysis")
    print("=" * 60)
    
    # Model directory
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    models_dir.mkdir(parents=True, exist_ok=True)
    
    # LLaVA 1.5 7B Q4_K_M (good balance of size/quality)
    model_info = {
        "name": "LLaVA 1.5 7B Q4_K_M",
        "filename": "llava-v1.5-7b-q4_k_m.gguf",
        "url": "https://huggingface.co/mys/ggml_llava-v1.5-7b/resolve/main/ggml-model-q4_k.gguf",
        "size_mb": 4080,  # ~4GB
        "description": "LLaVA 1.5 7B model quantized to Q4_K_M for vision analysis"
    }
    
    model_file = models_dir / model_info["filename"]
    
    # Check if already downloaded
    if model_file.exists():
        current_size = model_file.stat().st_size / (1024*1024)
        expected_size = model_info["size_mb"]
        
        if abs(current_size - expected_size) < 100:  # Within 100MB tolerance
            print(f"✅ {model_info['name']} already downloaded")
            print(f"📁 Location: {model_file}")
            print(f"📊 Size: {current_size:.1f} MB")
            return str(model_file)
        else:
            print(f"⚠️  Existing file size mismatch, re-downloading...")
            model_file.unlink()
    
    # Download model
    try:
        download_file_with_progress(
            model_info["url"], 
            model_file, 
            model_info["size_mb"] * 1024 * 1024
        )
        
        print(f"\n🎉 LLaVA Model Downloaded Successfully!")
        print(f"📁 Location: {model_file}")
        print(f"🔧 Model: {model_info['name']}")
        print(f"📝 Description: {model_info['description']}")
        
        return str(model_file)
        
    except Exception as e:
        print(f"❌ Download failed: {e}")
        if model_file.exists():
            model_file.unlink()
        return None

def download_clip_model():
    """Download CLIP model for vision preprocessing."""
    print("\n🎯 Downloading CLIP Model for Vision Preprocessing")
    print("=" * 60)
    
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    
    # CLIP ViT-L/14 model - using correct URL
    clip_info = {
        "name": "CLIP ViT-L/14",
        "filename": "mmproj-model-f16.gguf", 
        "url": "https://huggingface.co/mys/ggml_llava-v1.5-7b/resolve/main/mmproj-model-f16.gguf",
        "size_mb": 600,  # ~600MB
        "description": "CLIP vision encoder for LLaVA image preprocessing"
    }
    
    clip_file = models_dir / clip_info["filename"]
    
    if clip_file.exists():
        current_size = clip_file.stat().st_size / (1024*1024)
        if abs(current_size - clip_info["size_mb"]) < 50:
            print(f"✅ {clip_info['name']} already downloaded")
            return str(clip_file)
    
    try:
        download_file_with_progress(
            clip_info["url"],
            clip_file,
            clip_info["size_mb"] * 1024 * 1024
        )
        
        print(f"✅ CLIP Model Downloaded Successfully!")
        return str(clip_file)
        
    except Exception as e:
        print(f"❌ CLIP download failed: {e}")
        return None

def main():
    """Download all required models."""
    print("🤖 AI Vision Model Downloader")
    print("=" * 50)
    print("📋 This will download:")
    print("   • LLaVA 1.5 7B Q4_K_M (~4GB) - Main vision model")
    print("   • CLIP Projector (~600MB) - Vision encoder")
    print("   • Total: ~4.6GB")
    print()
    
    # Check available space
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    try:
        import shutil
        free_space = shutil.disk_usage(models_dir.parent).free / (1024**3)
        print(f"💾 Available space: {free_space:.1f} GB")
        
        if free_space < 5:
            print("⚠️  Warning: Low disk space. Need at least 5GB free.")
            response = input("Continue anyway? (y/N): ")
            if response.lower() != 'y':
                return
    except:
        pass
    
    # Download models
    llava_path = download_llava_model()
    clip_path = download_clip_model()
    
    # Summary
    print(f"\n📊 Download Summary:")
    print(f"✅ LLaVA Model: {'✓' if llava_path else '✗'}")
    print(f"✅ CLIP Model: {'✓' if clip_path else '✗'}")
    
    if llava_path and clip_path:
        print(f"\n🎉 All models downloaded successfully!")
        print(f"📁 Models directory: {models_dir}")
        print(f"🚀 Ready for vision analysis!")
        
        # Create model config
        config = {
            "llava_model": llava_path,
            "clip_model": clip_path,
            "vision_enabled": True,
            "uncensored": True
        }
        
        config_file = models_dir / "vision_config.json"
        import json
        with open(config_file, 'w') as f:
            json.dump(config, f, indent=2)
        
        print(f"⚙️  Config saved: {config_file}")
    else:
        print(f"\n❌ Some downloads failed. Please retry.")

if __name__ == "__main__":
    main()