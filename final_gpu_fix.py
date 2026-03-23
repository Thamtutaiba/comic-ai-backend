#!/usr/bin/env python3
"""Final GPU fix - Check and reinstall llama-cpp-python with CUDA."""

import subprocess
import sys
import os
from pathlib import Path

def check_llama_cpp_cuda():
    """Check if llama-cpp-python has CUDA support."""
    print("🔍 Checking llama-cpp-python CUDA support...")
    
    try:
        import llama_cpp
        
        # Try to access CUDA-specific functions
        try:
            # This will fail if CUDA support is not compiled in
            result = subprocess.run([
                sys.executable, "-c", 
                "import llama_cpp; print('CUDA backend available' if hasattr(llama_cpp.llama_cpp, 'llama_backend_cuda_init') else 'CPU only')"
            ], capture_output=True, text=True)
            
            print(f"Result: {result.stdout.strip()}")
            
            if "CPU only" in result.stdout:
                print("❌ llama-cpp-python compiled WITHOUT CUDA support")
                return False
            else:
                print("✅ llama-cpp-python has CUDA support")
                return True
                
        except Exception as e:
            print(f"⚠️  Could not verify CUDA support: {e}")
            return False
            
    except ImportError:
        print("❌ llama-cpp-python not installed")
        return False

def reinstall_llama_cpp_cuda():
    """Reinstall llama-cpp-python with CUDA support."""
    print("🔄 Reinstalling llama-cpp-python with CUDA support...")
    
    commands = [
        # Uninstall current version
        [sys.executable, "-m", "pip", "uninstall", "llama-cpp-python", "-y"],
        
        # Install with CUDA support
        [sys.executable, "-m", "pip", "install", "llama-cpp-python", 
         "--force-reinstall", "--no-cache-dir", "--extra-index-url", 
         "https://abetlen.github.io/llama-cpp-python/whl/cu121"]
    ]
    
    for i, cmd in enumerate(commands, 1):
        print(f"Step {i}: {' '.join(cmd)}")
        try:
            result = subprocess.run(cmd, check=True, capture_output=True, text=True)
            print(f"✅ Step {i} completed")
        except subprocess.CalledProcessError as e:
            print(f"❌ Step {i} failed: {e}")
            print(f"Error output: {e.stderr}")
            return False
    
    return True

def test_gpu_after_reinstall():
    """Test GPU usage after reinstall."""
    print("🧪 Testing GPU after reinstall...")
    
    try:
        # Import the patched modules
        sys.path.insert(0, str(Path(__file__).parent))
        import memory_bypass_patch
        
        from app.hardware.fallback import BackendConfig, BackendType
        from app.ai.model_manager import ModelManager, ModelInfo, ModelType
        
        # Create GPU config
        gpu_config = BackendConfig(
            backend_type=BackendType.CUDA,
            device_id=0,
            quantization="Q4_K_M",
            max_context=1024,
            vision_enabled=True,
            batch_size=1,
        )
        
        # Test model loading
        model_path = Path.home() / ".cache" / "pc-backend-models" / "MiniCPM-V-2_6-Q4_K_M.gguf"
        
        if not model_path.exists():
            print("❌ Model not found")
            return False
        
        model_info = ModelInfo(
            name="GPU Test After Reinstall",
            model_type=ModelType.MINICPM_V,
            path=str(model_path),
            quantization="Q4_K_M",
            context_length=1024,
            vision_enabled=True,
        )
        
        model_manager = ModelManager()
        model_manager.set_backend_config(gpu_config)
        
        print("🔄 Testing model loading with reinstalled llama-cpp-python...")
        success = model_manager.load_model(model_info)
        
        if success:
            print("✅ Model loaded successfully!")
            
            # Quick generation test
            result = model_manager.generate_text("Test", max_tokens=3)
            if result:
                print(f"✅ Generation test: '{result.strip()}'")
            
            return True
        else:
            print("❌ Model loading failed")
            return False
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

def main():
    """Main function."""
    print("🎯 Final GPU Fix for AI Models")
    print("=" * 50)
    
    # Step 1: Check current CUDA support
    has_cuda = check_llama_cpp_cuda()
    print()
    
    if not has_cuda:
        print("🔧 CUDA support missing - reinstalling...")
        
        # Step 2: Reinstall with CUDA
        if reinstall_llama_cpp_cuda():
            print("✅ Reinstall completed")
            print()
            
            # Step 3: Test after reinstall
            if test_gpu_after_reinstall():
                print("🎉 SUCCESS! GPU is now working!")
            else:
                print("❌ GPU still not working after reinstall")
        else:
            print("❌ Reinstall failed")
    else:
        print("✅ CUDA support already available")
        print()
        
        # Test current setup
        if test_gpu_after_reinstall():
            print("🎉 GPU is working!")
        else:
            print("❌ GPU not working despite CUDA support")
    
    print()
    print("📋 FINAL STATUS")
    print("=" * 50)
    print("1. Restart your backend server after this")
    print("2. Check Task Manager GPU usage when processing")
    print("3. If still CPU-only, your GPU may not have enough VRAM")

if __name__ == "__main__":
    main()