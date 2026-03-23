#!/usr/bin/env python3
"""Test model loading directly with ModelManager."""

import sys
import os
from pathlib import Path

# Add the pc-backend directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "pc-backend"))

def test_model_loading():
    """Test loading a model directly."""
    print("🤖 Testing Model Loading")
    print("=" * 40)
    
    try:
        # Import required modules
        from app.ai.model_manager import ModelManager, ModelInfo, ModelType
        from app.hardware.fallback import get_hardware_manager
        
        print("✅ Imports successful")
        
        # Initialize hardware manager
        hardware_manager = get_hardware_manager()
        hardware_config = hardware_manager.get_primary_backend()
        
        if not hardware_config:
            print("❌ No suitable hardware backend found")
            return False
            
        print(f"🔧 Hardware backend: {hardware_config.backend_type.value}")
        
        # Initialize model manager
        model_manager = ModelManager()
        model_manager.set_backend_config(hardware_config)
        
        print("✅ Model manager initialized")
        
        # Check if model file exists
        models_dir = Path.home() / ".cache" / "pc-backend-models"
        model_file = models_dir / "TinyLlama_v1.1-Q4_K_M.gguf"
        
        if not model_file.exists():
            print(f"❌ Model file not found: {model_file}")
            print("   Run 'python download_test_model.py' first")
            return False
            
        print(f"✅ Model file found: {model_file}")
        print(f"📊 File size: {model_file.stat().st_size / (1024*1024):.1f}MB")
        
        # Create ModelInfo
        model_info = ModelInfo(
            name="TinyLlama 1.1B Test",
            model_type=ModelType.LLAMA,  # Use LLAMA type for TinyLlama
            path=str(model_file),
            quantization="Q4_K_M",
            context_length=2048,
            parameter_count=1100000000,  # 1.1B parameters
            vision_enabled=False
        )
        
        print(f"📋 Model info created: {model_info.name}")
        
        # Load the model
        print("🚀 Loading model...")
        success = model_manager.load_model(model_info)
        
        if success:
            print("✅ Model loaded successfully!")
            
            # Test model status
            status = model_manager.get_model_status()
            print(f"📊 Model status: {status.value}")
            
            # Test if model is loaded
            is_loaded = model_manager.is_model_loaded()
            print(f"🔍 Is model loaded: {is_loaded}")
            
            # Get current model info
            current_info = model_manager.get_current_model_info()
            if current_info:
                print(f"📝 Current model: {current_info.name}")
                print(f"   Type: {current_info.model_type.value}")
                print(f"   Quantization: {current_info.quantization}")
            
            # Test text generation
            print("\n🧪 Testing text generation...")
            try:
                result = model_manager.generate_text("Hello", max_tokens=10)
                if result:
                    print(f"✅ Generated text: '{result.strip()}'")
                else:
                    print("❌ Text generation returned None")
            except Exception as e:
                print(f"❌ Text generation failed: {e}")
            
            # Get memory usage
            memory_info = model_manager.get_memory_usage()
            print(f"\n💾 Memory usage:")
            for key, value in memory_info.items():
                print(f"   {key}: {value}")
            
            return True
        else:
            print("❌ Model loading failed")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main function."""
    success = test_model_loading()
    
    if success:
        print("\n🎉 Model loading test completed successfully!")
        print("✅ The AI job processor should now be able to process jobs")
    else:
        print("\n❌ Model loading test failed")
        print("🔧 Check the error messages above and fix any issues")

if __name__ == "__main__":
    main()