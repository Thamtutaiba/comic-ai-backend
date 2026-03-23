"""Engine provenance schema for AI transparency and debugging."""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class EngineProvenance(BaseModel):
    """
    Engine provenance information for AI transparency.
    
    This schema provides critical information about the AI engine
    to prevent confusion between real AI and mock implementations.
    """
    
    # Core identification (fail-closed security)
    engine: Literal["remote_pc", "mock"] = Field(
        ..., 
        description="Engine type - 'remote_pc' for real AI, 'mock' for testing"
    )
    
    # Backend identification
    backend_id: str = Field(
        ..., 
        description="Stable backend instance UUID (persists across restarts)"
    )
    
    # Model information
    model_id: Optional[str] = Field(
        None, 
        description="Currently loaded AI model identifier (null if no model loaded)"
    )
    
    # Transport and hardware details
    transport: Literal["http", "ws"] = Field(
        ..., 
        description="Communication transport protocol"
    )
    
    hardware: Literal["CUDA", "VULKAN", "CPU"] = Field(
        ..., 
        description="Hardware acceleration backend"
    )
    
    # Optional hardware details
    gpu_name: Optional[str] = Field(
        None, 
        description="GPU model name (if available)"
    )
    
    vram_mb: Optional[int] = Field(
        None, 
        ge=0,
        description="Available VRAM in megabytes (if GPU available)"
    )
    
    # Build and deployment information
    build_mode: Optional[Literal["dev", "prod"]] = Field(
        None, 
        description="Build mode for debugging purposes"
    )
    
    class Config:
        """Pydantic configuration."""
        json_schema_extra = {
            "examples": [
                {
                    "engine": "remote_pc",
                    "backend_id": "550e8400-e29b-41d4-a716-446655440000",
                    "model_id": "llava-7b-q4",
                    "transport": "http",
                    "hardware": "CUDA",
                    "gpu_name": "NVIDIA RTX 3050",
                    "vram_mb": 8192,
                    "build_mode": "prod"
                },
                {
                    "engine": "mock",
                    "backend_id": "mock-backend-id",
                    "model_id": None,
                    "transport": "http",
                    "hardware": "CPU",
                    "gpu_name": None,
                    "vram_mb": None,
                    "build_mode": "dev"
                }
            ]
        }


class CapabilitiesWithProvenance(BaseModel):
    """
    System capabilities enhanced with engine provenance.
    
    Extends the basic capabilities with provenance information
    for AI transparency and mock detection.
    """
    
    # Basic capabilities (from existing SystemCapabilities)
    cuda_available: bool
    gpu_name: Optional[str] = None
    vram_total_mb: int
    vram_available_mb: int
    cpu_cores: int
    ram_total_gb: float
    supported_models: list[str] = Field(default_factory=list)
    max_concurrent_jobs: int = 1
    
    # Mock detection (fail-closed security)
    mock: bool = Field(
        False, 
        description="True if this is a mock/testing backend (CRITICAL for user safety)"
    )
    
    # Engine provenance
    engine_provenance: EngineProvenance = Field(
        ..., 
        description="Engine provenance for transparency and debugging"
    )
    
    class Config:
        """Pydantic configuration."""
        json_schema_extra = {
            "examples": [
                {
                    "cuda_available": True,
                    "gpu_name": "NVIDIA RTX 3050",
                    "vram_total_mb": 8192,
                    "vram_available_mb": 6144,
                    "cpu_cores": 8,
                    "ram_total_gb": 16.0,
                    "supported_models": ["llava-7b-q4", "llava-13b-q4"],
                    "max_concurrent_jobs": 2,
                    "mock": False,
                    "engine_provenance": {
                        "engine": "remote_pc",
                        "backend_id": "550e8400-e29b-41d4-a716-446655440000",
                        "model_id": "llava-7b-q4",
                        "transport": "http",
                        "hardware": "CUDA",
                        "gpu_name": "NVIDIA RTX 3050",
                        "vram_mb": 6144,
                        "build_mode": "prod"
                    }
                }
            ]
        }