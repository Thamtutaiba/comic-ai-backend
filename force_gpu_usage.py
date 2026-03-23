#!/usr/bin/env python3
"""Force GPU usage with optimized settings for RTX 3050."""

import logging
import sys
import os
from pathlib import Path

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

from app.hardware.fallback import BackendConfig, BackendType
from app.ai.model_manager import ModelManager, ModelInfo, ModelType

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def create_optimized_gpu_config():
    """Create optimized GPU configuration for RTX 3050."""
    return BackendConfig(
        backend_type=BackendType.CUDA,
        device_id=0,
        quantization="Q4_K_M",  # Most memory efficient
        max_context=2048,       # Reduced context to save memory
        vision_enabled=True,
        batch_size=1,           # Single batch to minimize memory
    )

def create_hybrid_config():
    """Create hybrid CPU+GPU configuration."""
    return BackendConfig(
        backend_type=BackendType.CUDA,
        device_id=0,
        quantization="Q4_K_M",
        max_context=1024,       # Even smaller context
        vision_enabled=True,
        batch_size=1,
    )

def patch_model_manager_for_gpu():
    """Patch the model manager to force GPU usage with memory optimization."""
    
    # Create a patched version that forces GPU with optimized settings
    def create_patched_load_model_instance(original_method):
        def patched_load_model_instance(self, model_info):
            try:
                import llama_cpp
                
                # Force GPU parameters with memory optimization
                model_params = {
                    "model_path": model_info.path,
                    "n_ctx": min(model_info.context_length, 2048),  # Limit context
                    "verbose": True,  # Enable verbose for debugging
                    "logits_all": False,
                    
                    # GPU-specific optimizations
                    "n_gpu_layers": -1,      # Use all GPU layers
                    "main_gpu": 0,           # Use first GPU
                    "n_batch": 512,          # Smaller batch size
                    "n_threads": 1,          # Minimal CPU threads when using GPU
                    "use_mmap": True,        # Use memory mapping
                    "use_mlock": False,      # Don't lock memory
                    "low_vram": True,        # Enable low VRAM mode if available
                }
                
                self.logger.info(f"Loading model with GPU-optimized params: {model_params}")
                
                # Handle vision models
                if model_info.model_type == ModelType.MINICPM_V and model_info.vision_enabled:
                    try:
                        from llama_cpp.llama_chat_format import MiniCPMv26ChatHandler
                        
                        # Find mmproj file
                        mmproj_path = self._find_minicpm_mmproj()
                        
                        if mmproj_path:
                            self.logger.info(f"Creating MiniCPM-V chat handler with mmproj: {mmproj_path}")
                            chat_handler = MiniCPMv26ChatHandler(
                                clip_model_path=str(mmproj_path),
                                verbose=True
                            )
                            model_params["chat_handler"] = chat_handler
                        else:
                            self.logger.warning("MiniCPM-V mmproj not found, loading without vision")
                            
                    except Exception as e:
                        self.logger.error(f"MiniCPM-V chat handler failed: {e}")
                
                # Load the model
                model = llama_cpp.Llama(**model_params)
                self.logger.info("Model loaded successfully with GPU optimization")
                return model
                
            except Exception as e:
                self.logger.error(f"GPU model loading failed: {e}")
                return None
        
        return patched_load_model_instance
    
    # Apply the patch
    original_method = ModelManager._load_model_instance
    ModelManager._load_model_instance = create_patched_load_model_instance(original_method)
    
    print("✅ ModelManager patched for GPU optimization")

def test_gpu_model_loading():
    """Test loading model with GPU optimization."""
    print("🚀 Testing GPU Model Loading with Optimization...")
    print("=" * 60)
    
    try:
        # Patch the model manager first
        patch_model_manager_for_gpu()
        
        # Check if model exists
        model_path = Path.home() / ".cache" / "pc-backend-models" / "MiniCPM-V-2_6-Q4_K_M.gguf"
        
        if not model_path.exists():
            print(f"❌ Model not found at: {model_path}")
            return False
        
        print(f"✅ Model found: {model_path}")
        
        # Create optimized model info
        model_info = ModelInfo(
            name="MiniCPM-V-2.6 GPU Optimized",
            model_type=ModelType.MINICPM_V,
            path=str(model_path),
            quantization="Q4_K_M",
            context_length=2048,  # Reduced context
            vision_enabled=True,
            parameter_count=2600000000,  # 2.6B parameters
        )
        
        # Create optimized GPU config
        gpu_config = create_optimized_gpu_config()
        
        # Initialize model manager
        model_manager = ModelManager()
        model_manager.set_backend_config(gpu_config)
        
        print("🔄 Loading model with GPU optimization...")
        success = model_manager.load_model(model_info)
        
        if success:
            print("✅ Model loaded successfully with GPU!")
            
            # Test text generation
            print("🧪 Testing text generation...")
            result = model_manager.generate_text("Hello", max_tokens=10, temperature=0.7)
            if result:
                print(f"✅ Text generation: '{result.strip()}'")
            else:
                print("❌ Text generation failed")
            
            # Test memory usage
            memory_info = model_manager.get_memory_usage()
            print(f"📊 Memory usage: {memory_info}")
            
            return True
            
        else:
            print("❌ Model loading failed even with optimization")
            return False
            
    except Exception as e:
        print(f"❌ GPU test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def create_gpu_startup_script():
    """Create a startup script that forces GPU usage."""
    
    script_content = '''#!/usr/bin/env python3
"""Startup script that forces GPU usage for AI models."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.hardware.fallback import BackendConfig, BackendType
from app.ai.job_processor import get_ai_job_processor

def force_gpu_initialization():
    """Force GPU initialization for the AI job processor."""
    
    # Create optimized GPU configuration
    gpu_config = BackendConfig(
        backend_type=BackendType.CUDA,
        device_id=0,
        quantization="Q4_K_M",
        max_context=2048,
        vision_enabled=True,
        batch_size=1,
    )
    
    # Get the AI processor and force GPU config
    processor = get_ai_job_processor()
    processor.model_manager.set_backend_config(gpu_config)
    
    print("✅ GPU configuration forced for AI processor")
    return processor

if __name__ == "__main__":
    processor = force_gpu_initialization()
    
    # Initialize the processor
    if processor.initialize():
        print("✅ AI processor initialized with GPU")
    else:
        print("❌ AI processor initialization failed")
'''
    
    script_path = Path("pc-backend/force_gpu_startup.py")
    with open(script_path, 'w', encoding='utf-8') as f:
        f.write(script_content)
    
    print(f"✅ GPU startup script created: {script_path}")

def patch_job_processor():
    """Patch the job processor to always use GPU."""
    
    job_processor_path = Path("pc-backend/app/ai/job_processor.py")
    
    # Read the current file
    with open(job_processor_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check if already patched
    if "# GPU FORCE PATCH" in content:
        print("✅ Job processor already patched for GPU")
        return
    
    # Find the initialize method and patch it
    patch_code = '''
        # GPU FORCE PATCH - Force GPU usage
        if self.hardware_manager:
            # Create optimized GPU configuration for RTX 3050
            from app.hardware.fallback import BackendConfig, BackendType
            gpu_config = BackendConfig(
                backend_type=BackendType.CUDA,
                device_id=0,
                quantization="Q4_K_M",
                max_context=2048,  # Reduced for memory efficiency
                vision_enabled=True,
                batch_size=1,
            )
            self.model_manager.set_backend_config(gpu_config)
            self.logger.info("🚀 FORCED GPU configuration for RTX 3050")
        else:
            # Fallback to primary backend
            hardware_config = self.hardware_manager.get_primary_backend()
            if hardware_config:
                self.model_manager.set_backend_config(hardware_config)
'''
    
    # Replace the hardware config section
    old_section = '''            # Initialize hardware detection
            hardware_config = self.hardware_manager.get_primary_backend()
            if not hardware_config:
                self.logger.error("No suitable hardware backend found")
                return False
                
            self.model_manager.set_backend_config(hardware_config)'''
    
    new_section = '''            # Initialize hardware detection''' + patch_code
    
    if old_section in content:
        content = content.replace(old_section, new_section)
        
        # Write back the patched file
        with open(job_processor_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print("✅ Job processor patched to force GPU usage")
    else:
        print("⚠️  Could not find section to patch in job processor")

def main():
    """Main function to force GPU usage."""
    print("⚡ Force GPU Usage for AI Models")
    print("=" * 50)
    
    # Test 1: Test GPU model loading with optimization
    success = test_gpu_model_loading()
    print()
    
    # Test 2: Create startup script
    create_gpu_startup_script()
    print()
    
    # Test 3: Patch job processor
    patch_job_processor()
    print()
    
    print("📋 SUMMARY")
    print("=" * 50)
    
    if success:
        print("✅ GPU model loading successful!")
        print("🚀 Your RTX 3050 is now configured for AI acceleration")
        print()
        print("OPTIMIZATIONS APPLIED:")
        print("- Reduced context length to 2048 tokens")
        print("- Q4_K_M quantization for memory efficiency")
        print("- Single batch processing")
        print("- Low VRAM mode enabled")
        print()
        print("NEXT STEPS:")
        print("1. Restart your backend server")
        print("2. The AI will now use GPU instead of CPU")
        print("3. Processing should be much faster!")
        
    else:
        print("❌ GPU optimization failed")
        print("💡 ALTERNATIVES:")
        print("1. Close other GPU-using applications")
        print("2. Use smaller models")
        print("3. Use CPU-only mode as fallback")

if __name__ == "__main__":
    main()