"""Main API router combining all endpoints."""

from fastapi import APIRouter
from app.api import health, auth, jobs, uploads, models, chat, security, test_model, debug, admin

# Create main API router
api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(security.router)
api_router.include_router(jobs.router)
api_router.include_router(uploads.router)
api_router.include_router(models.router)
api_router.include_router(chat.router)
api_router.include_router(test_model.router)  # Test endpoints (development only)
api_router.include_router(debug.router)  # Debug endpoints
api_router.include_router(admin.router)  # Admin dashboard

# API versioning strategy
v1_router = APIRouter(prefix="/v1")
v1_router.include_router(api_router)

# Export routers
__all__ = ["api_router", "v1_router"]