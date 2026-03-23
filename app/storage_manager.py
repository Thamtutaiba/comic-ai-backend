"""Storage management and cleanup functionality."""

import os
import shutil
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

from app.config import get_settings


logger = logging.getLogger(__name__)


@dataclass
class StorageInfo:
    """Storage usage information."""
    used_bytes: int
    used_gb: float
    available_gb: float
    max_gb: float
    temp_files_count: int
    upload_sessions_count: int
    old_files_count: int


@dataclass
class CleanupResult:
    """Result of cleanup operation."""
    files_deleted: int
    bytes_freed: int
    directories_removed: int
    errors: List[str]


class StorageManager:
    """Manages storage usage, cleanup, and monitoring."""
    
    def __init__(self):
        self.settings = get_settings()
        self.temp_dir = Path(self.settings.temp_dir)
        self.max_storage_bytes = self.settings.max_storage_gb * (1024 ** 3)
        
    def get_storage_info(self) -> StorageInfo:
        """Get comprehensive storage usage information."""
        if not self.temp_dir.exists():
            return StorageInfo(
                used_bytes=0,
                used_gb=0.0,
                available_gb=self.settings.max_storage_gb,
                max_gb=self.settings.max_storage_gb,
                temp_files_count=0,
                upload_sessions_count=0,
                old_files_count=0
            )
        
        # Calculate used space
        used_bytes = 0
        temp_files_count = 0
        upload_sessions_count = 0
        old_files_count = 0
        
        # Count files in uploads directory
        uploads_dir = self.temp_dir / "uploads"
        if uploads_dir.exists():
            for session_dir in uploads_dir.iterdir():
                if session_dir.is_dir():
                    upload_sessions_count += 1
                    for file_path in session_dir.rglob('*'):
                        if file_path.is_file():
                            try:
                                file_size = file_path.stat().st_size
                                used_bytes += file_size
                                temp_files_count += 1
                                
                                # Check if file is old (older than 24 hours)
                                file_age = datetime.now() - datetime.fromtimestamp(file_path.stat().st_mtime)
                                if file_age > timedelta(hours=24):
                                    old_files_count += 1
                            except (OSError, FileNotFoundError):
                                # File might have been deleted, skip
                                continue
        
        # Count other temp files
        for file_path in self.temp_dir.rglob('*'):
            if file_path.is_file() and not file_path.is_relative_to(uploads_dir):
                try:
                    used_bytes += file_path.stat().st_size
                    temp_files_count += 1
                    
                    # Check if file is old
                    file_age = datetime.now() - datetime.fromtimestamp(file_path.stat().st_mtime)
                    if file_age > timedelta(hours=24):
                        old_files_count += 1
                except (OSError, FileNotFoundError):
                    continue
        
        used_gb = used_bytes / (1024 ** 3)
        available_gb = max(0, self.settings.max_storage_gb - used_gb)
        
        return StorageInfo(
            used_bytes=used_bytes,
            used_gb=round(used_gb, 2),
            available_gb=round(available_gb, 2),
            max_gb=self.settings.max_storage_gb,
            temp_files_count=temp_files_count,
            upload_sessions_count=upload_sessions_count,
            old_files_count=old_files_count
        )
    
    def cleanup_old_files(self, max_age_hours: int = 24) -> CleanupResult:
        """Clean up files older than specified age."""
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        
        files_deleted = 0
        bytes_freed = 0
        directories_removed = 0
        errors = []
        
        if not self.temp_dir.exists():
            return CleanupResult(files_deleted, bytes_freed, directories_removed, errors)
        
        # Clean up old upload sessions
        uploads_dir = self.temp_dir / "uploads"
        if uploads_dir.exists():
            for session_dir in uploads_dir.iterdir():
                if not session_dir.is_dir():
                    continue
                
                try:
                    # Check if session directory is old
                    dir_mtime = datetime.fromtimestamp(session_dir.stat().st_mtime)
                    if dir_mtime < cutoff_time:
                        # Calculate size before deletion
                        session_size = sum(f.stat().st_size for f in session_dir.rglob('*') if f.is_file())
                        session_files = sum(1 for f in session_dir.rglob('*') if f.is_file())
                        
                        # Remove entire session directory
                        shutil.rmtree(session_dir)
                        
                        files_deleted += session_files
                        bytes_freed += session_size
                        directories_removed += 1
                        
                        logger.info(f"Cleaned up old upload session: {session_dir.name}")
                
                except Exception as e:
                    error_msg = f"Failed to cleanup session {session_dir.name}: {str(e)}"
                    errors.append(error_msg)
                    logger.error(error_msg)
        
        # Clean up other old temp files
        for file_path in self.temp_dir.rglob('*'):
            if file_path.is_file() and uploads_dir.exists() and not file_path.is_relative_to(uploads_dir):
                try:
                    file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                    if file_mtime < cutoff_time:
                        file_size = file_path.stat().st_size
                        file_path.unlink()
                        
                        files_deleted += 1
                        bytes_freed += file_size
                        
                        logger.info(f"Cleaned up old temp file: {file_path}")
                
                except Exception as e:
                    error_msg = f"Failed to cleanup file {file_path}: {str(e)}"
                    errors.append(error_msg)
                    logger.error(error_msg)
        
        # Remove empty directories
        self._remove_empty_directories(self.temp_dir)
        
        logger.info(f"Cleanup completed: {files_deleted} files deleted, {bytes_freed} bytes freed")
        
        return CleanupResult(files_deleted, bytes_freed, directories_removed, errors)
    
    def cleanup_upload_session(self, upload_id: str) -> CleanupResult:
        """Clean up specific upload session."""
        session_dir = self.temp_dir / "uploads" / upload_id
        
        if not session_dir.exists():
            return CleanupResult(0, 0, 0, [f"Upload session {upload_id} not found"])
        
        try:
            # Calculate size before deletion
            session_size = sum(f.stat().st_size for f in session_dir.rglob('*') if f.is_file())
            session_files = sum(1 for f in session_dir.rglob('*') if f.is_file())
            
            # Remove session directory
            shutil.rmtree(session_dir)
            
            logger.info(f"Cleaned up upload session: {upload_id}")
            
            return CleanupResult(session_files, session_size, 1, [])
        
        except Exception as e:
            error_msg = f"Failed to cleanup upload session {upload_id}: {str(e)}"
            logger.error(error_msg)
            return CleanupResult(0, 0, 0, [error_msg])
    
    def cleanup_job_files(self, job_id: str) -> CleanupResult:
        """Clean up all files associated with a job."""
        files_deleted = 0
        bytes_freed = 0
        directories_removed = 0
        errors = []
        
        # Clean up upload sessions for this job
        uploads_dir = self.temp_dir / "uploads"
        if uploads_dir.exists():
            for session_dir in uploads_dir.iterdir():
                if not session_dir.is_dir():
                    continue
                
                # Check if this session belongs to the job
                # This would require storing job_id in session metadata
                # For now, we'll use a naming convention or metadata file
                metadata_file = session_dir / "session_metadata.json"
                if metadata_file.exists():
                    try:
                        import json
                        with open(metadata_file, 'r') as f:
                            metadata = json.load(f)
                        
                        if metadata.get('job_id') == job_id:
                            result = self.cleanup_upload_session(session_dir.name)
                            files_deleted += result.files_deleted
                            bytes_freed += result.bytes_freed
                            directories_removed += result.directories_removed
                            errors.extend(result.errors)
                    
                    except Exception as e:
                        error_msg = f"Failed to read session metadata for {session_dir.name}: {str(e)}"
                        errors.append(error_msg)
                        logger.error(error_msg)
        
        # Clean up other job-related files
        job_temp_dir = self.temp_dir / "jobs" / job_id
        if job_temp_dir.exists():
            try:
                job_size = sum(f.stat().st_size for f in job_temp_dir.rglob('*') if f.is_file())
                job_files = sum(1 for f in job_temp_dir.rglob('*') if f.is_file())
                
                shutil.rmtree(job_temp_dir)
                
                files_deleted += job_files
                bytes_freed += job_size
                directories_removed += 1
                
                logger.info(f"Cleaned up job files: {job_id}")
            
            except Exception as e:
                error_msg = f"Failed to cleanup job files {job_id}: {str(e)}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        return CleanupResult(files_deleted, bytes_freed, directories_removed, errors)
    
    def force_cleanup_all(self) -> CleanupResult:
        """Force cleanup of all temporary files (emergency cleanup)."""
        files_deleted = 0
        bytes_freed = 0
        directories_removed = 0
        errors = []
        
        if not self.temp_dir.exists():
            return CleanupResult(files_deleted, bytes_freed, directories_removed, errors)
        
        try:
            # Calculate total size before deletion
            total_size = sum(f.stat().st_size for f in self.temp_dir.rglob('*') if f.is_file())
            total_files = sum(1 for f in self.temp_dir.rglob('*') if f.is_file())
            
            # Remove entire temp directory
            shutil.rmtree(self.temp_dir)
            
            # Recreate temp directory
            self.temp_dir.mkdir(parents=True, exist_ok=True)
            
            files_deleted = total_files
            bytes_freed = total_size
            directories_removed = 1
            
            logger.warning(f"Force cleanup completed: {files_deleted} files deleted, {bytes_freed} bytes freed")
        
        except Exception as e:
            error_msg = f"Failed to force cleanup: {str(e)}"
            errors.append(error_msg)
            logger.error(error_msg)
        
        return CleanupResult(files_deleted, bytes_freed, directories_removed, errors)
    
    def check_storage_health(self) -> Dict[str, any]:
        """Check storage health and return recommendations."""
        storage_info = self.get_storage_info()
        
        health_status = "healthy"
        warnings = []
        recommendations = []
        
        # Check storage usage
        usage_percent = (storage_info.used_gb / storage_info.max_gb) * 100
        
        if usage_percent > 90:
            health_status = "critical"
            warnings.append(f"Storage usage critical: {usage_percent:.1f}%")
            recommendations.append("Immediate cleanup required")
        elif usage_percent > 75:
            health_status = "warning"
            warnings.append(f"Storage usage high: {usage_percent:.1f}%")
            recommendations.append("Consider cleanup of old files")
        
        # Check for old files
        if storage_info.old_files_count > 100:
            warnings.append(f"Many old files detected: {storage_info.old_files_count}")
            recommendations.append("Run automatic cleanup")
        
        # Check for abandoned upload sessions
        if storage_info.upload_sessions_count > 50:
            warnings.append(f"Many upload sessions: {storage_info.upload_sessions_count}")
            recommendations.append("Check for abandoned upload sessions")
        
        return {
            "status": health_status,
            "usage_percent": round(usage_percent, 1),
            "storage_info": storage_info,
            "warnings": warnings,
            "recommendations": recommendations,
            "last_checked": datetime.now().isoformat()
        }
    
    def _remove_empty_directories(self, directory: Path) -> None:
        """Recursively remove empty directories."""
        try:
            for item in directory.iterdir():
                if item.is_dir():
                    self._remove_empty_directories(item)
                    try:
                        item.rmdir()  # Remove if empty
                    except OSError:
                        pass  # Directory not empty, skip
        except (OSError, FileNotFoundError):
            pass  # Directory might have been deleted, skip
    
    def get_storage_alerts(self) -> List[Dict[str, any]]:
        """Get storage-related alerts that need attention."""
        alerts = []
        health = self.check_storage_health()
        
        if health["status"] == "critical":
            alerts.append({
                "level": "critical",
                "message": "Storage space critically low",
                "action_required": "Immediate cleanup needed",
                "details": health["warnings"]
            })
        
        elif health["status"] == "warning":
            alerts.append({
                "level": "warning", 
                "message": "Storage space running low",
                "action_required": "Consider cleanup",
                "details": health["warnings"]
            })
        
        # Check for very old files
        storage_info = health["storage_info"]
        if storage_info.old_files_count > 0:
            alerts.append({
                "level": "info",
                "message": f"{storage_info.old_files_count} old files can be cleaned up",
                "action_required": "Run cleanup to free space",
                "details": ["Files older than 24 hours detected"]
            })
        
        return alerts
    
    def cleanup_orphaned_files(self) -> int:
        """Clean up orphaned files not associated with any active job or upload session."""
        files_cleaned = 0
        
        if not self.temp_dir.exists():
            return files_cleaned
        
        try:
            # Get list of active upload sessions from database
            from app.repository import get_job_repository
            job_repository = get_job_repository()
            
            # Get all active jobs
            active_jobs = job_repository.list_jobs()
            active_job_ids = {job.job_id for job in active_jobs}
            
            # Get upload session IDs from active jobs
            active_upload_ids = set()
            for job in active_jobs:
                if job.comic_folders:
                    for folder in job.comic_folders:
                        if isinstance(folder, dict) and folder.get("path", "").startswith("upload://"):
                            upload_id = folder["path"].replace("upload://", "")
                            active_upload_ids.add(upload_id)
            
            # Clean up orphaned upload sessions
            uploads_dir = self.temp_dir / "uploads"
            if uploads_dir.exists():
                for session_dir in uploads_dir.iterdir():
                    if session_dir.is_dir() and session_dir.name not in active_upload_ids:
                        try:
                            # Check if session is old enough to be considered orphaned (1 hour)
                            dir_mtime = datetime.fromtimestamp(session_dir.stat().st_mtime)
                            if datetime.now() - dir_mtime > timedelta(hours=1):
                                session_files = sum(1 for f in session_dir.rglob('*') if f.is_file())
                                shutil.rmtree(session_dir)
                                files_cleaned += session_files
                                logger.info(f"Cleaned up orphaned upload session: {session_dir.name}")
                        except Exception as e:
                            logger.warning(f"Failed to cleanup orphaned session {session_dir.name}: {e}")
            
            # Clean up orphaned job directories
            jobs_dir = self.temp_dir / "jobs"
            if jobs_dir.exists():
                for job_dir in jobs_dir.iterdir():
                    if job_dir.is_dir() and job_dir.name not in active_job_ids:
                        try:
                            # Check if job directory is old enough (1 hour)
                            dir_mtime = datetime.fromtimestamp(job_dir.stat().st_mtime)
                            if datetime.now() - dir_mtime > timedelta(hours=1):
                                job_files = sum(1 for f in job_dir.rglob('*') if f.is_file())
                                shutil.rmtree(job_dir)
                                files_cleaned += job_files
                                logger.info(f"Cleaned up orphaned job directory: {job_dir.name}")
                        except Exception as e:
                            logger.warning(f"Failed to cleanup orphaned job dir {job_dir.name}: {e}")
            
            logger.info(f"Orphaned files cleanup completed: {files_cleaned} files cleaned")
            
        except Exception as e:
            logger.error(f"Error during orphaned files cleanup: {e}")
        
        return files_cleaned


# Global storage manager instance
_storage_manager = None


def get_storage_manager() -> StorageManager:
    """Get global storage manager instance."""
    global _storage_manager
    if _storage_manager is None:
        _storage_manager = StorageManager()
    return _storage_manager