"""Background tasks for storage management and cleanup."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

from app.storage_manager import get_storage_manager
from app.config import get_settings


logger = logging.getLogger(__name__)


class BackgroundTaskManager:
    """Manages background tasks for storage cleanup and monitoring."""
    
    def __init__(self):
        self.storage_manager = get_storage_manager()
        self.settings = get_settings()
        self._cleanup_task: Optional[asyncio.Task] = None
        self._monitoring_task: Optional[asyncio.Task] = None
        self._running = False
    
    async def start(self):
        """Start background tasks."""
        if self._running:
            return
        
        self._running = True
        
        # Start cleanup task (runs every hour)
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        # Start monitoring task (runs every 15 minutes)
        self._monitoring_task = asyncio.create_task(self._monitoring_loop())
        
        logger.info("Background tasks started")
    
    async def stop(self):
        """Stop background tasks."""
        self._running = False
        
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Background tasks stopped")
    
    async def _cleanup_loop(self):
        """Periodic cleanup of old files."""
        while self._running:
            try:
                # Wait 1 hour between cleanup runs
                await asyncio.sleep(3600)
                
                if not self._running:
                    break
                
                logger.info("Starting automatic cleanup")
                
                # Clean up files older than 24 hours
                result = self.storage_manager.cleanup_old_files(max_age_hours=24)
                
                if result.files_deleted > 0:
                    logger.info(
                        f"Automatic cleanup completed: {result.files_deleted} files deleted, "
                        f"{result.bytes_freed / (1024**2):.1f} MB freed"
                    )
                
                if result.errors:
                    logger.warning(f"Cleanup errors: {result.errors}")
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
                # Continue running despite errors
    
    async def _monitoring_loop(self):
        """Periodic storage monitoring and alerting."""
        while self._running:
            try:
                # Wait 15 minutes between monitoring runs
                await asyncio.sleep(900)
                
                if not self._running:
                    break
                
                # Check storage health
                health = self.storage_manager.check_storage_health()
                
                # Log warnings and critical issues
                if health["status"] == "critical":
                    logger.critical(
                        f"Storage critical: {health['usage_percent']:.1f}% used. "
                        f"Warnings: {health['warnings']}"
                    )
                    
                    # Trigger emergency cleanup if storage is critically low
                    if health["usage_percent"] > 95:
                        logger.warning("Triggering emergency cleanup due to critical storage")
                        result = self.storage_manager.cleanup_old_files(max_age_hours=1)  # More aggressive
                        logger.info(f"Emergency cleanup freed {result.bytes_freed / (1024**2):.1f} MB")
                
                elif health["status"] == "warning":
                    logger.warning(
                        f"Storage warning: {health['usage_percent']:.1f}% used. "
                        f"Warnings: {health['warnings']}"
                    )
                
                # Log storage alerts
                alerts = self.storage_manager.get_storage_alerts()
                for alert in alerts:
                    if alert["level"] == "critical":
                        logger.critical(f"Storage alert: {alert['message']}")
                    elif alert["level"] == "warning":
                        logger.warning(f"Storage alert: {alert['message']}")
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                # Continue running despite errors
    
    async def trigger_cleanup(self, max_age_hours: int = 24) -> dict:
        """Manually trigger cleanup task."""
        try:
            logger.info(f"Manual cleanup triggered (max_age_hours={max_age_hours})")
            result = self.storage_manager.cleanup_old_files(max_age_hours)
            
            return {
                "success": True,
                "files_deleted": result.files_deleted,
                "bytes_freed": result.bytes_freed,
                "directories_removed": result.directories_removed,
                "errors": result.errors
            }
        
        except Exception as e:
            logger.error(f"Manual cleanup failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def get_task_status(self) -> dict:
        """Get status of background tasks."""
        return {
            "running": self._running,
            "cleanup_task_running": self._cleanup_task is not None and not self._cleanup_task.done(),
            "monitoring_task_running": self._monitoring_task is not None and not self._monitoring_task.done(),
            "last_status_check": datetime.now().isoformat()
        }


# Global task manager instance
_task_manager: Optional[BackgroundTaskManager] = None


def get_task_manager() -> BackgroundTaskManager:
    """Get global background task manager instance."""
    global _task_manager
    if _task_manager is None:
        _task_manager = BackgroundTaskManager()
    return _task_manager


async def start_background_tasks():
    """Start background tasks."""
    task_manager = get_task_manager()
    await task_manager.start()


async def stop_background_tasks():
    """Stop background tasks."""
    task_manager = get_task_manager()
    await task_manager.stop()