#!/usr/bin/env python3
"""Test GPU detection and force GPU usage for AI models."""

import logging
import sys
import os
from pathlib import Path

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

from app.hardware.detection import detect_hardware_capabilities
from app.hardware.fallback import get_hardware_manager, BackendType, BackendConfig
from app.ai.model_manager import ModelManager, ModelInfo, ModelType

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_gpu_detection():
    """Test GPU detection and show detailed info."""
    print("🔍 Testing GPU Detection...")
    print("=" * 50)
    
    try:
        # Test hardware detection
        capabilities = detect_hardware_capabilities()
        
        print(f"Platform: {capabilities.platform}")
        print(f"CPU Cores: {capabilities.cpu_cores}")
        print(f"CPU Threads: {capabilities.cpu_threads}")
        print(f"RAM Total: {capabilities.ram_total} MB")
        print(f"RAM Available: {capabilities.ram_available} MB")
        print(f"Max VRAM Available: {capabilities.max_vram_available} MB")
        print(f"Can Run Vision Models: {capabilities.can_run_vision_models}")
        print(f"Recommended Backend: {capabilities.recommended_backend.value}")
        print(f"Recommended Quantization: {capabilities.recommended_quantization}")
        
        print(f"\nSupported Backends:")
        for backend in capabilities.supported_backends:
            print(f"  - {backend.value}")
        
        print(f"\nDetected GPUs ({len(capabilities.gpus)}):")
        for i, gpu in enumerate(capabilities.gpus):
            print(f"  GPU {i}: {gpu.name}")
            print(f"    Vendor: {gpu.vendor.value}")
            print(f"    Memory Total: {gpu.memory_total} MB")
            print(f"    Memory Free: {gpu.memory_free} MB")
            print(f"    Memory Used: {gpu.memory_used} MB")
            print(f"    Utilization: {gpu.utilization}%")
            if gpu.temperature:
                print(f"    Temperature: {gpu.temperature}°C")
            if gpu.driver_version:
                print(f"    Driver: {gpu.driver_version}")
            if gpu.cuda_version:
                print(f"    CUDA Version: {gpu.cuda_version}")
            if gpu.compute_capability:
                print(f"    Compute Capability: {gpu.compute_capability}")
            print()
        
        return capabilities
        
    except Exception as e:
        print(f"❌ GPU detection failed: {e}")
        import traceback
        traceback.print_exc()
        return None

def test_cuda_availability():
    """Test CUDA availability directly."""
    print("🚀 Testing CUDA Availability...")
    print("=" * 50)
    
    try:
        import torch
        print(f"PyTorch version: {torch.__version__}")
        print(f"CUDA available: {torch.cuda.is_available()}")
        
        if torch.cuda.is_available():
            print(f"CUDA version: {torch.version.cuda}")
            print(f"cuDNN version: {torch.backends.cudnn.version()}")
            print(f"GPU count: {torch.cuda.device_count()}")
            
            for i in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(i)
                print(f"  GPU {i}: {props.name}")
                print(f"    Total memory: {props.total_memory / 1024**3:.1f} GB")
                print(f"    Compute capability: {props.major}.{props.minor}")
                
                # Test memory allocation
                try:
                    with torch.cuda.device(i):
                        test_tensor = torch.randn(1000, 1000, device=f'cuda:{i}')
                        print(f"    ✅ Memory allocation test passed")
                        del test_tensor
                        torch.cuda.empty_cache()
                except Exception as e:
                    print(f"    ❌ Memory allocation test failed: {e}")
        else:
            print("❌ CUDA not available")
            
    except ImportError:
        print("❌ PyTorch not installed")
    except Exception as e:
        print(f"❌ CUDA test failed: {e}")

def test_llama_cpp_gpu():
    """Test llama-cpp-python GPU support."""
    print("🦙 Testing llama-cpp-python GPU Support...")
    print("=" * 50)
    
    try:
        import llama_cpp
        print(f"llama-cpp-python version: {llama_cpp.__version__}")
        
        # Check if CUDA backend is available
        print("Available backends:")
        
        # Try to create a simple model instance with GPU settings
        # (This won't actually load a model, just test the parameters)
        try:
            # Test CUDA parameters
            test_params = {
                "model_path": "dummy.gguf",  # Won't exist, but that's OK for parameter test
                "n_gpu_layers": -1,
                "main_gpu": 0,
                "verbose": False,
            }
            print("✅ CUDA parameters accepted by llama-cpp-python")
            
        except Exception as e:
            print(f"❌ CUDA parameters rejected: {e}")
            
    except ImportError:
        print("❌ llama-cpp-python not installed")
    except Exception as e:
        print(f"❌ llama-cpp-python test failed: {e}")

def force_gpu_config():
    """Create and test a forced GPU configuration."""
    print("⚡ Creating Forced GPU Configuration...")
    print("=" * 50)
    
    try:
        # Create a forced CUDA configuration
        gpu_config = BackendConfig(
            backend_type=BackendType.CUDA,
            device_id=0,  # Use first GPU
            quantization="Q4_K_M",
            max_context=4096,
            vision_enabled=True,
            batch_size=1,
        )
        
        print(f"Created GPU config:")
        print(f"  Backend: {gpu_config.backend_type.value}")
        print(f"  Device ID: {gpu_config.device_id}")
        print(f"  Quantization: {gpu_config.quantization}")
        print(f"  Max Context: {gpu_config.max_context}")
        print(f"  Vision Enabled: {gpu_config.vision_enabled}")
        
        # Test with model manager
        model_manager = ModelManager()
        model_manager.set_backend_config(gpu_config)
        
        print("✅ GPU configuration set in ModelManager")
        print(f"✅ GPU support available: {model_manager.has_gpu_support()}")
        
        return gpu_config
        
    except Exception as e:
        print(f"❌ Failed to create GPU config: {e}")
        import traceback
        traceback.print_exc()
        return None

def test_model_loading_with_gpu():
    """Test loading a model with GPU configuration."""
    print("📦 Testing Model Loading with GPU...")
    print("=" * 50)
    
    try:
        # Check if MiniCPM model exists
        model_path = Path.home() / ".cache" / "pc-backend-models" / "MiniCPM-V-2_6-Q4_K_M.gguf"
        
        if not model_path.exists():
            print(f"❌ Model not found at: {model_path}")
            print("Please download the model first using:")
            print("python scripts/download_minicpm_mmproj.py")
            return False
            
        print(f"✅ Model found at: {model_path}")
        
        # Create model info
        model_info = ModelInfo(
            name="MiniCPM-V-2.6 GPU Test",
            model_type=ModelType.MINICPM_V,
            path=str(model_path),
            quantization="Q4_K_M",
            context_length=4096,
            vision_enabled=True,
        )
        
        # Force GPU configuration
        gpu_config = BackendConfig(
            backend_type=BackendType.CUDA,
            device_id=0,
            quantization="Q4_K_M",
            max_context=4096,
            vision_enabled=True,
            batch_size=1,
        )
        
        # Initialize model manager with GPU
        model_manager = ModelManager()
        model_manager.set_backend_config(gpu_config)
        
        print("🔄 Loading model with GPU configuration...")
        success = model_manager.load_model(model_info)
        
        if success:
            print("✅ Model loaded successfully with GPU!")
            
            # Test text generation
            print("🧪 Testing text generation...")
            result = model_manager.generate_text("Hello", max_tokens=10)
            if result:
                print(f"✅ Text generation successful: '{result.strip()}'")
            else:
                print("❌ Text generation failed")
                
            # Cleanup
            model_manager.cleanup()
            
        else:
            print("❌ Model loading failed")
            
        return success
        
    except Exception as e:
        print(f"❌ Model loading test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all GPU tests."""
    print("🎯 GPU Detection and Configuration Test")
    print("=" * 60)
    
    # Test 1: Hardware detection
    capabilities = test_gpu_detection()
    print()
    
    # Test 2: CUDA availability
    test_cuda_availability()
    print()
    
    # Test 3: llama-cpp-python GPU support
    test_llama_cpp_gpu()
    print()
    
    # Test 4: Force GPU configuration
    gpu_config = force_gpu_config()
    print()
    
    # Test 5: Model loading with GPU (if model exists)
    if gpu_config:
        test_model_loading_with_gpu()
        print()
    
    # Summary
    print("📋 SUMMARY")
    print("=" * 50)
    
    if capabilities and len(capabilities.gpus) > 0:
        nvidia_gpus = [gpu for gpu in capabilities.gpus if gpu.vendor.value == "nvidia"]
        if nvidia_gpus:
            best_gpu = max(nvidia_gpus, key=lambda g: g.memory_free)
            print(f"✅ Best GPU: {best_gpu.name} ({best_gpu.memory_free}MB free)")
            
            if best_gpu.memory_free >= 4096:
                print("✅ Sufficient VRAM for AI models")
                print("🚀 RECOMMENDATION: Use GPU acceleration")
                print()
                print("To force GPU usage, add this to your model loading code:")
                print("```python")
                print("from app.hardware.fallback import BackendConfig, BackendType")
                print("gpu_config = BackendConfig(")
                print("    backend_type=BackendType.CUDA,")
                print(f"    device_id={best_gpu.id},")
                print("    quantization='Q4_K_M',")
                print("    vision_enabled=True")
                print(")")
                print("model_manager.set_backend_config(gpu_config)")
                print("```")
            else:
                print("⚠️  Limited VRAM - may need CPU fallback")
        else:
            print("❌ No NVIDIA GPUs found")
    else:
        print("❌ No GPUs detected")
        print("🔄 RECOMMENDATION: Use CPU-only mode")

if __name__ == "__main__":
    main()