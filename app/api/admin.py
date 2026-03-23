"""Admin dashboard endpoints for PC Backend AI System."""

import os
import time
import psutil
from datetime import datetime
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.logging_config import get_logger
from app.config import get_settings

router = APIRouter(prefix="/admin", tags=["admin"])
logger = get_logger(__name__)


def get_system_metrics() -> Dict[str, Any]:
    """Get current system metrics."""
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        return {
            "cpu_percent": cpu_percent,
            "memory_total_gb": round(memory.total / (1024**3), 2),
            "memory_used_gb": round(memory.used / (1024**3), 2),
            "memory_percent": memory.percent,
            "disk_total_gb": round(disk.total / (1024**3), 2),
            "disk_used_gb": round(disk.used / (1024**3), 2),
            "disk_percent": disk.percent
        }
    except Exception as e:
        logger.warning(f"Failed to get system metrics: {e}")
        return {
            "cpu_percent": 0,
            "memory_total_gb": 0,
            "memory_used_gb": 0,
            "memory_percent": 0,
            "disk_total_gb": 0,
            "disk_used_gb": 0,
            "disk_percent": 0
        }


def get_gpu_metrics() -> Dict[str, Any]:
    """Get GPU metrics if available."""
    try:
        from app.hardware.detection import get_hardware_detector
        detector = get_hardware_detector()
        capabilities = detector.assess_capabilities()
        
        if capabilities.gpus:
            gpu = capabilities.gpus[0]
            return {
                "available": True,
                "name": gpu.name,
                "vendor": gpu.vendor.value,
                "vram_total_mb": gpu.memory_total,
                "vram_available_mb": gpu.memory_free,
                "cuda_available": gpu.vendor.value == "nvidia"
            }
    except Exception as e:
        logger.warning(f"Failed to get GPU metrics: {e}")
    
    return {
        "available": False,
        "name": None,
        "vendor": None,
        "vram_total_mb": 0,
        "vram_available_mb": 0,
        "cuda_available": False
    }


def get_model_status() -> Dict[str, Any]:
    """Get current AI model status."""
    try:
        from app.ai.job_processor import get_ai_job_processor
        ai_processor = get_ai_job_processor()
        
        if ai_processor and ai_processor.model_manager:
            model_info = ai_processor.model_manager.get_current_model_info()
            if model_info:
                return {
                    "loaded": True,
                    "name": model_info.name,
                    "type": model_info.model_type.value if hasattr(model_info.model_type, 'value') else str(model_info.model_type),
                    "quantization": model_info.quantization,
                    "vision_enabled": model_info.vision_enabled
                }
    except Exception as e:
        logger.warning(f"Failed to get model status: {e}")
    
    return {
        "loaded": False,
        "name": None,
        "type": None,
        "quantization": None,
        "vision_enabled": False
    }


def get_job_statistics() -> Dict[str, Any]:
    """Get job queue statistics."""
    try:
        from app.repository import get_job_repository
        job_repository = get_job_repository()
        
        # Get all jobs without device filter for admin view
        all_jobs = job_repository.list_jobs()
        
        status_counts = {
            "queued": 0,
            "processing": 0,
            "completed": 0,
            "failed": 0,
            "cancelled": 0
        }
        
        for job in all_jobs:
            status = job.status.lower() if isinstance(job.status, str) else job.status.value.lower()
            if status in status_counts:
                status_counts[status] += 1
        
        return {
            "total_jobs": len(all_jobs),
            "status_counts": status_counts,
            "active_jobs": status_counts["processing"],
            "queued_jobs": status_counts["queued"]
        }
    except Exception as e:
        logger.warning(f"Failed to get job statistics: {e}")
        return {
            "total_jobs": 0,
            "status_counts": {
                "queued": 0,
                "processing": 0,
                "completed": 0,
                "failed": 0,
                "cancelled": 0
            },
            "active_jobs": 0,
            "queued_jobs": 0
        }


def get_paired_devices() -> List[Dict[str, Any]]:
    """Get list of paired devices."""
    try:
        from app.api.auth import _active_tokens
        
        devices = []
        for device_id, info in _active_tokens.items():
            devices.append({
                "device_id": device_id,
                "device_name": info.get("device_name", "Unknown"),
                "paired_at": info.get("created_at", datetime.utcnow()).isoformat() if info.get("created_at") else None,
                "last_used": info.get("last_used", datetime.utcnow()).isoformat() if info.get("last_used") else None,
                "client_ip": info.get("client_ip", "Unknown")
            })
        
        return devices
    except Exception as e:
        logger.warning(f"Failed to get paired devices: {e}")
        return []


@router.get("", response_class=HTMLResponse)
async def admin_dashboard():
    """Serve the admin dashboard HTML page."""
    static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "admin")
    index_path = os.path.join(static_dir, "index.html")
    
    if os.path.exists(index_path):
        with open(index_path, 'r', encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    else:
        # Return a basic fallback page
        return HTMLResponse(content="""
        <!DOCTYPE html>
        <html>
        <head><title>Admin Dashboard</title></head>
        <body>
            <h1>Admin Dashboard</h1>
            <p>Dashboard files not found. Please ensure static files are properly installed.</p>
        </body>
        </html>
        """)


@router.get("/api/dashboard")
async def get_dashboard_data() -> Dict[str, Any]:
    """Get all dashboard data in a single request."""
    settings = get_settings()
    
    return {
        "success": True,
        "timestamp": datetime.utcnow().isoformat(),
        "server": {
            "host": settings.host,
            "port": settings.port,
            "version": "0.1.0",
            "uptime_seconds": time.time() - getattr(get_dashboard_data, '_start_time', time.time())
        },
        "system": get_system_metrics(),
        "gpu": get_gpu_metrics(),
        "model": get_model_status(),
        "jobs": get_job_statistics(),
        "devices": get_paired_devices()
    }


@router.get("/api/jobs")
async def get_admin_jobs(
    page: int = 1,
    page_size: int = 20,
    status_filter: Optional[str] = None
) -> Dict[str, Any]:
    """Get jobs for admin dashboard (all devices)."""
    try:
        from app.repository import get_job_repository
        job_repository = get_job_repository()
        
        # Get all jobs without device filter
        all_jobs = job_repository.list_jobs(status_filter=status_filter)
        
        # Sort by created_at descending
        all_jobs.sort(key=lambda x: x.created_at, reverse=True)
        
        # Apply pagination
        total_count = len(all_jobs)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paginated_jobs = all_jobs[start_idx:end_idx]
        
        # Convert to response format
        jobs = []
        for job in paginated_jobs:
            jobs.append({
                "job_id": job.job_id,
                "device_id": job.device_id,
                "status": job.status.value if hasattr(job.status, 'value') else job.status,
                "progress": job.progress,
                "created_at": job.created_at.isoformat() if job.created_at else None,
                "started_at": job.started_at.isoformat() if job.started_at else None,
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                "error_message": job.error_message,
                "folder_count": len(job.comic_folders) if job.comic_folders else 0
            })
        
        return {
            "success": True,
            "jobs": jobs,
            "total_count": total_count,
            "page": page,
            "page_size": page_size
        }
    except Exception as e:
        logger.error(f"Failed to get admin jobs: {e}")
        return {
            "success": False,
            "error": str(e),
            "jobs": [],
            "total_count": 0
        }


@router.delete("/api/jobs/{job_id}")
async def admin_cancel_job(job_id: str) -> Dict[str, Any]:
    """Cancel a job from admin dashboard."""
    try:
        from app.repository import get_job_repository
        job_repository = get_job_repository()
        
        job = job_repository.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        success = job_repository.cancel_job(job_id, "admin_cancelled")
        
        return {
            "success": success,
            "message": f"Job {job_id} cancelled" if success else "Failed to cancel job",
            "job_id": job_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/jobs/{job_id}/permanent")
async def admin_delete_job(job_id: str) -> Dict[str, Any]:
    """Permanently delete a job from admin dashboard."""
    try:
        from app.repository import get_job_repository
        job_repository = get_job_repository()
        
        job = job_repository.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        success = job_repository.delete_job_permanently(job_id)
        
        return {
            "success": success,
            "message": f"Job {job_id} deleted" if success else "Failed to delete job",
            "job_id": job_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/jobs/{job_id}/retry")
async def admin_retry_job(job_id: str) -> Dict[str, Any]:
    """Retry a failed job from admin dashboard."""
    try:
        from app.repository import get_job_repository
        job_repository = get_job_repository()
        
        job = job_repository.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Only allow retry for failed or cancelled jobs
        status = job.status.value if hasattr(job.status, 'value') else job.status
        if status not in ["failed", "cancelled"]:
            raise HTTPException(status_code=400, detail=f"Cannot retry job in status: {status}")
        
        # Reset job to queued status
        success = job_repository.update_job_status(
            job_id=job_id,
            status="queued",
            progress=0,
            error_message=None
        )
        
        return {
            "success": success,
            "message": f"Job {job_id} queued for retry" if success else "Failed to retry job",
            "job_id": job_id
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retry job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/storage/cleanup")
async def admin_cleanup_storage(days_old: int = 7) -> Dict[str, Any]:
    """Clean up old job files and data."""
    try:
        from app.repository import get_job_repository
        from app.storage_manager import get_storage_manager
        
        job_repository = get_job_repository()
        storage_manager = get_storage_manager()
        
        # Clean up old jobs from database
        jobs_cleaned = job_repository.cleanup_old_jobs(days_old=days_old)
        
        # Clean up orphaned files
        files_cleaned = 0
        try:
            files_cleaned = storage_manager.cleanup_orphaned_files()
        except Exception as e:
            logger.warning(f"Failed to cleanup orphaned files: {e}")
        
        return {
            "success": True,
            "message": f"Cleaned up {jobs_cleaned} old jobs and {files_cleaned} orphaned files",
            "jobs_cleaned": jobs_cleaned,
            "files_cleaned": files_cleaned
        }
    except Exception as e:
        logger.error(f"Failed to cleanup storage: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/logs")
async def get_recent_logs(lines: int = 100) -> Dict[str, Any]:
    """Get recent log entries."""
    try:
        import os
        from pathlib import Path
        
        log_dir = Path(__file__).parent.parent.parent / "logs"
        log_file = log_dir / "pc_backend.log"
        
        if not log_file.exists():
            return {
                "success": True,
                "logs": [],
                "message": "No log file found"
            }
        
        # Read last N lines
        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
            all_lines = f.readlines()
            recent_lines = all_lines[-lines:] if len(all_lines) > lines else all_lines
        
        return {
            "success": True,
            "logs": [line.strip() for line in recent_lines],
            "total_lines": len(all_lines)
        }
    except Exception as e:
        logger.error(f"Failed to get logs: {e}")
        return {
            "success": False,
            "error": str(e),
            "logs": []
        }


@router.get("/api/jobs/{job_id}/details")
async def get_job_details(job_id: str) -> Dict[str, Any]:
    """Get detailed job information including uploaded images and processing progress."""
    try:
        from app.repository import get_job_repository
        from app.api.uploads import _upload_sessions
        from pathlib import Path
        import base64
        
        job_repository = get_job_repository()
        job = job_repository.get_job(job_id)
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Get comic folders info
        folders_info = []
        uploaded_images = []
        
        for folder in job.comic_folders:
            folder_info = {
                "name": folder.get("name", "Unknown"),
                "path": folder.get("path", ""),
                "image_count": folder.get("image_count", 0),
                "total_size_bytes": folder.get("total_size_bytes", 0),
                "file_paths": folder.get("file_paths", [])
            }
            folders_info.append(folder_info)
            
            # Get thumbnail previews for uploaded images
            file_paths = folder.get("file_paths", [])
            for file_path in file_paths[:10]:  # Limit to first 10 images per folder
                try:
                    path = Path(file_path)
                    if path.exists() and path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp', '.gif']:
                        # Create thumbnail
                        from PIL import Image
                        import io
                        
                        with Image.open(path) as img:
                            # Create small thumbnail
                            img.thumbnail((150, 150))
                            buffer = io.BytesIO()
                            img.save(buffer, format='JPEG', quality=60)
                            thumbnail_b64 = base64.b64encode(buffer.getvalue()).decode()
                            
                            uploaded_images.append({
                                "filename": path.name,
                                "path": str(path),
                                "thumbnail": f"data:image/jpeg;base64,{thumbnail_b64}",
                                "size_bytes": path.stat().st_size
                            })
                except Exception as e:
                    logger.warning(f"Failed to create thumbnail for {file_path}: {e}")
        
        # Get processing progress details
        processing_details = {
            "current_task": job.custom_metadata.get("current_task") if job.custom_metadata else None,
            "current_image": job.custom_metadata.get("current_image") if job.custom_metadata else None,
            "images_processed": job.custom_metadata.get("images_processed", 0) if job.custom_metadata else 0,
            "total_images": job.custom_metadata.get("total_images", 0) if job.custom_metadata else 0,
            "current_folder": job.custom_metadata.get("current_folder") if job.custom_metadata else None,
        }
        
        return {
            "success": True,
            "job": {
                "job_id": job.job_id,
                "device_id": job.device_id,
                "status": job.status.value if hasattr(job.status, 'value') else job.status,
                "progress": job.progress,
                "created_at": job.created_at.isoformat() if job.created_at else None,
                "started_at": job.started_at.isoformat() if job.started_at else None,
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                "error_message": job.error_message,
                "folders": folders_info,
                "processing_details": processing_details,
                "results": job.results
            },
            "uploaded_images": uploaded_images
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get job details: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/uploads")
async def get_upload_sessions() -> Dict[str, Any]:
    """Get all active upload sessions for admin view."""
    try:
        from app.api.uploads import _upload_sessions
        
        sessions = []
        for upload_id, session_data in _upload_sessions.items():
            sessions.append({
                "upload_id": upload_id,
                "job_id": session_data.get("job_id"),
                "folder_name": session_data.get("folder_name"),
                "status": session_data.get("status"),
                "total_files": session_data.get("total_files", 0),
                "uploaded_files": session_data.get("uploaded_files", 0),
                "total_size_bytes": session_data.get("total_size_bytes", 0),
                "uploaded_bytes": session_data.get("uploaded_bytes", 0),
                "created_at": session_data.get("created_at").isoformat() if session_data.get("created_at") else None,
                "device_id": session_data.get("device_id")
            })
        
        return {
            "success": True,
            "sessions": sessions,
            "total_count": len(sessions)
        }
    except Exception as e:
        logger.error(f"Failed to get upload sessions: {e}")
        return {
            "success": False,
            "error": str(e),
            "sessions": []
        }


@router.get("/api/processing/current")
async def get_current_processing() -> Dict[str, Any]:
    """Get real-time processing status for the currently active job."""
    try:
        from app.repository import get_job_repository
        from app.ai.job_processor import get_ai_job_processor
        
        job_repository = get_job_repository()
        
        # Find currently processing job
        processing_jobs = job_repository.list_jobs(status_filter="processing")
        
        if not processing_jobs:
            return {
                "success": True,
                "is_processing": False,
                "current_job": None
            }
        
        job = processing_jobs[0]
        
        # Get detailed progress from job metadata
        progress_info = {
            "job_id": job.job_id,
            "progress_percent": job.progress,
            "status": job.status.value if hasattr(job.status, 'value') else job.status,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "current_task": "Processing...",
            "current_image": None,
            "images_processed": 0,
            "total_images": 0,
            "current_folder": None,
            "folders_processed": 0,
            "total_folders": len(job.comic_folders) if job.comic_folders else 0
        }
        
        # Extract detailed progress from custom_metadata
        if job.custom_metadata:
            progress_info.update({
                "current_task": job.custom_metadata.get("current_task", "Processing..."),
                "current_image": job.custom_metadata.get("current_image"),
                "images_processed": job.custom_metadata.get("images_processed", 0),
                "total_images": job.custom_metadata.get("total_images", 0),
                "current_folder": job.custom_metadata.get("current_folder"),
                "folders_processed": job.custom_metadata.get("folders_processed", 0),
            })
        
        # Calculate ETA
        if progress_info["images_processed"] > 0 and job.started_at:
            elapsed = (datetime.utcnow() - job.started_at).total_seconds()
            images_per_second = progress_info["images_processed"] / elapsed if elapsed > 0 else 0
            remaining_images = progress_info["total_images"] - progress_info["images_processed"]
            eta_seconds = remaining_images / images_per_second if images_per_second > 0 else 0
            progress_info["eta_seconds"] = int(eta_seconds)
            progress_info["images_per_second"] = round(images_per_second, 2)
        
        return {
            "success": True,
            "is_processing": True,
            "current_job": progress_info
        }
    except Exception as e:
        logger.error(f"Failed to get current processing status: {e}")
        return {
            "success": False,
            "error": str(e),
            "is_processing": False
        }


# Store start time for uptime calculation
get_dashboard_data._start_time = time.time()
