"""
Cleanup and storage management for PC Backend AI System.

This module provides:
- Automatic cleanup of temporary files
- Storage management with low-space handling
- Resource cleanup for cancelled jobs
- Model resource management
- Background cleanup tasks
"""

import os
import shutil
import logging
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set
import psutil

from app.config import get_settings
from app.repository import get_job_repository
from app.database import get_database_manager

logger = logging.getLogger(__name__)


class StorageManager:
    """Manages storage cleanup and monitoring."""
    
    def __init__(self):
        self.settings = get_settings()
        self.repository = get_job_repository()
        self.db = get_database_manager()
        
        # Storage paths
        self.temp_dir = Path(self.settings.temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Cleanup configuration
        self.max_storage_gb = self.settings.max_storage_gb
        self.cleanup_threshold_percent = 80  # Start cleanup at 80% of max storage
        self.emergency_cleanup_percent = 95  # Emergency cleanup at 95%
        
        # File age thresholds
        self.temp_file_max_age_hours = 24
        self.completed_job_max_age_days = 7
        self.failed_job_max_age_days = 3
        
        # Tracking
        self._cleanup_lock = threading.Lock()
        self._last_cleanup = datetime.utcnow()
        self._cleanup_stats = {
            "files_deleted": 0,
            "bytes_freed": 0,
            "last_cleanup": None
        }
    
    def get_storage_usage(self) -> Dict[str, float]:
        """Get current storage usage statistics."""
        try:
            # Get disk usage for temp directory
            disk_usage = shutil.disk_usage(self.temp_dir)
            total_space = disk_usage.total
            free_space = disk_usage.free
            used_space = total_space - free_space
            
            # Calculate our temp directory usage
            temp_usage = self._calculate_directory_size(self.temp_dir)
            
            return {
                "total_disk_gb": total_space / (1024**3),
                "free_disk_gb": free_space / (1024**3),
                "used_disk_gb": used_space / (1024**3),
                "temp_dir_gb": temp_usage / (1024**3),
                "temp_dir_percent": (temp_usage / total_space) * 100,
                "max_allowed_gb": self.max_storage_gb,
                "usage_percent": (temp_usage / (self.max_storage_gb * 1024**3)) * 100
            }
        except Exception as e:
            logger.error(f"Error calculating storage usage: {e}")
            return {
                "total_disk_gb": 0,
                "free_disk_gb": 0,
                "used_disk_gb": 0,
                "temp_dir_gb": 0,
                "temp_dir_percent": 0,
                "max_allowed_gb": self.max_storage_gb,
                "usage_percent": 0
            }
    
    def needs_cleanup(self) -> bool:
        """Check if cleanup is needed based on storage usage."""
        usage = self.get_storage_usage()
        return usage["usage_percent"] > self.cleanup_threshold_percent
    
    def needs_emergency_cleanup(self) -> bool:
        """Check if emergency cleanup is needed."""
        usage = self.get_storage_usage()
        return usage["usage_percent"] > self.emergency_cleanup_percent
    
    def cleanup_job_files(self, job_id: str, force: bool = False) -> int:
        """
        Clean up files for a specific job.
        
        Args:
            job_id: Job ID to clean up
            force: Force cleanup even if job is not in terminal state
            
        Returns:
            Number of bytes freed
        """
        bytes_freed = 0
        
        try:
            # Get job info
            job = self.repository.get_job(job_id)
            if not job:
                logger.warning(f"Job {job_id} not found for cleanup")
                return 0
            
            # Only cleanup terminal jobs unless forced
            if not force and job.status not in ["completed", "failed", "cancelled"]:
                logger.info(f"Skipping cleanup for active job {job_id}")
                return 0
            
            # Find job-related files
            job_files = self._find_job_files(job_id)
            
            for file_path in job_files:
                try:
                    if file_path.exists():
                        file_size = file_path.stat().st_size
                        file_path.unlink()
                        bytes_freed += file_size
                        logger.debug(f"Deleted job file: {file_path}")
                except Exception as e:
                    logger.error(f"Error deleting job file {file_path}: {e}")
            
            # Clean up empty directories
            self._cleanup_empty_directories(self.temp_dir / job_id)
            
            # Update cleanup stats
            with self._cleanup_lock:
                self._cleanup_stats["files_deleted"] += len(job_files)
                self._cleanup_stats["bytes_freed"] += bytes_freed
            
            if bytes_freed > 0:
                logger.info(f"Cleaned up job {job_id}: {len(job_files)} files, {bytes_freed / 1024**2:.2f} MB freed")
            
            return bytes_freed
            
        except Exception as e:
            logger.error(f"Error cleaning up job {job_id}: {e}")
            return 0
    
    def cleanup_old_jobs(self, force_all: bool = False) -> Dict[str, int]:
        """
        Clean up old completed and failed jobs.
        
        Args:
            force_all: Force cleanup of all terminal jobs regardless of age
            
        Returns:
            Dictionary with cleanup statistics
        """
        stats = {
            "jobs_cleaned": 0,
            "files_deleted": 0,
            "bytes_freed": 0
        }
        
        try:
            # Calculate cutoff dates
            completed_cutoff = datetime.utcnow() - timedelta(days=self.completed_job_max_age_days)
            failed_cutoff = datetime.utcnow() - timedelta(days=self.failed_job_max_age_days)
            
            # Get old jobs
            with self.db.get_connection() as conn:
                if force_all:
                    # Get all terminal jobs
                    cursor = conn.execute("""
                        SELECT id, status FROM jobs 
                        WHERE status IN ('completed', 'failed', 'cancelled')
                    """)
                else:
                    # Get old jobs based on age
                    cursor = conn.execute("""
                        SELECT id, status FROM jobs 
                        WHERE (status = 'completed' AND completed_at < ?)
                           OR (status = 'failed' AND completed_at < ?)
                           OR (status = 'cancelled' AND completed_at < ?)
                    """, (completed_cutoff, failed_cutoff, failed_cutoff))
                
                old_jobs = cursor.fetchall()
            
            # Clean up each old job
            for job_row in old_jobs:
                job_id = job_row['id']
                bytes_freed = self.cleanup_job_files(job_id, force=True)
                
                if bytes_freed > 0:
                    stats["jobs_cleaned"] += 1
                    stats["bytes_freed"] += bytes_freed
            
            # Clean up database records for very old jobs
            if not force_all:
                deleted_count = self.repository.cleanup_old_jobs(days_old=self.completed_job_max_age_days)
                logger.info(f"Cleaned up {deleted_count} old job records from database")
            
            logger.info(f"Job cleanup complete: {stats['jobs_cleaned']} jobs, {stats['bytes_freed'] / 1024**2:.2f} MB freed")
            
        except Exception as e:
            logger.error(f"Error during job cleanup: {e}")
        
        return stats
    
    def cleanup_temp_files(self) -> Dict[str, int]:
        """Clean up old temporary files."""
        stats = {
            "files_deleted": 0,
            "bytes_freed": 0
        }
        
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=self.temp_file_max_age_hours)
            
            # Find old temp files
            for file_path in self.temp_dir.rglob("*"):
                if file_path.is_file():
                    try:
                        file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                        if file_mtime < cutoff_time:
                            file_size = file_path.stat().st_size
                            file_path.unlink()
                            stats["files_deleted"] += 1
                            stats["bytes_freed"] += file_size
                            logger.debug(f"Deleted old temp file: {file_path}")
                    except Exception as e:
                        logger.error(f"Error deleting temp file {file_path}: {e}")
            
            # Clean up empty directories
            self._cleanup_empty_directories(self.temp_dir)
            
            if stats["files_deleted"] > 0:
                logger.info(f"Temp file cleanup: {stats['files_deleted']} files, {stats['bytes_freed'] / 1024**2:.2f} MB freed")
            
        except Exception as e:
            logger.error(f"Error during temp file cleanup: {e}")
        
        return stats
    
    def emergency_cleanup(self) -> Dict[str, int]:
        """Perform emergency cleanup to free space immediately."""
        logger.warning("Performing emergency storage cleanup")
        
        total_stats = {
            "jobs_cleaned": 0,
            "files_deleted": 0,
            "bytes_freed": 0
        }
        
        # 1. Clean up all old jobs
        job_stats = self.cleanup_old_jobs(force_all=True)
        total_stats["jobs_cleaned"] += job_stats["jobs_cleaned"]
        total_stats["bytes_freed"] += job_stats["bytes_freed"]
        
        # 2. Clean up all temp files
        temp_stats = self.cleanup_temp_files()
        total_stats["files_deleted"] += temp_stats["files_deleted"]
        total_stats["bytes_freed"] += temp_stats["bytes_freed"]
        
        # 3. If still over limit, clean up failed jobs regardless of age
        if self.needs_cleanup():
            with self.db.get_connection() as conn:
                cursor = conn.execute("SELECT id FROM jobs WHERE status = 'failed'")
                failed_jobs = [row['id'] for row in cursor.fetchall()]
            
            for job_id in failed_jobs:
                bytes_freed = self.cleanup_job_files(job_id, force=True)
                if bytes_freed > 0:
                    total_stats["jobs_cleaned"] += 1
                    total_stats["bytes_freed"] += bytes_freed
        
        logger.warning(f"Emergency cleanup complete: {total_stats['jobs_cleaned']} jobs, "
                      f"{total_stats['files_deleted']} files, {total_stats['bytes_freed'] / 1024**2:.2f} MB freed")
        
        return total_stats
    
    def manual_cleanup(self, job_ids: Optional[List[str]] = None) -> Dict[str, int]:
        """
        Perform manual cleanup of specified jobs or all terminal jobs.
        
        Args:
            job_ids: Specific job IDs to clean up, or None for all terminal jobs
            
        Returns:
            Cleanup statistics
        """
        stats = {
            "jobs_cleaned": 0,
            "files_deleted": 0,
            "bytes_freed": 0
        }
        
        try:
            if job_ids:
                # Clean up specific jobs
                for job_id in job_ids:
                    bytes_freed = self.cleanup_job_files(job_id, force=True)
                    if bytes_freed > 0:
                        stats["jobs_cleaned"] += 1
                        stats["bytes_freed"] += bytes_freed
            else:
                # Clean up all terminal jobs
                job_stats = self.cleanup_old_jobs(force_all=True)
                stats.update(job_stats)
            
            # Also clean up temp files
            temp_stats = self.cleanup_temp_files()
            stats["files_deleted"] += temp_stats["files_deleted"]
            stats["bytes_freed"] += temp_stats["bytes_freed"]
            
            logger.info(f"Manual cleanup complete: {stats['jobs_cleaned']} jobs, "
                       f"{stats['files_deleted']} files, {stats['bytes_freed'] / 1024**2:.2f} MB freed")
            
        except Exception as e:
            logger.error(f"Error during manual cleanup: {e}")
        
        return stats
    
    def get_cleanup_stats(self) -> Dict[str, any]:
        """Get cleanup statistics."""
        with self._cleanup_lock:
            stats = self._cleanup_stats.copy()
        
        stats.update({
            "storage_usage": self.get_storage_usage(),
            "last_cleanup": self._last_cleanup.isoformat() if self._last_cleanup else None,
            "needs_cleanup": self.needs_cleanup(),
            "needs_emergency_cleanup": self.needs_emergency_cleanup()
        })
        
        return stats
    
    def _find_job_files(self, job_id: str) -> List[Path]:
        """Find all files related to a job."""
        job_files = []
        
        # Job-specific directory
        job_dir = self.temp_dir / job_id
        if job_dir.exists():
            job_files.extend(job_dir.rglob("*"))
        
        # Files with job ID in name
        for file_path in self.temp_dir.rglob(f"*{job_id}*"):
            if file_path.is_file():
                job_files.append(file_path)
        
        return job_files
    
    def _cleanup_empty_directories(self, directory: Path) -> None:
        """Recursively remove empty directories."""
        try:
            if directory.exists() and directory.is_dir():
                # Remove empty subdirectories first
                for subdir in directory.iterdir():
                    if subdir.is_dir():
                        self._cleanup_empty_directories(subdir)
                
                # Remove this directory if it's empty
                try:
                    directory.rmdir()
                    logger.debug(f"Removed empty directory: {directory}")
                except OSError:
                    # Directory not empty, that's fine
                    pass
        except Exception as e:
            logger.error(f"Error cleaning up directory {directory}: {e}")
    
    def _calculate_directory_size(self, directory: Path) -> int:
        """Calculate total size of directory in bytes."""
        total_size = 0
        try:
            for file_path in directory.rglob("*"):
                if file_path.is_file():
                    try:
                        total_size += file_path.stat().st_size
                    except (OSError, FileNotFoundError):
                        # File might have been deleted, skip it
                        pass
        except Exception as e:
            logger.error(f"Error calculating directory size for {directory}: {e}")
        
        return total_size


class ResourceManager:
    """Manages AI model and system resources."""
    
    def __init__(self):
        self.settings = get_settings()
        self._resource_lock = threading.Lock()
        self._active_models = {}
        self._memory_usage = {}
        
    def cleanup_model_resources(self, job_id: str) -> None:
        """Clean up model resources for a cancelled job."""
        try:
            with self._resource_lock:
                # Release any models specifically loaded for this job
                if job_id in self._active_models:
                    model_info = self._active_models[job_id]
                    logger.info(f"Releasing model resources for job {job_id}: {model_info}")
                    
                    # Perform model cleanup (implementation depends on AI framework)
                    self._release_model(model_info)
                    del self._active_models[job_id]
                
                # Clean up memory usage tracking
                if job_id in self._memory_usage:
                    del self._memory_usage[job_id]
            
            # Force garbage collection
            import gc
            gc.collect()
            
            # CUDA memory cleanup if available
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    logger.debug("Cleared CUDA cache")
            except ImportError:
                pass
            
        except Exception as e:
            logger.error(f"Error cleaning up model resources for job {job_id}: {e}")
    
    def get_memory_usage(self) -> Dict[str, float]:
        """Get current memory usage statistics."""
        try:
            # System memory
            memory = psutil.virtual_memory()
            
            # GPU memory (if available)
            gpu_memory = {}
            try:
                import torch
                if torch.cuda.is_available():
                    for i in range(torch.cuda.device_count()):
                        gpu_memory[f"gpu_{i}"] = {
                            "allocated_mb": torch.cuda.memory_allocated(i) / 1024**2,
                            "reserved_mb": torch.cuda.memory_reserved(i) / 1024**2,
                            "total_mb": torch.cuda.get_device_properties(i).total_memory / 1024**2
                        }
            except ImportError:
                pass
            
            return {
                "system_memory_mb": memory.total / 1024**2,
                "system_memory_used_mb": memory.used / 1024**2,
                "system_memory_percent": memory.percent,
                "gpu_memory": gpu_memory
            }
        except Exception as e:
            logger.error(f"Error getting memory usage: {e}")
            return {}
    
    def _release_model(self, model_info: Dict) -> None:
        """Release a specific model from memory."""
        # Implementation depends on the AI framework being used
        # This is a placeholder for model-specific cleanup
        logger.info(f"Released model: {model_info}")


class BackgroundCleanupService:
    """Background service for automatic cleanup tasks."""
    
    def __init__(self, storage_manager: StorageManager, resource_manager: ResourceManager):
        self.storage_manager = storage_manager
        self.resource_manager = resource_manager
        
        self._stop_event = threading.Event()
        self._cleanup_thread: Optional[threading.Thread] = None
        self._cleanup_interval = 300  # 5 minutes
        
    def start(self) -> None:
        """Start the background cleanup service."""
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            logger.warning("Background cleanup service is already running")
            return
        
        self._stop_event.clear()
        self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
        self._cleanup_thread.start()
        logger.info("Started background cleanup service")
    
    def stop(self, timeout: float = 10.0) -> bool:
        """Stop the background cleanup service."""
        if not self._cleanup_thread or not self._cleanup_thread.is_alive():
            return True
        
        logger.info("Stopping background cleanup service")
        self._stop_event.set()
        
        self._cleanup_thread.join(timeout=timeout)
        
        if self._cleanup_thread.is_alive():
            logger.error(f"Background cleanup service did not stop within {timeout}s")
            return False
        
        logger.info("Background cleanup service stopped")
        return True
    
    def _cleanup_loop(self) -> None:
        """Main cleanup loop."""
        logger.info("Background cleanup service started")
        
        while not self._stop_event.is_set():
            try:
                # Check if cleanup is needed
                if self.storage_manager.needs_emergency_cleanup():
                    logger.warning("Emergency cleanup triggered")
                    self.storage_manager.emergency_cleanup()
                elif self.storage_manager.needs_cleanup():
                    logger.info("Regular cleanup triggered")
                    self.storage_manager.cleanup_old_jobs()
                    self.storage_manager.cleanup_temp_files()
                
                # Wait for next cleanup cycle
                self._stop_event.wait(timeout=self._cleanup_interval)
                
            except Exception as e:
                logger.error(f"Error in background cleanup loop: {e}")
                self._stop_event.wait(timeout=60)  # Wait 1 minute before retrying
        
        logger.info("Background cleanup service loop ended")


# Global instances
_storage_manager: Optional[StorageManager] = None
_resource_manager: Optional[ResourceManager] = None
_cleanup_service: Optional[BackgroundCleanupService] = None


def get_storage_manager() -> StorageManager:
    """Get global storage manager instance."""
    global _storage_manager
    if _storage_manager is None:
        _storage_manager = StorageManager()
    return _storage_manager


def get_resource_manager() -> ResourceManager:
    """Get global resource manager instance."""
    global _resource_manager
    if _resource_manager is None:
        _resource_manager = ResourceManager()
    return _resource_manager


def get_cleanup_service() -> BackgroundCleanupService:
    """Get global cleanup service instance."""
    global _cleanup_service
    if _cleanup_service is None:
        storage_mgr = get_storage_manager()
        resource_mgr = get_resource_manager()
        _cleanup_service = BackgroundCleanupService(storage_mgr, resource_mgr)
    return _cleanup_service


def cleanup_cancelled_job(job_id: str) -> None:
    """
    Clean up resources for a cancelled job.
    
    This function should be called when a job is cancelled to ensure
    proper cleanup of files and model resources.
    """
    logger.info(f"Cleaning up cancelled job {job_id}")
    
    try:
        # Clean up storage
        storage_manager = get_storage_manager()
        bytes_freed = storage_manager.cleanup_job_files(job_id, force=True)
        
        # Clean up model resources
        resource_manager = get_resource_manager()
        resource_manager.cleanup_model_resources(job_id)
        
        logger.info(f"Cancelled job {job_id} cleanup complete: {bytes_freed / 1024**2:.2f} MB freed")
        
    except Exception as e:
        logger.error(f"Error cleaning up cancelled job {job_id}: {e}")


def start_background_cleanup() -> None:
    """Start the background cleanup service."""
    cleanup_service = get_cleanup_service()
    cleanup_service.start()


def stop_background_cleanup(timeout: float = 10.0) -> bool:
    """Stop the background cleanup service."""
    cleanup_service = get_cleanup_service()
    return cleanup_service.stop(timeout)