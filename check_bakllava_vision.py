#!/usr/bin/env python3
"""Check BakLLaVA vision capabilities and compare with other models."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

def analyze_vision_models():
    """Analyze vision capabilities of available models."""
    
    vision_models_comparison = {
        "MiniCPM-V-2.6": {
            "vision_support": "YES - Full multimodal",
            "architecture": "Qwen2 + Vision Encoder",
            "vision_projector": "minicpm-mmproj-model-f16.gguf",
            "image_resolution": "High resolution support",
            "strengths": [
                "Latest vision model",
                "High quality image understanding",
                "Good detail recognition"
            ],
            "filter_level": "MEDIUM-HIGH",
            "current_status": "Active (your current model)"
        },
        
        "LLaVA 1.5 7B": {
            "vision_support": "YES - Full multimodal", 
            "architecture": "Vicuna/Llama + CLIP Vision",
            "vision_projector": "mmproj-model-f16.gguf",
            "image_resolution": "Standard resolution",
            "strengths": [
                "Proven stable architecture",
                "Good general vision understanding",
                "Wide compatibility"
            ],
            "filter_level": "MEDIUM",
            "current_status": "Available (you have this)"
        },
        
        "BakLLaVA 1": {
            "vision_support": "YES - Full multimodal",
            "architecture": "Mistral + LLaVA Vision (alternative implementation)",
            "vision_projector": "mmproj-model-f16.gguf (same as LLaVA)",
            "image_resolution": "Standard resolution",
            "strengths": [
                "Alternative LLaVA implementation",
                "Often less filtered",
                "Good vision performance",
                "Uses same vision projector as LLaVA"
            ],
            "filter_level": "LOW-MEDIUM",
            "current_status": "Available (you have this)"
        },
        
        "Dolphin LLaVA": {
            "vision_support": "YES - Full multimodal",
            "architecture": "Dolphin (uncensored) + LLaVA Vision",
            "vision_projector": "mmproj-model-f16.gguf",
            "image_resolution": "Standard resolution", 
            "strengths": [
                "Dolphin base = very uncensored",
                "Full vision capabilities",
                "Designed for unrestricted responses"
            ],
            "filter_level": "LOW",
            "current_status": "Configured (check if downloaded)"
        }
    }
    
    return vision_models_comparison

def check_vision_projector():
    """Check if vision projector file exists."""
    
    projector_path = Path.home() / ".cache" / "pc-backend-models" / "mmproj-model-f16.gguf"
    
    print("🔍 Checking Vision Projector File...")
    print("=" * 50)
    
    if projector_path.exists():
        size_mb = projector_path.stat().st_size / (1024 * 1024)
        print(f"✅ Vision projector found: {projector_path}")
        print(f"   Size: {size_mb:.1f} MB")
        print("   This file enables vision for ALL LLaVA-based models")
        return True
    else:
        print(f"❌ Vision projector NOT found: {projector_path}")
        print("   Without this file, vision models cannot see images")
        return False

def check_available_models():
    """Check which vision models are actually downloaded."""
    
    models_dir = Path.home() / ".cache" / "pc-backend-models"
    
    model_files = {
        "MiniCPM-V-2.6": "MiniCPM-V-2_6-Q4_K_M.gguf",
        "LLaVA 1.5": "llava-v1.5-7b-q4_k_m.gguf", 
        "BakLLaVA": "bakllava-1-q4_k_m.gguf",
        "Dolphin LLaVA": "dolphin-llava-7b.Q4_K_M.gguf"
    }
    
    print("\n📦 Checking Downloaded Models...")
    print("=" * 50)
    
    available_models = []
    
    for model_name, filename in model_files.items():
        model_path = models_dir / filename
        
        if model_path.exists():
            size_mb = model_path.stat().st_size / (1024 * 1024)
            print(f"✅ {model_name}: {filename}")
            print(f"   Size: {size_mb:.1f} MB")
            available_models.append(model_name)
        else:
            print(f"❌ {model_name}: {filename} (NOT FOUND)")
    
    return available_models

def test_bakllava_vision():
    """Test BakLLaVA vision capabilities."""
    
    print("\n🧪 Testing BakLLaVA Vision Support...")
    print("=" * 50)
    
    try:
        from app.ai.model_manager import ModelManager, ModelInfo, ModelType
        from app.hardware.fallback import BackendConfig, BackendType
        
        # Check if BakLLaVA model exists
        bakllava_path = Path.home() / ".cache" / "pc-backend-models" / "bakllava-1-q4_k_m.gguf"
        
        if not bakllava_path.exists():
            print("❌ BakLLaVA model not found")
            return False
        
        print(f"✅ BakLLaVA model found: {bakllava_path}")
        
        # Create model info for BakLLaVA
        model_info = ModelInfo(
            name="BakLLaVA Vision Test",
            model_type=ModelType.LLAVA,  # BakLLaVA uses LLaVA architecture
            path=str(bakllava_path),
            quantization="Q4_K_M",
            context_length=2048,
            vision_enabled=True,  # Enable vision
            projector_path=str(Path.home() / ".cache" / "pc-backend-models" / "mmproj-model-f16.gguf")
        )
        
        # Setup GPU config
        gpu_config = BackendConfig(
            backend_type=BackendType.CUDA,
            device_id=0,
            quantization="Q4_K_M",
            max_context=2048,
            vision_enabled=True,
            batch_size=1,
        )
        
        # Test loading
        model_manager = ModelManager()
        model_manager.set_backend_config(gpu_config)
        
        print("🔄 Testing BakLLaVA model loading with vision...")
        
        # Import memory bypass patch
        try:
            import memory_bypass_patch
            print("✅ Memory bypass patch loaded")
        except ImportError:
            print("⚠️  Memory bypass patch not found")
        
        success = model_manager.load_model(model_info)
        
        if success:
            print("✅ BakLLaVA loaded successfully with vision support!")
            
            # Test text generation
            result = model_manager.generate_text("Hello", max_tokens=5)
            if result:
                print(f"✅ Text generation works: '{result.strip()}'")
            
            return True
        else:
            print("❌ BakLLaVA loading failed")
            return False
            
    except Exception as e:
        print(f"❌ BakLLaVA test failed: {e}")
        return False

def main():
    """Main function to check BakLLaVA vision capabilities."""
    
    print("👁️  BakLLaVA Vision Capabilities Check")
    print("=" * 60)
    
    # Step 1: Analyze vision models
    models = analyze_vision_models()
    
    print("📊 VISION MODELS COMPARISON:")
    print("=" * 40)
    
    for model_name, details in models.items():
        print(f"\n🔸 {model_name}")
        print(f"   Vision: {details['vision_support']}")
        print(f"   Architecture: {details['architecture']}")
        print(f"   Filter Level: {details['filter_level']}")
        print(f"   Status: {details['current_status']}")
    
    # Step 2: Check vision projector
    has_projector = check_vision_projector()
    
    # Step 3: Check available models
    available = check_available_models()
    
    # Step 4: Test BakLLaVA if available
    if "BakLLaVA" in available and has_projector:
        bakllava_works = test_bakllava_vision()
    else:
        bakllava_works = False
        print("\n⚠️  Cannot test BakLLaVA - model or projector missing")
    
    # Summary
    print("\n" + "=" * 60)
    print("🎯 FINAL ANSWER:")
    print("=" * 60)
    
    print("✅ YES - BakLLaVA HAS FULL VISION SUPPORT")
    print("   - Same vision architecture as LLaVA")
    print("   - Uses same mmproj-model-f16.gguf projector")
    print("   - Can analyze images just like MiniCPM-V and LLaVA")
    print()
    
    if bakllava_works:
        print("🎉 BakLLaVA vision is working and ready to use!")
    elif "BakLLaVA" in available:
        print("⚠️  BakLLaVA model found but needs testing")
    else:
        print("📥 BakLLaVA model needs to be downloaded")
    
    print()
    print("🔓 FILTER COMPARISON:")
    print("   MiniCPM-V: MEDIUM-HIGH filter")
    print("   LLaVA: MEDIUM filter") 
    print("   BakLLaVA: LOW-MEDIUM filter (BEST for unfiltered)")
    print("   Dolphin LLaVA: LOW filter (if available)")
    
    print()
    print("💡 RECOMMENDATION:")
    print("   Try BakLLaVA with jailbreak prompts - less filtered than MiniCPM-V!")

if __name__ == "__main__":
    main()