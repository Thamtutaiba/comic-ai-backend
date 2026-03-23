"""AI model management schemas."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class ModelType(str, Enum):
    """AI model type enumeration."""
    VISION = "vision"
    LANGUAGE = "language"
    MULTIMODAL = "multimodal"


class ModelStatus(str, Enum):
    """Model loading status."""
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    ERROR = "error"


class ModelInfo(BaseModel):
    """AI model information."""
    model_id: str
    name: str
    type: ModelType
    status: ModelStatus
    version: Optional[str] = None
    description: Optional[str] = None
    size_mb: Optional[int] = None
    vram_required_mb: Optional[int] = None
    capabilities: List[str] = Field(default_factory=list)
    loaded_at: Optional[datetime] = None
    error: Optional[str] = None


class ModelListResponse(BaseModel):
    """List of available models."""
    models: List[ModelInfo]
    active_model: Optional[str] = None
    total_vram_mb: Optional[int] = None
    available_vram_mb: Optional[int] = None


class ModelLoadRequest(BaseModel):
    """Request to load a model."""
    model_id: str
    options: Dict[str, Any] = Field(default_factory=dict)


class ModelLoadResponse(BaseModel):
    """Response for model loading."""
    model_id: str
    status: ModelStatus
    message: str
    estimated_load_time: Optional[int] = None


class ModelSwitchRequest(BaseModel):
    """Request to switch active model."""
    model_id: str
    unload_current: bool = True
    options: Dict[str, Any] = Field(default_factory=dict)


class ModelSwitchResponse(BaseModel):
    """Response for model switching."""
    success: bool
    message: str
    previous_model: Optional[str] = None
    current_model: Optional[str] = None
    switch_time_ms: Optional[int] = None