"""Health and status endpoints."""

import time
from datetime import datetime, timezone
from typing import Dict, Any, List

from fastapi import APIRouter, Depends
from app.schemas import HealthResponse, SystemStatus, SystemCapabilities
from app.schema_modules.engine_provenance import CapabilitiesWithProvenance
from app.services.provenance_service import build_engine_provenance, is_mock_mode, get_current_model_id
from app.config import get_settings
from app.logging_config import get_logger

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


def _get_supported_models() -> List[str]:
    """Get supported models from model manager or return available models."""
    try:
        from app.ai.job_processor import get_ai_job_processor
        ai_processor = get_ai_job_processor()
        
        if ai_processor and ai_processor.model_manager and ai_processor.model_manager.is_model_loaded():
            # Return actual loaded model info
            model_info = ai_processor.model_manager.get_current_model_info()
            if model_info:
                return [model_info.name]
        
        # Return available models that can be loaded
        from pathlib import Path
        models_dir = Path.home() / ".cache" / "pc-backend-models"
        
        available_models = []
        if (models_dir / "TinyLlama_v1.1-Q4_K_M.gguf").exists():
            available_models.extend(["llava-7b-q4", "llava-13b-q4", "clip-vit-large"])
        
        return available_models if available_models else ["no-models-available"]
        
    except Exception as e:
        logger.warning(f"Failed to get models from model manager: {e}")
        return ["error-checking-models"]


def get_system_capabilities() -> CapabilitiesWithProvenance:
    """Get current system capabilities with engine provenance."""
    from app.hardware.detection import get_hardware_detector
    
    try:
        # Use the global detector instance to benefit from caching
        detector = get_hardware_detector()
        capabilities = detector.assess_capabilities()
        
        # Build engine provenance
        model_id = get_current_model_id()
        mock_mode = is_mock_mode()
        provenance = build_engine_provenance(
            transport="http",
            model_id=model_id,
            is_mock=mock_mode
        )
        
        # Convert to enhanced capabilities with provenance
        return CapabilitiesWithProvenance(
            cuda_available=len([gpu for gpu in capabilities.gpus if gpu.vendor.value == "nvidia"]) > 0,
            gpu_name=capabilities.gpus[0].name if capabilities.gpus else None,
            vram_total_mb=capabilities.max_vram_available,
            vram_available_mb=capabilities.max_vram_available,
            cpu_cores=capabilities.cpu_cores,
            ram_total_gb=capabilities.ram_total / 1024.0,  # Convert MB to GB
            supported_models=_get_supported_models(),  # Get from model manager or mock
            max_concurrent_jobs=1,
            mock=mock_mode,
            engine_provenance=provenance
        )
        
    except Exception as e:
        # Fallback to safe defaults with mock provenance
        mock_provenance = build_engine_provenance(
            transport="http",
            model_id=None,
            is_mock=True
        )
        
        return CapabilitiesWithProvenance(
            cuda_available=False,
            gpu_name=None,
            vram_total_mb=0,
            vram_available_mb=0,
            cpu_cores=4,  # Placeholder
            ram_total_gb=16.0,  # Placeholder
            supported_models=_get_supported_models(),
            max_concurrent_jobs=1,
            mock=True,  # Mark as mock when detection fails
            engine_provenance=mock_provenance
        )


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    System health check endpoint.
    
    Returns basic health status and system information.
    Used by mobile app to verify backend availability.
    ALWAYS includes engine_provenance for AI transparency.
    """
    settings = get_settings()
    capabilities = get_system_capabilities()
    
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        uptime_seconds=time.time() - getattr(health_check, '_start_time', time.time()),
        capabilities={
            "cuda_available": capabilities.cuda_available,
            "max_concurrent_jobs": capabilities.max_concurrent_jobs,
            "supported_models": capabilities.supported_models,
            "mock": capabilities.mock,  # CRITICAL: Always expose mock status
            "engine_provenance": capabilities.engine_provenance.model_dump()
        }
    )


@router.get("/api/status", response_model=SystemStatus)
async def get_system_status() -> SystemStatus:
    """
    Get detailed system status and capabilities.
    
    Returns comprehensive system information including:
    - Hardware capabilities (GPU, VRAM, CPU, RAM)
    - Current system load (active/queued jobs)
    - Available AI models
    - Performance metrics
    """
    settings = get_settings()
    capabilities = get_system_capabilities()
    
    # TODO: Get actual job counts from job queue in task 6
    active_jobs = 0
    queued_jobs = 0
    
    return SystemStatus(
        status="running",
        version="0.1.0",
        host=settings.host,
        port=settings.port,
        uptime_seconds=time.time() - getattr(get_system_status, '_start_time', time.time()),
        active_jobs=active_jobs,
        queued_jobs=queued_jobs,
        capabilities=capabilities
    )


# Store start time for uptime calculation
health_check._start_time = time.time()
get_system_status._start_time = time.time()