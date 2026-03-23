"""Health and status response schemas."""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel
from datetime import datetime

from .engine_provenance import EngineProvenance


class SystemCapabilities(BaseModel):
    """System capabilities information."""
    cuda_available: bool
    gpu_name: Optional[str] = None
    vram_total_mb: int
    vram_available_mb: int
    cpu_cores: int
    ram_total_gb: float
    supported_models: List[str]
    max_concurrent_jobs: int
    mock: bool = False


class CapabilitiesWithProvenance(SystemCapabilities):
    """System capabilities with engine provenance."""
    engine_provenance: EngineProvenance


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    uptime_seconds: float
    capabilities: Dict[str, Any]


class SystemStatus(BaseModel):
    """Detailed system status response."""
    status: str
    version: str
    host: str
    port: int
    uptime_seconds: float
    active_jobs: int
    queued_jobs: int
    capabilities: CapabilitiesWithProvenance