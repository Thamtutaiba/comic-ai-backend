#!/usr/bin/env python3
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