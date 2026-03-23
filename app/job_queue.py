"""
Job queue processing system for PC Backend AI System.

This module provides:
- Job queue management with priority handling
- Worker coordination and job claiming
- Job lifecycle management
- Background processing coordination
- Queue statistics and monitoring
"""

import asyncio
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Callable, Tuple
from enum import Enum
import uuid

from app.repository import get_job_repository, JobRepository
from app.job_schema import JobMetadata
from app.cleanup import cleanup_cancelled_job, get_resource_manager

logger = logging.getLogger(__name__)


class WorkerStatus(str, Enum):
    """Worker status enumeration."""
    IDLE = "idle"
    PROCESSING = "processing"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class JobWorker:
    """Individual job worker that processes jobs from the queue."""
    
    def __init__(self, worker_id: str, job_processor: Callable[[JobMetadata], Dict[str, Any]]):
        """
        Initialize job worker.
        
        Args:
            worker_id: Unique worker identifier
            job_processor: Function that processes a job and returns results
        """
        self.worker_id = worker_id
        self.job_processor = job_processor
        self.repository = get_job_repository()
        
        self.status = WorkerStatus.IDLE
        self.current_job: Optional[JobMetadata] = None
        self.last_heartbeat = datetime.utcnow()
        self.jobs_processed = 0
        self.total_processing_time = 0.0
        
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
    
    def start(self) -> None:
        """Start the worker thread."""
        if self._thread and self._thread.is_alive():
            logger.warning(f"Worker {self.worker_id} is already running")
            return
        
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._thread.start()
        logger.info(f"Started worker {self.worker_id}")
    
    def stop(self, timeout: float = 30.0) -> bool:
        """
        Stop the worker gracefully.
        
        Args:
            timeout: Maximum time to wait for worker to stop
            
        Returns:
            True if worker stopped cleanly, False if timeout
        """
        if not self._thread or not self._thread.is_alive():
            return True
        
        logger.info(f"Stopping worker {self.worker_id}")
        self.status = WorkerStatus.STOPPING
        self._stop_event.set()
        
        self._thread.join(timeout=timeout)
        
        if self._thread.is_alive():
            logger.error(f"Worker {self.worker_id} did not stop within {timeout}s")
            self.status = WorkerStatus.ERROR
            return False
        
        self.status = WorkerStatus.STOPPED
        logger.info(f"Worker {self.worker_id} stopped")
        return True
    
    def is_alive(self) -> bool:
        """Check if worker thread is alive."""
        return self._thread is not None and self._thread.is_alive()
    
    def get_status(self) -> Dict[str, Any]:
        """Get worker status information."""
        with self._lock:
            return {
                "worker_id": self.worker_id,
                "status": self.status.value,
                "current_job_id": self.current_job.job_id if self.current_job else None,
                "last_heartbeat": self.last_heartbeat.isoformat(),
                "jobs_processed": self.jobs_processed,
                "total_processing_time": self.total_processing_time,
                "average_processing_time": (
                    self.total_processing_time / self.jobs_processed 
                    if self.jobs_processed > 0 else 0
                )
            }
    
    def _worker_loop(self) -> None:
        """Main worker processing loop."""
        logger.info(f"Worker {self.worker_id} started processing loop")
        
        while not self._stop_event.is_set():
            try:
                # Update heartbeat
                with self._lock:
                    self.last_heartbeat = datetime.utcnow()
                
                # Try to claim a job
                job = self.repository.claim_next_job(self.worker_id)
                
                if job is None:
                    # No jobs available, wait and continue
                    self.status = WorkerStatus.IDLE
                    self._stop_event.wait(timeout=1.0)
                    continue
                
                # Process the job
                self._process_job(job)
                
            except Exception as e:
                logger.error(f"Worker {self.worker_id} encountered error: {e}", exc_info=True)
                self.status = WorkerStatus.ERROR
                time.sleep(5.0)  # Wait before retrying
                self.status = WorkerStatus.IDLE
        
        logger.info(f"Worker {self.worker_id} exiting processing loop")
    
    def _process_job(self, job: JobMetadata) -> None:
        """Process a single job."""
        with self._lock:
            self.current_job = job
            self.status = WorkerStatus.PROCESSING
        
        start_time = time.time()
        logger.info(f"Worker {self.worker_id} processing job {job.job_id}")
        
        try:
            # Check for cancellation before starting
            current_job = self.repository.get_job(job.job_id)
            if current_job and current_job.cancel_requested:
                logger.info(f"Job {job.job_id} was cancelled before processing")
                self._handle_job_cancellation(job.job_id, "Job cancelled before processing started")
                return
            
            # Update job status to processing
            self.repository.update_job_status(
                job.job_id,
                "processing",
                progress=0.0,
                current_task="Starting processing"
            )
            
            # Process the job using the provided processor function
            # Check for cancellation periodically during processing
            results = self._process_with_cancellation_checks(job)
            
            # Final cancellation check after processing
            current_job = self.repository.get_job(job.job_id)
            if current_job and current_job.cancel_requested:
                logger.info(f"Job {job.job_id} was cancelled during processing")
                self._handle_job_cancellation(job.job_id, "Job cancelled during processing")
                return
            
            # Check if processing was successful
            if results and results.get("success", False):
                # Mark job as completed only if successful
                self.repository.update_job_status(
                    job.job_id,
                    "completed",
                    progress=100.0,
                    current_task="Processing complete",
                    results=results.get("results")
                )
                
                processing_time = time.time() - start_time
                
                with self._lock:
                    self.jobs_processed += 1
                    self.total_processing_time += processing_time
                
                logger.info(f"Worker {self.worker_id} completed job {job.job_id} in {processing_time:.2f}s")
            else:
                # Processing failed - mark as failed
                error_message = results.get("error", "Processing failed") if results else "Processing failed"
                
                self.repository.update_job_status(
                    job.job_id,
                    "failed",
                    error_message=error_message,
                    error_category="processing_error"
                )
                
                logger.error(f"Worker {self.worker_id} job {job.job_id} failed: {error_message}")
            
        except Exception as e:
            processing_time = time.time() - start_time
            
            # Check if this was a cancellation-related exception
            current_job = self.repository.get_job(job.job_id)
            if current_job and current_job.cancel_requested:
                logger.info(f"Job {job.job_id} processing interrupted by cancellation")
                self._handle_job_cancellation(job.job_id, f"Job cancelled: {str(e)}")
                return
            
            error_message = f"Processing failed: {str(e)}"
            
            logger.error(f"Worker {self.worker_id} failed to process job {job.job_id}: {e}", exc_info=True)
            
            # Mark job as failed
            self.repository.update_job_status(
                job.job_id,
                "failed",
                error_message=error_message,
                error_category="processing_error"
            )
            
        finally:
            with self._lock:
                self.current_job = None
                self.status = WorkerStatus.IDLE
    
    def _process_with_cancellation_checks(self, job: JobMetadata) -> Dict[str, Any]:
        """Process job with periodic cancellation checks."""
        # This is a wrapper around the actual job processor that adds cancellation checks
        
        # Create a cancellation-aware processor wrapper
        def cancellation_aware_processor(job_metadata):
            # Check for cancellation before processing
            current_job = self.repository.get_job(job_metadata.job_id)
            if current_job and current_job.cancel_requested:
                raise RuntimeError("Job was cancelled")
            
            # Call the actual processor
            return self.job_processor(job_metadata)
        
        return cancellation_aware_processor(job)
    
    def _handle_job_cancellation(self, job_id: str, reason: str) -> None:
        """Handle job cancellation with proper cleanup."""
        try:
            # Update job status to cancelled
            self.repository.update_job_status(
                job_id,
                "cancelled",
                error_message=reason,
                error_category="cancellation"
            )
            
            # Perform cleanup
            cleanup_cancelled_job(job_id)
            
            logger.info(f"Job {job_id} cancelled and cleaned up: {reason}")
            
        except Exception as e:
            logger.error(f"Error handling cancellation for job {job_id}: {e}")
            
            # Still try to mark as cancelled even if cleanup fails
            try:
                self.repository.update_job_status(
                    job_id,
                    "cancelled",
                    error_message=f"Cancelled with cleanup error: {str(e)}",
                    error_category="cancellation_error"
                )
            except Exception as e2:
                logger.error(f"Failed to mark job {job_id} as cancelled: {e2}")


class JobQueue:
    """
    Job queue manager that coordinates workers and manages job processing.
    """
    
    def __init__(self, max_workers: int = 1):
        """
        Initialize job queue.
        
        Args:
            max_workers: Maximum number of concurrent workers
        """
        self.max_workers = max_workers
        self.repository = get_job_repository()
        
        self.workers: Dict[str, JobWorker] = {}
        self.job_processor: Optional[Callable[[JobMetadata], Dict[str, Any]]] = None
        
        self._lock = threading.Lock()
        self._cleanup_thread: Optional[threading.Thread] = None
        self._cleanup_stop_event = threading.Event()
        
        logger.info(f"Initialized job queue with max {max_workers} workers")
    
    def set_job_processor(self, processor: Callable[[JobMetadata], Dict[str, Any]]) -> None:
        """Set the job processing function."""
        self.job_processor = processor
        logger.info("Job processor function set")
    
    def start(self) -> None:
        """Start the job queue and workers."""
        if self.job_processor is None:
            raise ValueError("Job processor must be set before starting queue")
        
        with self._lock:
            # Start workers
            for i in range(self.max_workers):
                worker_id = f"worker-{i+1}-{uuid.uuid4().hex[:8]}"
                worker = JobWorker(worker_id, self.job_processor)
                self.workers[worker_id] = worker
                worker.start()
            
            # Start cleanup thread
            self._cleanup_stop_event.clear()
            self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
            self._cleanup_thread.start()
        
        logger.info(f"Started job queue with {len(self.workers)} workers")
    
    def stop(self, timeout: float = 30.0) -> bool:
        """
        Stop the job queue and all workers.
        
        Args:
            timeout: Maximum time to wait for workers to stop
            
        Returns:
            True if all workers stopped cleanly
        """
        logger.info("Stopping job queue")
        
        with self._lock:
            # Stop cleanup thread
            if self._cleanup_thread:
                self._cleanup_stop_event.set()
                self._cleanup_thread.join(timeout=5.0)
            
            # Stop all workers
            all_stopped = True
            for worker in self.workers.values():
                if not worker.stop(timeout=timeout / len(self.workers)):
                    all_stopped = False
            
            self.workers.clear()
        
        logger.info(f"Job queue stopped ({'cleanly' if all_stopped else 'with errors'})")
        return all_stopped
    
    def get_queue_status(self) -> Dict[str, Any]:
        """Get comprehensive queue status."""
        with self._lock:
            worker_statuses = [worker.get_status() for worker in self.workers.values()]
        
        # Get job statistics
        stats = self.repository.get_job_statistics()
        
        # Calculate queue metrics
        active_workers = sum(1 for w in worker_statuses if w["status"] == "processing")
        idle_workers = sum(1 for w in worker_statuses if w["status"] == "idle")
        
        return {
            "queue_stats": stats,
            "worker_count": len(worker_statuses),
            "active_workers": active_workers,
            "idle_workers": idle_workers,
            "workers": worker_statuses,
            "max_workers": self.max_workers
        }
    
    def submit_job(
        self,
        device_id: str,
        comic_folders: List[Dict[str, Any]],
        processing_options: Dict[str, Any],
        idempotency_key: Optional[str] = None,
        priority: int = 0
    ) -> Tuple[JobMetadata, bool]:
        """
        Submit a new job to the queue.
        
        Returns:
            Tuple of (JobMetadata, is_duplicate)
        """
        return self.repository.create_job(
            device_id=device_id,
            comic_folders=comic_folders,
            processing_options=processing_options,
            idempotency_key=idempotency_key,
            priority=priority
        )
    
    def cancel_job(self, job_id: str, reason: str = "user_requested") -> bool:
        """Cancel a job."""
        return self.repository.cancel_job(job_id, reason)
    
    def get_job(self, job_id: str) -> Optional[JobMetadata]:
        """Get job by ID."""
        return self.repository.get_job(job_id)
    
    def list_jobs(
        self,
        device_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[JobMetadata]:
        """List jobs with filtering."""
        return self.repository.list_jobs(device_id, status_filter, limit, offset)
    
    def _cleanup_loop(self) -> None:
        """Background cleanup loop."""
        logger.info("Started job queue cleanup loop")
        
        while not self._cleanup_stop_event.is_set():
            try:
                # Clean up old jobs (every hour)
                if datetime.utcnow().minute == 0:
                    deleted_count = self.repository.cleanup_old_jobs(days_old=7)
                    if deleted_count > 0:
                        logger.info(f"Cleaned up {deleted_count} old jobs")
                
                # Check worker health
                self._check_worker_health()
                
                # Wait before next cleanup cycle
                self._cleanup_stop_event.wait(timeout=60.0)
                
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}", exc_info=True)
                self._cleanup_stop_event.wait(timeout=60.0)
        
        logger.info("Job queue cleanup loop stopped")
    
    def _check_worker_health(self) -> None:
        """Check worker health and restart if needed."""
        with self._lock:
            unhealthy_workers = []
            
            for worker_id, worker in self.workers.items():
                if not worker.is_alive():
                    logger.warning(f"Worker {worker_id} is not alive")
                    unhealthy_workers.append(worker_id)
                elif worker.status == WorkerStatus.ERROR:
                    logger.warning(f"Worker {worker_id} is in error state")
                    unhealthy_workers.append(worker_id)
                elif (datetime.utcnow() - worker.last_heartbeat).total_seconds() > 300:
                    logger.warning(f"Worker {worker_id} heartbeat timeout")
                    unhealthy_workers.append(worker_id)
            
            # Restart unhealthy workers
            for worker_id in unhealthy_workers:
                logger.info(f"Restarting unhealthy worker {worker_id}")
                old_worker = self.workers[worker_id]
                old_worker.stop(timeout=10.0)
                
                # Create new worker with same processor
                new_worker = JobWorker(worker_id, self.job_processor)
                self.workers[worker_id] = new_worker
                new_worker.start()


# Global job queue instance
_job_queue: Optional[JobQueue] = None


def get_job_queue() -> JobQueue:
    """Get global job queue instance."""
    global _job_queue
    if _job_queue is None:
        _job_queue = JobQueue()
    return _job_queue


def init_job_queue(max_workers: int = 1) -> JobQueue:
    """Initialize job queue with specified worker count."""
    global _job_queue
    _job_queue = JobQueue(max_workers)
    return _job_queue