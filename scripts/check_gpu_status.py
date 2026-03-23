#!/usr/bin/env python3
"""Script to check GPU status and llama-cpp-python CUDA support."""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def check_nvidia_smi():
    """Check nvidia-smi output."""
    print("\n" + "="*60)
    print("1. NVIDIA-SMI STATUS")
    print("="*60)
    
    import subprocess
    try:
        result = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print(result.stdout)
        else:
            print("❌ nvidia-smi failed:", result.stderr)
    except FileNotFoundError:
        print("❌ nvidia-smi not found - NVIDIA drivers may not be installed")
    except Exception as e:
        print(f"❌ Error: {e}")

def check_torch_cuda():
    """Check PyTorch CUDA support."""
    print("\n" + "="*60)
    print("2. PYTORCH CUDA STATUS")
    print("="*60)
    
    try:
        import torch
        print(f"PyTorch version: {torch.__version__}")
        print(f"CUDA available: {torch.cuda.is_available()}")
        
        if torch.cuda.is_available():
            print(f"CUDA version: {torch.version.cuda}")
            print(f"GPU count: {torch.cuda.device_count()}")
            
            for i in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(i)
                print(f"\nGPU {i}: {props.name}")
                print(f"  - Total memory: {props.total_memory / 1024**3:.2f} GB")
                print(f"  - Compute capability: {props.major}.{props.minor}")
                
                # Check current memory usage
                allocated = torch.cuda.memory_allocated(i) / 1024**3
                reserved = torch.cuda.memory_reserved(i) / 1024**3
                print(f"  - Memory allocated: {allocated:.2f} GB")
                print(f"  - Memory reserved: {reserved:.2f} GB")
        else:
            print("❌ CUDA not available in PyTorch")
            print("   This could mean:")
            print("   - PyTorch was installed without CUDA support")
            print("   - NVIDIA drivers are not properly installed")
            print("   - CUDA toolkit is not installed")
            
    except ImportError:
        print("❌ PyTorch not installed")
    except Exception as e:
        print(f"❌ Error: {e}")

def check_llama_cpp():
    """Check llama-cpp-python CUDA support."""
    print("\n" + "="*60)
    print("3. LLAMA-CPP-PYTHON STATUS")
    print("="*60)
    
    try:
        import llama_cpp
        print(f"llama-cpp-python version: {llama_cpp.__version__ if hasattr(llama_cpp, '__version__') else 'unknown'}")
        
        # Check if CUDA is supported
        # The way to check this is to look at the build info
        if hasattr(llama_cpp, 'llama_cpp'):
            print("llama_cpp module found")
        
        # Try to check CUDA support by looking at available backends
        # This is a bit hacky but works
        try:
            # Check if CUBLAS is available
            import ctypes
            try:
                # Try to load CUDA libraries
                ctypes.CDLL("cublas64_12.dll")
                print("✅ CUBLAS library found (CUDA 12)")
            except OSError:
                try:
                    ctypes.CDLL("cublas64_11.dll")
                    print("✅ CUBLAS library found (CUDA 11)")
                except OSError:
                    print("⚠️ CUBLAS library not found - llama-cpp may be CPU-only")
        except Exception as e:
            print(f"Could not check CUBLAS: {e}")
            
        # The real test - try to load a model with GPU layers
        print("\n📋 To verify GPU usage, check the model loading logs for:")
        print("   - 'offloading X layers to GPU'")
        print("   - 'CUDA' or 'cuBLAS' in the output")
        print("   - If you see 'CPU' only, the model is running on CPU")
        
    except ImportError:
        print("❌ llama-cpp-python not installed")
    except Exception as e:
        print(f"❌ Error: {e}")

def check_gputil():
    """Check GPUtil detection."""
    print("\n" + "="*60)
    print("4. GPUTIL DETECTION")
    print("="*60)
    
    try:
        import GPUtil
        gpus = GPUtil.getGPUs()
        
        if gpus:
            for gpu in gpus:
                print(f"\nGPU: {gpu.name}")
                print(f"  - ID: {gpu.id}")
                print(f"  - Memory Total: {gpu.memoryTotal} MB")
                print(f"  - Memory Free: {gpu.memoryFree} MB")
                print(f"  - Memory Used: {gpu.memoryUsed} MB")
                print(f"  - GPU Load: {gpu.load * 100:.1f}%")
                print(f"  - Temperature: {gpu.temperature}°C")
                print(f"  - Driver: {gpu.driver}")
        else:
            print("❌ No GPUs detected by GPUtil")
            
    except ImportError:
        print("❌ GPUtil not installed (pip install gputil)")
    except Exception as e:
        print(f"❌ Error: {e}")

def check_hardware_detection():
    """Check our hardware detection module."""
    print("\n" + "="*60)
    print("5. BACKEND HARDWARE DETECTION")
    print("="*60)
    
    try:
        from app.hardware.detection import detect_hardware_capabilities
        from app.hardware.fallback import get_hardware_manager
        
        caps = detect_hardware_capabilities()
        
        print(f"\nPlatform: {caps.platform}")
        print(f"CPU Cores: {caps.cpu_cores}")
        print(f"CPU Threads: {caps.cpu_threads}")
        print(f"RAM Total: {caps.ram_total} MB")
        print(f"RAM Available: {caps.ram_available} MB")
        print(f"Max VRAM Available: {caps.max_vram_available} MB")
        print(f"Can Run Vision Models: {caps.can_run_vision_models}")
        print(f"Recommended Quantization: {caps.recommended_quantization}")
        print(f"Recommended Backend: {caps.recommended_backend.value}")
        print(f"Supported Backends: {[b.value for b in caps.supported_backends]}")
        
        print(f"\nGPUs detected: {len(caps.gpus)}")
        for gpu in caps.gpus:
            print(f"\n  GPU {gpu.id}: {gpu.name}")
            print(f"    - Vendor: {gpu.vendor.value}")
            print(f"    - Memory Total: {gpu.memory_total} MB")
            print(f"    - Memory Free: {gpu.memory_free} MB")
            print(f"    - Utilization: {gpu.utilization}%")
            
        # Check fallback strategy
        hw_manager = get_hardware_manager()
        if hw_manager:
            primary = hw_manager.get_primary_backend()
            print(f"\n🎯 Primary Backend Selected: {primary.backend_type.value}")
            print(f"   - Quantization: {primary.quantization}")
            print(f"   - Max Context: {primary.max_context}")
            print(f"   - Vision Enabled: {primary.vision_enabled}")
            print(f"   - Device ID: {primary.device_id}")
            
            if primary.backend_type.value == "cuda":
                print("\n✅ CUDA backend is selected!")
                print("   Model should use GPU if llama-cpp-python has CUDA support")
            else:
                print(f"\n⚠️ {primary.backend_type.value.upper()} backend selected instead of CUDA")
                print("   Check if VRAM is sufficient (need >= 3.5GB free)")
                
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def print_recommendations():
    """Print recommendations based on findings."""
    print("\n" + "="*60)
    print("📋 RECOMMENDATIONS")
    print("="*60)
    
    print("""
If GPU shows 0% utilization while AI is running:

1. REINSTALL llama-cpp-python WITH CUDA SUPPORT:
   pip uninstall llama-cpp-python
   
   # For CUDA 12.x:
   pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121
   
   # For CUDA 11.x:
   pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu118

2. VERIFY CUDA TOOLKIT IS INSTALLED:
   - Download from: https://developer.nvidia.com/cuda-downloads
   - Make sure CUDA version matches your NVIDIA driver

3. CHECK ENVIRONMENT VARIABLES:
   - CUDA_PATH should point to CUDA installation
   - PATH should include CUDA bin directory

4. FOR RTX 3050 (4GB VRAM):
   - Should work with Q4_K_M quantization
   - Vision models may be limited due to VRAM
   - Consider using smaller context length (1024-2048)

5. RESTART THE BACKEND after reinstalling llama-cpp-python
""")

if __name__ == "__main__":
    print("🔍 GPU & CUDA STATUS CHECK")
    print("="*60)
    
    check_nvidia_smi()
    check_torch_cuda()
    check_llama_cpp()
    check_gputil()
    check_hardware_detection()
    print_recommendations()
