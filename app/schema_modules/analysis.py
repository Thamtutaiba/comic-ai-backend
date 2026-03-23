"""AI analysis result schemas."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class ContentRating(str, Enum):
    """Content rating enumeration."""
    GENERAL = "general"
    TEEN = "teen"
    MATURE = "mature"
    ADULT = "adult"
    UNKNOWN = "unknown"


class AnalysisDepth(str, Enum):
    """Analysis depth level."""
    BASIC = "basic"
    DETAILED = "detailed"
    COMPREHENSIVE = "comprehensive"


class Character(BaseModel):
    """Character analysis result."""
    name: str
    appearances: List[int] = Field(default_factory=list)
    description: str = ""
    role: str = "unknown"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    attributes: Dict[str, Any] = Field(default_factory=dict)


class Scene(BaseModel):
    """Scene analysis result."""
    page_number: int
    description: str = ""
    setting: str = "unknown"
    mood: str = "neutral"
    characters_present: List[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ComicAnalysis(BaseModel):
    """Complete comic analysis result."""
    folder_id: str
    folder_name: str
    characters: List[Character] = Field(default_factory=list)
    scenes: List[Scene] = Field(default_factory=list)
    summary: str = ""
    tags: List[str] = Field(default_factory=list)
    rating: ContentRating = ContentRating.UNKNOWN
    page_count: int = 0
    analysis_depth: AnalysisDepth = AnalysisDepth.BASIC
    processing_time_ms: int = 0
    model_used: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class AnalysisRequest(BaseModel):
    """Request for comic analysis."""
    folder_paths: List[str]
    depth: AnalysisDepth = AnalysisDepth.BASIC
    options: Dict[str, Any] = Field(default_factory=dict)


class AnalysisProgress(BaseModel):
    """Analysis progress update."""
    job_id: str
    current_folder: str
    progress: float = Field(..., ge=0.0, le=100.0)
    processed_pages: int = 0
    total_pages: int = 0
    estimated_time_remaining: Optional[int] = None
    current_stage: str = "processing"


# Alias for backward compatibility
AnalysisResult = ComicAnalysis
ProcessingOptions = Dict[str, Any]