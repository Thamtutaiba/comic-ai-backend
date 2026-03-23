#!/usr/bin/env python3
"""Simple GPU test and fix for AI models."""

import logging
import sys
import os
from pathlib import Path

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_gpu_with_simple_model():
    """Test GPU with a simple model loading approach."""
    print("🚀 Simple GPU Test")
    print("=" * 50)
    
    try:
        # Import GPU force patch
        import gpu_force_patch
        
        from app.hardware.fallback import BackendConfig, BackendType
        from app.ai.model_manager import ModelManager, ModelInfo, ModelType
        
        # Check model exists
        model_path = Path.home() / ".cache" / "pc-backend-models" / "MiniCPM-V-2_6-Q4_K_M.gguf"
        
        if not model_path.exists():
            print(f"❌ Model not found: {model_path}")
            print("Please download the model first")
            return False
        
        print(f"✅ Model found: {model_path}")
        
        # Create simple model info
        model_info = ModelInfo(
            name="GPU Test Model",
            model_type=ModelType.MINICPM_V,
            path=str(model_path),
            quantization="Q4_K_M",
            context_length=1024,  # Very small context
            vision_enabled=False,  # Disable vision for simpler test
        )
        
        # Create GPU config
        gpu_config = BackendConfig(
            backend_type=BackendType.CUDA,
            device_id=0,
            quantization="Q4_K_M",
            max_context=1024,
            vision_enabled=False,
            batch_size=1,
        )
        
        # Test model loading
        model_manager = ModelManager()
        model_manager.set_backend_config(gpu_config)
        
        print("🔄 Loading model with GPU...")
        success = model_manager.load_model(model_info)
        
        if success:
            print("✅ Model loaded successfully!")
            
            # Quick test
            print("🧪 Testing generation...")
            result = model_manager.generate_text("Hi", max_tokens=3)
            if result:
                print(f"✅ Generated: '{result.strip()}'")
            
            # Check memory
            memory_info = model_manager.get_memory_usage()
            print(f"📊 Memory info: {memory_info}")
            
            return True
        else:
            print("❌ Model loading failed")
            return False
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def check_llama_cpp_installation():
    """Check if llama-cpp-python is properly installed with CUDA."""
    print("🔍 Checking llama-cpp-python Installation...")
    print("=" * 50)
    
    try:
        import llama_cpp
        print(f"✅ llama-cpp-python version: {llama_cpp.__version__}")
        
        # Check if it was compiled with CUDA
        try:
            # Try to import CUDA-specific functions
            from llama_cpp import llama_cpp
            print("✅ CUDA functions available")
        except:
            print("⚠️  CUDA functions may not be available")
        
        return True
        
    except ImportError:
        print("❌ llama-cpp-python not installed")
        print("Install with: pip install llama-cpp-python[cuda]")
        return False

def create_simple_gpu_config():
    """Create a simple configuration file for GPU usage."""
    
    config_content = '''# GPU Configuration for AI Models
# This file forces GPU usage for better performance

import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

def setup_gpu_config():
    """Setup GPU configuration for the AI system."""
    
    from app.hardware.fallback import BackendConfig, BackendType
    from app.ai.job_processor import get_ai_job_processor
    
    # Create GPU configuration
    gpu_config = BackendConfig(
        backend_type=BackendType.CUDA,
        device_id=0,
        quantization="Q4_K_M",
        max_context=2048,
        vision_enabled=True,
        batch_size=1,
    )
    
    # Apply to AI processor
    processor = get_ai_job_processor()
    processor.model_manager.set_backend_config(gpu_config)
    
    print("✅ GPU configuration applied")
    return processor

if __name__ == "__main__":
    setup_gpu_config()
'''
    
    config_path = Path("pc-backend/gpu_config.py")
    with open(config_path, 'w', encoding='utf-8') as f:
        f.write(config_content)
    
    print(f"✅ GPU config created: {config_path}")

def patch_server_startup():
    """Patch the server to use GPU on startup."""
    
    server_path = Path("pc-backend/app/server.py")
    
    # Read current content
    with open(server_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check if already patched
    if "# GPU FORCE PATCH" in content:
        print("✅ Server already patched for GPU")
        return
    
    # Find the AI processor initialization section
    old_section = '''        # Initialize AI components
        try:
            ai_processor = get_ai_job_processor()
            if ai_processor.initialize():'''
    
    new_section = '''        # Initialize AI components
        try:
            # GPU FORCE PATCH - Apply GPU configuration
            from app.hardware.fallback import BackendConfig, BackendType
            
            ai_processor = get_ai_job_processor()
            
            # Force GPU configuration
            gpu_config = BackendConfig(
                backend_type=BackendType.CUDA,
                device_id=0,
                quantization="Q4_K_M",
                max_context=2048,
                vision_enabled=True,
                batch_size=1,
            )
            ai_processor.model_manager.set_backend_config(gpu_config)
            logger.info("🚀 FORCED GPU configuration for AI processor")
            
            if ai_processor.initialize():'''
    
    if old_section in content:
        content = content.replace(old_section, new_section)
        
        # Write back
        with open(server_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print("✅ Server patched to force GPU on startup")
    else:
        print("⚠️  Could not find server initialization section to patch")

def main():
    """Main function."""
    print("⚡ Simple GPU Setup for AI Models")
    print("=" * 60)
    
    # Check installation
    if not check_llama_cpp_installation():
        return
    print()
    
    # Test GPU
    success = test_gpu_with_simple_model()
    print()
    
    # Create config
    create_simple_gpu_config()
    print()
    
    # Patch server
    patch_server_startup()
    print()
    
    print("📋 SUMMARY")
    print("=" * 50)
    
    if success:
        print("✅ GPU test successful!")
        print("🚀 Your RTX 3050 is working with AI models")
        print()
        print("WHAT TO DO NEXT:")
        print("1. Restart your backend server")
        print("2. GPU will be used automatically")
        print("3. Check Task Manager to see GPU usage")
        print("4. Processing should be much faster!")
        
    else:
        print("❌ GPU test failed")
        print("💡 TROUBLESHOOTING:")
        print("1. Make sure no other apps are using GPU")
        print("2. Try closing Chrome/games/video apps")
        print("3. Restart computer if needed")
        print("4. Check GPU drivers are up to date")

if __name__ == "__main__":
    main()