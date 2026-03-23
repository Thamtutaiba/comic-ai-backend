#!/usr/bin/env python3
"""Test script to check MiniCPM-V vision capabilities."""

import sys
import base64
from pathlib import Path
from PIL import Image
import io

# Add the app directory to Python path
sys.path.append(str(Path(__file__).parent))

def create_test_image():
    """Create a simple test image."""
    # Create a simple red square
    img = Image.new('RGB', (100, 100), color='red')
    
    # Add some text
    try:
        from PIL import ImageDraw, ImageFont
        draw = ImageDraw.Draw(img)
        draw.text((10, 10), "TEST", fill='white')
    except:
        pass
    
    # Convert to base64
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    img_data = base64.b64encode(buffer.getvalue()).decode()
    
    return img_data

def test_minicpm_vision():
    """Test MiniCPM-V vision capabilities."""
    try:
        from llama_cpp import Llama
        
        model_path = r"C:\Users\conan\.cache\pc-backend-models\MiniCPM-V-2_6-Q4_K_M.gguf"
        
        print("Loading MiniCPM-V model...")
        model = Llama(
            model_path=model_path,
            n_ctx=4096,
            n_gpu_layers=0,  # Use CPU only for testing
            verbose=True
        )
        
        print("Model loaded successfully!")
        
        # Test 1: Basic text generation
        print("\n=== Test 1: Basic Text Generation ===")
        response = model("Hello, how are you?", max_tokens=50, echo=False)
        print(f"Response: {response['choices'][0]['text']}")
        
        # Test 2: Try vision with different approaches
        print("\n=== Test 2: Vision Test ===")
        test_image = create_test_image()
        
        # Approach 1: Direct text prompt (should fail for vision)
        print("Approach 1: Text-only prompt")
        response = model("Describe this image:", max_tokens=100, echo=False)
        print(f"Response: {response['choices'][0]['text']}")
        
        # Approach 2: Try chat completion with image
        print("Approach 2: Chat completion with image")
        try:
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "What do you see in this image?"},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{test_image}"
                            }
                        }
                    ]
                }
            ]
            
            response = model.create_chat_completion(
                messages=messages,
                max_tokens=100
            )
            print(f"Response: {response['choices'][0]['message']['content']}")
            
        except Exception as e:
            print(f"Chat completion failed: {e}")
        
        # Approach 3: Check available methods
        print("\n=== Test 3: Available Methods ===")
        methods = [attr for attr in dir(model) if not attr.startswith('_')]
        vision_methods = [m for m in methods if 'vision' in m.lower() or 'image' in m.lower()]
        print(f"All methods: {len(methods)}")
        print(f"Vision-related methods: {vision_methods}")
        
        # Approach 4: Check if model has vision capabilities
        print("\n=== Test 4: Model Capabilities ===")
        try:
            # Check model metadata
            if hasattr(model, 'metadata'):
                print(f"Model metadata: {model.metadata}")
            
            # Check context
            if hasattr(model, 'n_ctx'):
                print(f"Context length: {model.n_ctx}")
                
        except Exception as e:
            print(f"Metadata check failed: {e}")
            
        print("\n=== Test Complete ===")
        
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_minicpm_vision()