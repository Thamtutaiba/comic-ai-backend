"""Debug endpoints for troubleshooting."""

import logging
from typing import Dict, Any

from fastapi import APIRouter, HTTPException, status

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/debug", tags=["debug"])


@router.get("/queue")
async def get_queue_status() -> Dict[str, Any]:
    """Get job queue status for debugging."""
    try:
        from app.job_queue import get_job_queue
        
        job_queue = get_job_queue()
        status = job_queue.get_queue_status()
        
        return {
            "success": True,
            "queue_status": status
        }
    except Exception as e:
        logger.error(f"Failed to get queue status: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/workers")
async def get_worker_status() -> Dict[str, Any]:
    """Get worker status for debugging."""
    try:
        from app.job_queue import get_job_queue
        
        job_queue = get_job_queue()
        status = job_queue.get_queue_status()
        
        return {
            "success": True,
            "workers": status.get("workers", []),
            "worker_count": status.get("worker_count", 0),
            "active_workers": status.get("active_workers", 0),
            "idle_workers": status.get("idle_workers", 0)
        }
    except Exception as e:
        logger.error(f"Failed to get worker status: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/ai")
async def get_ai_status() -> Dict[str, Any]:
    """Get AI processor status for debugging."""
    try:
        from app.ai.job_processor import get_ai_job_processor
        
        ai_processor = get_ai_job_processor()
        status = ai_processor.get_status()
        
        return {
            "success": True,
            "ai_status": status
        }
    except Exception as e:
        logger.error(f"Failed to get AI status: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/database")
async def get_database_status() -> Dict[str, Any]:
    """Get database status for debugging."""
    try:
        from app.repository import get_job_repository
        
        repo = get_job_repository()
        stats = repo.get_job_statistics()
        
        # Get recent jobs
        recent_jobs = repo.list_jobs(limit=5)
        job_summaries = []
        for job in recent_jobs:
            job_summaries.append({
                "job_id": job.job_id,
                "status": job.status,
                "progress": job.progress,
                "created_at": job.created_at.isoformat(),
                "claimed_by": job.claimed_by,
                "error_message": job.error_message
            })
        
        return {
            "success": True,
            "database_stats": stats,
            "recent_jobs": job_summaries
        }
    except Exception as e:
        logger.error(f"Failed to get database status: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/system")
async def get_system_status() -> Dict[str, Any]:
    """Get overall system status for debugging."""
    try:
        # Get all component statuses
        queue_status = await get_queue_status()
        worker_status = await get_worker_status()
        ai_status = await get_ai_status()
        db_status = await get_database_status()
        
        return {
            "success": True,
            "components": {
                "queue": queue_status,
                "workers": worker_status,
                "ai": ai_status,
                "database": db_status
            }
        }
    except Exception as e:
        logger.error(f"Failed to get system status: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.post("/test-job")
async def create_test_job() -> Dict[str, Any]:
    """Create a test job for debugging."""
    try:
        from app.repository import get_job_repository
        
        repo = get_job_repository()
        
        # Create a simple test job
        comic_folders = [{
            "name": "Debug Test Folder",
            "image_count": 1,
            "total_size_bytes": 100000,
            "folder_hash": "debug_test_hash"
        }]
        
        processing_options = {
            "analysis_depth": "basic",
            "language": "en",
            "include_nsfw": False,
            "max_characters": 3
        }
        
        job, is_duplicate = repo.create_job(
            device_id="debug_test_device",
            comic_folders=comic_folders,
            processing_options=processing_options,
            priority=10  # High priority for testing
        )
        
        return {
            "success": True,
            "job_id": job.job_id,
            "status": job.status,
            "is_duplicate": is_duplicate
        }
    except Exception as e:
        logger.error(f"Failed to create test job: {e}")
        return {
            "success": False,
            "error": str(e)
        }