# GPU Configuration for AI Models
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