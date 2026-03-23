#!/usr/bin/env python3
"""Download uncensored vision models for PC Backend."""

import os
import sys
import json
import urllib.request
import hashlib
from pathlib import Path
from tqdm import tqdm

# Model download URLs
MODELS = {
    "dolphin-llava-7b": {
        "name": "Dolphin LLaVA 7B (Uncensored)",
        "url": "https://huggingface.co/mys/ggml_dolphin-llava-7b/resolve/main/ggml-model-q4_k.gguf",
        "filename": "dolphin-llava-7b.Q4_K_M.gguf",
        "size_gb": 4.1,
        "description": "Dolphin fine-tuned LLaVA - completely uncensored, great for adult content"
    },
    "llava-v1.6-mistral": {
        "name": "LLaVA v1.6 Mistral 7B",
        "url": "https://huggingface.co/cjpais/llava-1.6-mistral-7b-gguf/resolve/main/llava-v1.6-mistral-7b.Q4_K_M.gguf",
        "filename": "llava-v1.6-mistral-7b.Q4_K_M.gguf",
        "size_gb": 4.4,
        "description": "Mistral-based LLaVA - less filtered, better reasoning"
    },
    "bakllava": {
        "name": "BakLLaVA 1",
        "url": "https://huggingface.co/mys/ggml_bakllava-1/resolve/main/ggml-model-q4_k.gguf",
        "filename": "bakllava-1-q4_k_m.gguf",
        "size_gb": 4.0,
        "description": "Alternative LLaVA - good balance of quality and speed"
    },
    "mmproj": {
        "name": "Vision Projector (Required)",
        "url": "https://huggingface.co/mys/ggml_llava-v1.5-7b/resolve/main/mmproj-model-f16.gguf",
        "filename": "mmproj-model-f16.gguf",
        "size_gb": 0.6,
        "description": "Vision projector - required for all LLaVA models"
    }
}

# Default cache directory
CACHE_DIR = Path.home() / ".cache" / "pc-backend-models"


class DownloadProgressBar(tqdm):
    """Progress bar for downloads."""
    def update_to(self, b=1, bsize=1, tsize=None):
        if tsize is not None:
            self.total = tsize
        self.update(b * bsize - self.n)


def download_file(url: str, dest_path: Path, desc: str = "Downloading"):
    """Download a file with progress bar."""
    print(f"\n📥 {desc}")
    print(f"   URL: {url}")
    print(f"   Destination: {dest_path}")
    
    # Create directory if needed
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Check if file already exists
    if dest_path.exists():
        print(f"   ✅ File already exists, skipping download")
        return True
    
    try:
        with DownloadProgressBar(unit='B', unit_scale=True, miniters=1, desc=dest_path.name) as t:
            urllib.request.urlretrieve(url, dest_path, reporthook=t.update_to)
        print(f"   ✅ Download complete!")
        return True
    except Exception as e:
        print(f"   ❌ Download failed: {e}")
        return False


def list_available_models():
    """List all available models for download."""
    print("\n" + "="*60)
    print("🤖 Available Uncensored Vision Models")
    print("="*60)
    
    for key, model in MODELS.items():
        print(f"\n📦 {model['name']} ({key})")
        print(f"   Size: {model['size_gb']} GB")
        print(f"   Description: {model['description']}")
    
    print("\n" + "="*60)


def download_model(model_key: str, cache_dir: Path = CACHE_DIR) -> bool:
    """Download a specific model."""
    if model_key not in MODELS:
        print(f"❌ Unknown model: {model_key}")
        print(f"   Available models: {', '.join(MODELS.keys())}")
        return False
    
    model = MODELS[model_key]
    dest_path = cache_dir / model["filename"]
    
    return download_file(model["url"], dest_path, f"Downloading {model['name']}")


def download_recommended_setup(cache_dir: Path = CACHE_DIR):
    """Download recommended uncensored setup."""
    print("\n" + "="*60)
    print("🚀 Downloading Recommended Uncensored Setup")
    print("="*60)
    
    # Always need the projector
    print("\n1️⃣ Downloading Vision Projector (required)...")
    if not download_model("mmproj", cache_dir):
        print("❌ Failed to download projector")
        return False
    
    # Download dolphin-llava (most uncensored)
    print("\n2️⃣ Downloading Dolphin LLaVA (uncensored)...")
    if not download_model("dolphin-llava-7b", cache_dir):
        print("⚠️ Failed to download Dolphin LLaVA, trying alternative...")
        # Try bakllava as fallback
        if not download_model("bakllava", cache_dir):
            print("❌ Failed to download any model")
            return False
    
    print("\n" + "="*60)
    print("✅ Download Complete!")
    print("="*60)
    print(f"\nModels saved to: {cache_dir}")
    print("\nNext steps:")
    print("1. Update configs/model_config.json with the correct paths")
    print("2. Set 'active_profile' to 'dolphin-llava' or your preferred model")
    print("3. Restart the backend server")
    
    return True


def update_config(model_key: str, cache_dir: Path = CACHE_DIR):
    """Update model_config.json with downloaded model paths."""
    config_path = Path(__file__).parent.parent / "configs" / "model_config.json"
    
    if not config_path.exists():
        print(f"❌ Config file not found: {config_path}")
        return False
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        model = MODELS.get(model_key)
        if not model:
            print(f"❌ Unknown model: {model_key}")
            return False
        
        model_path = cache_dir / model["filename"]
        projector_path = cache_dir / MODELS["mmproj"]["filename"]
        
        # Update the appropriate profile
        profile_mapping = {
            "dolphin-llava-7b": "dolphin-llava",
            "bakllava": "bakllava-uncensored",
            "llava-v1.6-mistral": "llava-uncensored"
        }
        
        profile_name = profile_mapping.get(model_key, "llava-uncensored")
        
        if profile_name in config.get("model_profiles", {}):
            config["model_profiles"][profile_name]["model_path"] = str(model_path)
            config["model_profiles"][profile_name]["projector_path"] = str(projector_path)
            config["active_profile"] = profile_name
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        print(f"✅ Updated config with {model_key}")
        print(f"   Active profile: {profile_name}")
        return True
        
    except Exception as e:
        print(f"❌ Failed to update config: {e}")
        return False


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Download uncensored vision models")
    parser.add_argument("--list", action="store_true", help="List available models")
    parser.add_argument("--model", type=str, help="Download specific model (e.g., dolphin-llava-7b)")
    parser.add_argument("--recommended", action="store_true", help="Download recommended uncensored setup")
    parser.add_argument("--cache-dir", type=str, default=str(CACHE_DIR), help="Model cache directory")
    parser.add_argument("--update-config", action="store_true", help="Update config after download")
    
    args = parser.parse_args()
    cache_dir = Path(args.cache_dir)
    
    if args.list:
        list_available_models()
        return
    
    if args.recommended:
        success = download_recommended_setup(cache_dir)
        if success and args.update_config:
            update_config("dolphin-llava-7b", cache_dir)
        return
    
    if args.model:
        success = download_model(args.model, cache_dir)
        if success and args.update_config:
            update_config(args.model, cache_dir)
        return
    
    # Default: show help
    parser.print_help()
    print("\n" + "="*60)
    print("💡 Quick Start:")
    print("="*60)
    print("\n1. List available models:")
    print("   python download_uncensored_model.py --list")
    print("\n2. Download recommended uncensored setup:")
    print("   python download_uncensored_model.py --recommended --update-config")
    print("\n3. Download specific model:")
    print("   python download_uncensored_model.py --model dolphin-llava-7b --update-config")


if __name__ == "__main__":
    main()
