"""Test configuration and fixtures."""

import pytest
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.middleware.cors import CORSMiddleware

from app.server import lifespan
from app.api.router import api_router, v1_router
from app.websocket import websocket_endpoint
from app.security.rate_limiting import RateLimitMiddleware
from app.job_schema import JobMetadataV1_1 as JobMetadata
from app.schemas import JobStatus


def create_test_app() -> FastAPI:
    """Create FastAPI app for testing without network security middleware."""
    app = FastAPI(
        title="PC Backend AI System (Test)",
        description="GPU-accelerated AI processing backend for ComicReaderApp",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json"
    )
    
    # Add only essential middleware for testing
    # Skip NetworkSecurityMiddleware to allow test client access
    
    # Rate limiting middleware (but with relaxed limits for tests)
    app.add_middleware(RateLimitMiddleware)
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Allow all origins for testing
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"]
    )
    
    # Add routers
    app.include_router(api_router)  # No prefix for main API
    app.include_router(v1_router)   # Versioned API with /api/v1 prefix
    
    # Add WebSocket endpoint
    app.add_websocket_route("/ws", websocket_endpoint)
    
    return app


@pytest.fixture
def client():
    """Create test client."""
    app = create_test_app()
    return TestClient(app)


@pytest.fixture
def app():
    """Create FastAPI app instance."""
    return create_test_app()


def create_test_job(job_id: str, device_id: str, status: JobStatus = JobStatus.QUEUED,
                   results: Optional[Dict[str, Any]] = None) -> JobMetadata:
    """Create a test job instance."""
    return JobMetadata(
        job_id=job_id,
        device_id=device_id,
        status=status.value,
        comic_folders=[
            {"name": "test_comic_1", "image_count": 10, "total_size_bytes": 1000000},
            {"name": "test_comic_2", "image_count": 15, "total_size_bytes": 1500000}
        ],
        processing_options={"analyze_characters": True, "analyze_scenes": True},
        created_at=datetime.now(),
        updated_at=datetime.now(),
        results=results
    )


def create_test_analysis_results() -> Dict[str, Any]:
    """Create test analysis results."""
    return {
        "comics": [
            {
                "folder_name": "Test Comic 1",
                "story_summary": "A thrilling adventure story about heroes saving the world.",
                "characters": [
                    {
                        "name": "Hero",
                        "description": "The main protagonist with special powers",
                        "appearances": [1, 3, 5, 7],
                        "role": "Main character",
                        "confidence": 0.95
                    },
                    {
                        "name": "Villain",
                        "description": "The main antagonist seeking world domination",
                        "appearances": [2, 4, 6, 8],
                        "role": "Antagonist",
                        "confidence": 0.88
                    }
                ],
                "scenes": [
                    {
                        "page_number": 1,
                        "description": "Opening scene in the city",
                        "setting": "Urban cityscape",
                        "mood": "Tense",
                        "characters_present": ["Hero"]
                    },
                    {
                        "page_number": 5,
                        "description": "Epic battle scene",
                        "setting": "Rooftop",
                        "mood": "Action-packed",
                        "characters_present": ["Hero", "Villain"]
                    }
                ]
            }
        ],
        "summary": "An exciting comic series with well-developed characters and dynamic scenes."
    }