"""Engine provenance service for centralized provenance generation."""

import os
from typing import Literal, Optional

from app.core.instance_id import get_or_create_instance_id
from app.schema_modules.engine_provenance import EngineProvenance
from app.hardware.detection import HardwareDetector


def build_engine_provenance(
    transport: Literal["http", "ws"],
    model_id: Optional[str] = None,
    is_mock: bool = False
) -> EngineProvenance:
    """
    Build engine provenance information for the current backend state.
    
    This is the centralized function for generating provenance data
    that should be used by all endpoints and services.
    
    Args:
        transport: Communication transport protocol ("http" or "ws")
        model_id: Currently loaded AI model identifier (None if no model loaded)
        is_mock: Whether this is a mock/testing backend
        
    Returns:
        EngineProvenance: Complete provenance information
    """
    # Get stable backend instance ID
    backend_id = get_or_create_instance_id()
    
    # Determine engine type (fail-closed security)
    engine: Literal["remote_pc", "mock"] = "mock" if is_mock else "remote_pc"
    
    # Get hardware information
    try:
        detector = HardwareDetector()
        capabilities = detector.assess_capabilities()
        
        # Determine hardware backend
        if capabilities.max_vram_available > 0 and not is_mock:
            hardware: Literal["CUDA", "VULKAN", "CPU"] = "CUDA"
            # Find the best GPU for name and VRAM info
            best_gpu = None
            for gpu in capabilities.gpus:
                if gpu.memory_total > 0:
                    if best_gpu is None or gpu.memory_free > best_gpu.memory_free:
                        best_gpu = gpu
            
            gpu_name = best_gpu.name if best_gpu else None
            vram_mb = best_gpu.memory_free if best_gpu else None
        else:
            # Fallback to CPU (could be VULKAN in future)
            hardware = "CPU"
            gpu_name = None
            vram_mb = None
            
    except Exception:
        # Fallback to safe defaults if hardware detection fails
        hardware = "CPU"
        gpu_name = None
        vram_mb = None
    
    # Determine build mode from environment
    build_mode: Optional[Literal["dev", "prod"]] = None
    if os.getenv("ENVIRONMENT") == "development":
        build_mode = "dev"
    elif os.getenv("ENVIRONMENT") == "production":
        build_mode = "prod"
    # Leave as None if not specified
    
    return EngineProvenance(
        engine=engine,
        backend_id=backend_id,
        model_id=model_id,
        transport=transport,
        hardware=hardware,
        gpu_name=gpu_name,
        vram_mb=vram_mb,
        build_mode=build_mode
    )


def get_current_model_id() -> Optional[str]:
    """
    Get the currently loaded AI model identifier.
    
    This function queries the AI model manager for the currently loaded model.
    
    Returns:
        Optional[str]: Currently loaded model ID, or None if no model loaded
    """
    try:
        from app.ai.job_processor import get_ai_job_processor
        
        ai_processor = get_ai_job_processor()
        if ai_processor and ai_processor.model_manager and ai_processor.model_manager.is_model_loaded():
            model_info = ai_processor.model_manager.get_current_model_info()
            if model_info:
                return model_info.name
        
        return None
        
    except Exception:
        # If there's any error accessing the model manager, return None
        return None


def is_mock_mode() -> bool:
    """
    Determine if the backend is running in mock mode.
    
    This function checks various indicators to determine if this is a
    mock/testing backend rather than a real AI backend.
    
    Returns:
        bool: True if this is a mock backend, False for real AI backend
    """
    # Check environment variables for mock mode indicators
    if os.getenv("MOCK_MODE", "").lower() in ("true", "1", "yes"):
        return True
    
    if os.getenv("ENVIRONMENT", "").lower() in ("test", "testing"):
        return True
    
    # Check if we're running in a test environment
    if "pytest" in os.environ.get("_", ""):
        return True
    
    # TODO: Add more sophisticated mock detection logic
    # Could check for presence of actual AI models, GPU availability, etc.
    
    return False