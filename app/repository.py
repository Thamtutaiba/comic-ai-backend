"""
Repository layer for PC Backend AI System.

This module provides:
- Core repository functions for job management
- Event logging and replay functionality
- Idempotent job creation with deduplication
- Atomic worker job claiming
- Job status and progress updates
"""

import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import logging
import sqlite3

from app.database import get_database_manager
from app.job_schema import JobMetadata, JobSchemaMigrator, FolderHasher
from app.schemas import JobStatus

logger = logging.getLogger(__name__)


class JobRepository:
    """Repository for job management with database persistence."""
    
    def __init__(self):
        self.db = get_database_manager()
        self._event_sequence = 0
    
    @staticmethod
    def _json_serializer(obj):
        """Custom JSON serializer for objects not serializable by default json code."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        if hasattr(obj, 'value'):  # Handle enums
            return obj.value
        raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")
    
    def create_job(
        self,
        device_id: str,
        comic_folders: List[Dict[str, Any]],
        processing_options: Dict[str, Any],
        idempotency_key: Optional[str] = None,
        priority: int = 0
    ) -> Tuple[JobMetadata, bool]:
        """
        Create a new job with idempotency and deduplication checks.
        
        Returns:
            Tuple of (JobMetadata, is_duplicate)
            - is_duplicate=True if returning existing job due to idempotency
        """
        with self.db.transaction() as conn:
            # Check idempotency first
            if idempotency_key:
                existing_job = self._check_idempotency(conn, idempotency_key, device_id)
                if existing_job:
                    logger.info(f"Returning existing job {existing_job.job_id} for idempotency key {idempotency_key}")
                    return existing_job, True
            
            # Generate folder hashes
            folder_hashes = []
            for folder in comic_folders:
                folder_hash = FolderHasher.generate_folder_hash(
                    folder.get("name", "unknown"),
                    folder.get("image_count", 0),
                    folder.get("total_size_bytes", 0)
                )
                folder_hashes.append(folder_hash)
                folder["folder_hash"] = folder_hash
            
            # Generate batch hash
            batch_hash = FolderHasher.generate_batch_hash(folder_hashes)
            
            # Check for exact batch duplicate
            existing_batch_job = self._check_batch_duplicate(conn, batch_hash, device_id)
            if existing_batch_job:
                logger.info(f"Returning existing job {existing_batch_job.job_id} for batch hash {batch_hash}")
                return existing_batch_job, True
            
            # Create new job
            job_id = str(uuid.uuid4())
            now = datetime.utcnow()
            
            job_data = {
                "schema_version": "1.1",
                "job_id": job_id,
                "device_id": device_id,
                "created_at": now,
                "updated_at": now,
                "status": "queued",
                "comic_folders": comic_folders,
                "processing_options": processing_options,
                "priority": priority,
                "idempotency_key": idempotency_key,
                "folder_hashes": folder_hashes,
                "batch_hash": batch_hash
            }
            
            job = JobMetadata(**job_data)
            
            # Insert job into database
            self._insert_job(conn, job)
            
            # Insert comic folders
            self._insert_comic_folders(conn, job_id, comic_folders)
            
            # Log job creation event
            self.append_event(job_id, "job.created", {
                "device_id": device_id,
                "priority": priority,
                "folder_count": len(comic_folders),
                "batch_hash": batch_hash
            }, device_id, conn)
            
            logger.info(f"Created new job {job_id} for device {device_id}")
            return job, False
    
    def get_job(self, job_id: str) -> Optional[JobMetadata]:
        """Get job by ID."""
        with self.db.get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM jobs WHERE id = ?
            """, (job_id,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            return self._row_to_job_metadata(row)
    
    def list_jobs(
        self,
        device_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
        exclude_cancelled: bool = True
    ) -> List[JobMetadata]:
        """List jobs with optional filtering and pagination."""
        with self.db.get_connection() as conn:
            query = "SELECT * FROM jobs WHERE 1=1"
            params = []
            
            if device_id:
                query += " AND device_id = ?"
                params.append(device_id)
            
            if status_filter:
                query += " AND status = ?"
                params.append(status_filter)
            elif exclude_cancelled:
                # By default, exclude cancelled jobs from the list
                query += " AND status != 'cancelled'"
            
            query += " ORDER BY priority DESC, created_at ASC"
            
            if limit:
                query += " LIMIT ? OFFSET ?"
                params.extend([limit, offset])
            
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            
            return [self._row_to_job_metadata(row) for row in rows]
    
    def claim_next_job(self, worker_id: str) -> Optional[JobMetadata]:
        """
        Atomically claim the next available job for processing.
        
        Returns the claimed job or None if no jobs available.
        """
        with self.db.transaction() as conn:
            # Find next available job
            cursor = conn.execute("""
                SELECT * FROM jobs 
                WHERE status = 'queued' 
                  AND cancel_requested = FALSE
                  AND (claimed_at IS NULL OR claimed_at < datetime('now', '-5 minutes'))
                ORDER BY priority DESC, created_at ASC
                LIMIT 1
            """)
            
            row = cursor.fetchone()
            if not row:
                return None
            
            job_id = row['id']
            now = datetime.utcnow()
            
            # Claim the job
            conn.execute("""
                UPDATE jobs 
                SET claimed_at = ?, claimed_by = ?, status = 'processing', started_at = ?, updated_at = ?
                WHERE id = ? AND status = 'queued'
            """, (now, worker_id, now, now, job_id))
            
            # Verify we actually claimed it (handle race conditions)
            if conn.total_changes == 0:
                return None
            
            # Log claim event
            self.append_event(job_id, "job.claimed", {
                "worker_id": worker_id,
                "claimed_at": now.isoformat()
            }, conn=conn)
            
            # Get updated job
            job = self.get_job(job_id)
            logger.info(f"Worker {worker_id} claimed job {job_id}")
            return job
    
    def update_job_status(
        self,
        job_id: str,
        status: str,
        progress: Optional[float] = None,
        current_task: Optional[str] = None,
        error_message: Optional[str] = None,
        error_category: Optional[str] = None,
        results: Optional[Dict[str, Any]] = None,
        custom_metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Update job status and progress with event logging."""
        with self.db.transaction() as conn:
            # Get current job for comparison
            current_job = self.get_job(job_id)
            if not current_job:
                return False
            
            # Prepare update data
            update_fields = []
            update_params = []
            
            # Only update status if provided
            if status is not None:
                update_fields.append("status = ?")
                update_params.append(status)
            
            update_fields.append("updated_at = ?")
            update_params.append(datetime.utcnow())
            
            if progress is not None:
                # Ensure progress is float and clamped to 0-100
                try:
                    progress_float = float(progress)
                    progress_clamped = max(0.0, min(100.0, progress_float))
                    update_fields.append("progress = ?")
                    update_params.append(progress_clamped)
                except (ValueError, TypeError) as e:
                    logger.error(f"Invalid progress value for job {job_id}: {progress} - {e}")
                    # Don't update progress if invalid
            
            if current_task is not None:
                update_fields.append("current_task = ?")
                update_params.append(current_task)
            
            if error_message is not None:
                update_fields.append("error_message = ?")
                update_params.append(error_message)
            
            if error_category is not None:
                update_fields.append("error_category = ?")
                update_params.append(error_category)
            
            if results is not None:
                update_fields.append("results = ?")
                # Use custom encoder to handle datetime objects
                update_params.append(json.dumps(results, default=self._json_serializer))
            
            if custom_metadata is not None:
                update_fields.append("custom_metadata = ?")
                update_params.append(json.dumps(custom_metadata, default=self._json_serializer))
            
            # Set completion timestamp for terminal states
            if status in ["completed", "failed", "cancelled"]:
                update_fields.append("completed_at = ?")
                update_params.append(datetime.utcnow())
            
            # Update job
            query = f"UPDATE jobs SET {', '.join(update_fields)} WHERE id = ?"
            update_params.append(job_id)
            
            conn.execute(query, update_params)
            
            if conn.total_changes == 0:
                return False
            
            # Log status change event
            event_data = {
                "old_status": current_job.status,
                "new_status": status or current_job.status
            }
            
            if progress is not None:
                try:
                    event_data["progress"] = float(progress)
                except (ValueError, TypeError):
                    event_data["progress"] = 0.0
            if current_task:
                event_data["current_task"] = current_task
            if error_message:
                event_data["error_message"] = error_message
            if error_category:
                event_data["error_category"] = error_category
            
            event_type = f"job.{status}" if status else "job.progress_updated"
            self.append_event(job_id, event_type, event_data, current_job.device_id, conn)
            
            logger.info(f"Updated job {job_id}: {current_job.status} -> {status or 'same'}, progress: {progress}")
            return True
    
    def cancel_job(self, job_id: str, reason: str = "user_requested") -> bool:
        """Request job cancellation (soft cancellation)."""
        with self.db.transaction() as conn:
            # Get current job status within the transaction
            cursor = conn.execute("""
                SELECT id, status, device_id FROM jobs WHERE id = ?
            """, (job_id,))
            row = cursor.fetchone()
            
            if not row:
                return False
            
            current_status = row['status']
            device_id = row['device_id']
            
            # Only allow cancellation of queued or processing jobs
            if current_status not in ["queued", "processing"]:
                return False
            
            now = datetime.utcnow()
            
            # Set cancellation flag
            conn.execute("""
                UPDATE jobs 
                SET cancel_requested = TRUE, cancel_reason = ?, updated_at = ?
                WHERE id = ?
            """, (reason, now, job_id))
            
            # If job is queued, immediately mark as cancelled
            if current_status == "queued":
                conn.execute("""
                    UPDATE jobs 
                    SET status = 'cancelled', completed_at = ?
                    WHERE id = ?
                """, (now, job_id))
            
            # Log cancellation event
            self.append_event(job_id, "job.cancel_requested", {
                "reason": reason,
                "previous_status": current_status
            }, device_id, conn)
            
            logger.info(f"Requested cancellation for job {job_id}: {reason}")
            return True
    
    def append_event(
        self,
        job_id: str,
        event_type: str,
        event_data: Dict[str, Any],
        device_id: Optional[str] = None,
        conn: Optional[sqlite3.Connection] = None
    ) -> int:
        """Append event to job event log for WebSocket replay and broadcast."""
        def _append_event_impl(connection):
            # Get next sequence number
            cursor = connection.execute("SELECT COALESCE(MAX(sequence_number), 0) + 1 FROM job_events")
            sequence_number = cursor.fetchone()[0]
            
            # Insert event
            cursor = connection.execute("""
                INSERT INTO job_events (job_id, device_id, event_type, event_data, sequence_number)
                VALUES (?, ?, ?, ?, ?)
            """, (job_id, device_id, event_type, json.dumps(event_data), sequence_number))
            
            event_id = cursor.lastrowid
            logger.debug(f"Logged event {event_type} for job {job_id} (seq: {sequence_number}, id: {event_id})")
            
            return event_id, sequence_number
        
        if conn is not None:
            # Use existing connection (already in transaction)
            event_id, sequence_number = _append_event_impl(conn)
        else:
            # Create new transaction
            with self.db.transaction() as connection:
                event_id, sequence_number = _append_event_impl(connection)
        
        # After DB commit, broadcast to WebSocket clients
        # Import here to avoid circular imports
        from app.websocket import connection_manager
        
        # Schedule broadcast (non-blocking) - ensure event is in DB first
        import asyncio
        try:
            loop = asyncio.get_running_loop()
            # Add sequence_number to event_data for WebSocket delivery
            broadcast_data = event_data.copy()
            broadcast_data["sequence_number"] = sequence_number
            broadcast_data["event_id"] = event_id
            
            # Create task to broadcast event asynchronously
            task = loop.create_task(connection_manager.broadcast_event(
                job_id=job_id,
                event_type=event_type,
                event_data=broadcast_data,
                device_id=device_id
            ))
            # Add done callback to handle any exceptions
            task.add_done_callback(lambda t: logger.debug(f"Broadcast task completed for job {job_id}") if not t.exception() else logger.warning(f"Broadcast task failed: {t.exception()}"))
            
        except RuntimeError as e:
            # No event loop running (called from worker thread), use thread-safe approach
            logger.debug(f"No running event loop for WebSocket broadcast: {e}")
            try:
                import threading
                
                # Prepare broadcast data before thread
                broadcast_data = event_data.copy()
                broadcast_data["sequence_number"] = sequence_number
                broadcast_data["event_id"] = event_id
                
                def broadcast_in_thread():
                    try:
                        # Create new event loop for this thread
                        new_loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(new_loop)
                        try:
                            # Run the coroutine to completion
                            new_loop.run_until_complete(connection_manager.broadcast_event(
                                job_id=job_id,
                                event_type=event_type,
                                event_data=broadcast_data,
                                device_id=device_id
                            ))
                            logger.debug(f"Broadcast completed in thread for job {job_id}")
                        finally:
                            # Always close the loop
                            new_loop.close()
                    except Exception as thread_error:
                        logger.warning(f"Failed to broadcast event in thread: {thread_error}")
                
                # Start broadcast in background thread (daemon so it doesn't block shutdown)
                broadcast_thread = threading.Thread(target=broadcast_in_thread, daemon=True)
                broadcast_thread.start()
                
            except Exception as fallback_error:
                logger.warning(f"Failed to broadcast event (fallback): {fallback_error}")
        except Exception as broadcast_error:
            logger.warning(f"Failed to broadcast event: {broadcast_error}")
        
        return event_id
    
    def get_events_since(
        self,
        sequence_number: int,
        device_id: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get events since sequence number for WebSocket catch-up with device ownership filter."""
        with self.db.get_connection() as conn:
            if device_id:
                # CRITICAL: Filter by device ownership to prevent cross-device data leakage
                query = """
                    SELECT e.* FROM job_events e 
                    JOIN jobs j ON j.id = e.job_id 
                    WHERE e.sequence_number > ? 
                      AND j.device_id = ?
                    ORDER BY e.sequence_number ASC 
                    LIMIT ?
                """
                params = [sequence_number, device_id, limit]
            else:
                # No device filter - return all events (for testing and admin purposes)
                query = """
                    SELECT * FROM job_events 
                    WHERE sequence_number > ?
                    ORDER BY sequence_number ASC 
                    LIMIT ?
                """
                params = [sequence_number, limit]
            
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            
            events = []
            for row in rows:
                event = {
                    "id": row["id"],
                    "job_id": row["job_id"],
                    "device_id": row["device_id"],
                    "event_type": row["event_type"],
                    "event_data": json.loads(row["event_data"]) if row["event_data"] else {},
                    "sequence_number": row["sequence_number"],
                    "created_at": row["created_at"]
                }
                events.append(event)
            
            return events
    
    def cleanup_old_jobs(self, days_old: int = 7) -> int:
        """Clean up old completed jobs and their events."""
        with self.db.transaction() as conn:
            cutoff_date = datetime.utcnow() - timedelta(days=days_old)
            
            # Get job IDs to delete
            cursor = conn.execute("""
                SELECT id FROM jobs 
                WHERE status IN ('completed', 'failed', 'cancelled')
                  AND completed_at < ?
            """, (cutoff_date,))
            
            job_ids = [row['id'] for row in cursor.fetchall()]
            
            if not job_ids:
                return 0
            
            # Delete jobs (cascading deletes will handle related tables)
            placeholders = ','.join('?' * len(job_ids))
            conn.execute(f"DELETE FROM jobs WHERE id IN ({placeholders})", job_ids)
            
            deleted_count = conn.total_changes
            logger.info(f"Cleaned up {deleted_count} old jobs")
            return deleted_count
    
    def get_duplicate_analysis(self, job_id: str) -> Dict[str, Any]:
        """Get detailed duplicate analysis for a job."""
        job = self.get_job(job_id)
        if not job:
            return {"error": "Job not found"}
        
        # For now, return basic info - can be enhanced later
        return {
            "job_id": job_id,
            "batch_hash": job.batch_hash,
            "folder_hashes": job.folder_hashes,
            "folder_overlaps": [],  # TODO: Implement overlap detection
            "batch_duplicate": None,  # TODO: Implement batch duplicate detection
            "is_duplicate": job.duplicate_of is not None,
            "duplicate_of": job.duplicate_of
        }
    
    def store_job_results(self, job_id: str, results: Any) -> bool:
        """
        Store analysis results for a completed job.
        
        Args:
            job_id: The job ID
            results: The analysis results (AnalysisResult object or dict)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Convert results to dict if it's a Pydantic model
            if hasattr(results, 'dict'):
                results_dict = results.dict()
            elif hasattr(results, 'model_dump'):
                results_dict = results.model_dump()
            else:
                results_dict = results
            
            # Update job with results
            return self.update_job_status(
                job_id=job_id,
                status=None,  # Don't change status here, let caller handle it
                results=results_dict
            )
        except Exception as e:
            logger.error(f"Failed to store results for job {job_id}: {e}")
            return False
    
    def update_job_progress(self, job_id: str, progress: float) -> bool:
        """Update job progress (0.0 to 100.0)."""
        try:
            # Ensure progress is a float and clamp to 0-100
            progress_float = float(progress)
            progress_clamped = max(0.0, min(100.0, progress_float))
            
            return self.update_job_status(
                job_id=job_id,
                status=None,  # Don't change status, just progress
                progress=progress_clamped
            )
        except (ValueError, TypeError) as e:
            logger.error(f"Invalid progress value for job {job_id}: {progress} - {e}")
            return False
    
    def is_job_cancelled(self, job_id: str) -> bool:
        """Check if a job has been cancelled."""
        try:
            job = self.get_job(job_id)
            return job is not None and job.status == JobStatus.CANCELLED
        except Exception as e:
            logger.error(f"Failed to check if job {job_id} is cancelled: {e}")
            return False
    
    def delete_job_permanently(self, job_id: str) -> bool:
        """
        Permanently delete a job and all associated data from the database.
        
        This removes:
        - Job record from jobs table
        - Associated comic folders
        - Associated image files
        - Job events
        - Upload session data (if applicable)
        
        Returns True if successful, False otherwise.
        """
        logger.info(f"[DELETE_DEBUG] Starting delete_job_permanently for {job_id}")
        try:
            with self.db.transaction() as conn:
                # First, get job info for cleanup
                job = self.get_job(job_id)
                if not job:
                    logger.warning(f"[DELETE_DEBUG] Job {job_id} not found for deletion")
                    return False
                
                logger.info(f"[DELETE_DEBUG] Found job {job_id} (status: {job.status}, device: {job.device_id})")
                logger.info(f"Starting permanent deletion of job {job_id} (status: {job.status})")
                
                # Delete associated records in correct order (respecting foreign keys)
                
                # 1. Delete job events
                cursor = conn.execute("DELETE FROM job_events WHERE job_id = ?", (job_id,))
                events_deleted = cursor.rowcount
                
                # 2. Delete image files associated with comic folders
                cursor = conn.execute("""
                    DELETE FROM image_files 
                    WHERE folder_id IN (
                        SELECT id FROM comic_folders WHERE job_id = ?
                    )
                """, (job_id,))
                images_deleted = cursor.rowcount
                
                # 3. Delete comic folders
                cursor = conn.execute("DELETE FROM comic_folders WHERE job_id = ?", (job_id,))
                folders_deleted = cursor.rowcount
                
                # 4. Clean up upload session if this was an upload-based job
                upload_sessions_deleted = 0
                if job.comic_folders:
                    for folder_data in job.comic_folders:
                        if isinstance(folder_data, dict) and folder_data.get("path", "").startswith("upload://"):
                            upload_id = folder_data["path"].replace("upload://", "")
                            # Delete upload session files
                            cursor = conn.execute("DELETE FROM uploads WHERE id = ?", (upload_id,))
                            upload_sessions_deleted += cursor.rowcount
                
                # 5. Finally, delete the job itself
                cursor = conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
                job_deleted = cursor.rowcount
                
                if job_deleted == 0:
                    logger.error(f"Failed to delete job {job_id} - job not found in database")
                    return False
                
                logger.info(f"Permanently deleted job {job_id}: "
                           f"job={job_deleted}, folders={folders_deleted}, "
                           f"images={images_deleted}, events={events_deleted}, "
                           f"uploads={upload_sessions_deleted}")
                
                # Try to broadcast deletion event (don't fail if this fails)
                try:
                    self.append_event(
                        job_id=job_id,
                        event_type="job.deleted",
                        event_data={
                            "job_id": job_id,
                            "deleted_at": datetime.utcnow().isoformat(),
                            "cleanup_stats": {
                                "folders_deleted": folders_deleted,
                                "images_deleted": images_deleted,
                                "events_deleted": events_deleted,
                                "uploads_deleted": upload_sessions_deleted
                            }
                        },
                        device_id=job.device_id,
                        conn=conn
                    )
                except Exception as event_error:
                    logger.warning(f"[DELETE_DEBUG] Failed to append deletion event for job {job_id}: {event_error}")
                    # Don't fail the deletion just because event logging failed
                
                logger.info(f"[DELETE_DEBUG] Job {job_id} deletion completed successfully")
                return True
                
        except sqlite3.IntegrityError as e:
            logger.error(f"[DELETE_DEBUG] Database integrity error deleting job {job_id}: {e}")
            return False
        except sqlite3.OperationalError as e:
            logger.error(f"Database operational error deleting job {job_id}: {e}")
            return False
        except Exception as e:
            logger.error(f"Failed to permanently delete job {job_id}: {e}")
            return False
    
    def get_job_comic_folders(self, job_id: str) -> List[Dict[str, Any]]:
        """Get comic folders for a specific job."""
        job = self.get_job(job_id)
        if job and job.comic_folders:
            return job.comic_folders
        return []
    
    def get_job_statistics(self, device_id: Optional[str] = None) -> Dict[str, Any]:
        """Get job queue statistics."""
        with self.db.get_connection() as conn:
            query = "SELECT status, COUNT(*) as count FROM jobs"
            params = []
            
            if device_id:
                query += " WHERE device_id = ?"
                params.append(device_id)
            
            query += " GROUP BY status"
            
            cursor = conn.execute(query, params)
            status_counts = {row['status']: row['count'] for row in cursor.fetchall()}
            
            # Get average processing time
            cursor = conn.execute("""
                SELECT AVG(
                    CASE 
                        WHEN completed_at IS NOT NULL AND started_at IS NOT NULL 
                        THEN (julianday(completed_at) - julianday(started_at)) * 24 * 60 * 60
                        ELSE NULL 
                    END
                ) as avg_processing_time_seconds
                FROM jobs 
                WHERE status = 'completed'
            """ + (" AND device_id = ?" if device_id else ""), params if device_id else [])
            
            avg_time_row = cursor.fetchone()
            avg_processing_time = avg_time_row['avg_processing_time_seconds'] if avg_time_row else None
            
            return {
                "status_counts": status_counts,
                "total_jobs": sum(status_counts.values()),
                "average_processing_time_seconds": avg_processing_time
            }
    
    def _check_idempotency(
        self,
        conn: sqlite3.Connection,
        idempotency_key: str,
        device_id: str
    ) -> Optional[JobMetadata]:
        """Check if job with idempotency key already exists."""
        cursor = conn.execute("""
            SELECT * FROM jobs 
            WHERE idempotency_key = ? AND device_id = ?
            ORDER BY created_at DESC
            LIMIT 1
        """, (idempotency_key, device_id))
        
        row = cursor.fetchone()
        if row:
            return self._row_to_job_metadata(row)
        return None
    
    def _check_batch_duplicate(
        self,
        conn: sqlite3.Connection,
        batch_hash: str,
        device_id: str
    ) -> Optional[JobMetadata]:
        """Check if exact batch already exists."""
        cursor = conn.execute("""
            SELECT * FROM jobs 
            WHERE batch_hash = ? AND device_id = ?
            ORDER BY created_at DESC
            LIMIT 1
        """, (batch_hash, device_id))
        
        row = cursor.fetchone()
        if row:
            return self._row_to_job_metadata(row)
        return None
    
    def _insert_job(self, conn: sqlite3.Connection, job: JobMetadata) -> None:
        """Insert job into database."""
        conn.execute("""
            INSERT INTO jobs (
                id, device_id, status, priority, idempotency_key, folder_hashes, batch_hash,
                created_at, updated_at, comic_folders, processing_options, progress,
                claimed_at, claimed_by, schema_version, custom_metadata, tags
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job.job_id,
            job.device_id,
            job.status,
            job.priority,
            job.idempotency_key,
            json.dumps(job.folder_hashes),
            job.batch_hash,
            job.created_at,
            job.updated_at,
            json.dumps(job.comic_folders),
            json.dumps(job.processing_options),
            job.progress,
            job.claimed_at,
            job.claimed_by,
            job.schema_version,
            json.dumps(job.custom_metadata),
            json.dumps(job.tags)
        ))
    
    def _insert_comic_folders(
        self,
        conn: sqlite3.Connection,
        job_id: str,
        comic_folders: List[Dict[str, Any]]
    ) -> None:
        """Insert comic folders into database."""
        for folder in comic_folders:
            folder_id = str(uuid.uuid4())
            conn.execute("""
                INSERT INTO comic_folders (
                    id, job_id, name, path, folder_hash, image_count, total_size_bytes, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                folder_id,
                job_id,
                folder.get("name", ""),
                folder.get("path", ""),
                folder.get("folder_hash", ""),
                folder.get("image_count", 0),
                folder.get("total_size_bytes", 0),
                json.dumps(folder.get("metadata", {}))
            ))
    
    def _row_to_job_metadata(self, row: sqlite3.Row) -> JobMetadata:
        """Convert database row to JobMetadata object."""
        job_data = {
            "schema_version": row["schema_version"] or "1.1",
            "job_id": row["id"],
            "device_id": row["device_id"],
            "created_at": datetime.fromisoformat(row["created_at"]),
            "updated_at": datetime.fromisoformat(row["updated_at"]),
            "status": row["status"],
            "comic_folders": json.loads(row["comic_folders"]) if row["comic_folders"] else [],
            "processing_options": json.loads(row["processing_options"]) if row["processing_options"] else {},
            "priority": row["priority"] or 0,
            "idempotency_key": row["idempotency_key"],
            "folder_hashes": json.loads(row["folder_hashes"]) if row["folder_hashes"] else [],
            "batch_hash": row["batch_hash"],
            "progress": row["progress"] or 0.0,
            "started_at": datetime.fromisoformat(row["started_at"]) if row["started_at"] else None,
            "completed_at": datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None,
            "claimed_at": datetime.fromisoformat(row["claimed_at"]) if row["claimed_at"] else None,
            "claimed_by": row["claimed_by"],
            "results": json.loads(row["results"]) if row["results"] else None,
            "error_message": row["error_message"],
            "error_category": row["error_category"],
            "retry_count": row["retry_count"] or 0,
            "custom_metadata": json.loads(row["custom_metadata"]) if row["custom_metadata"] else {},
            "tags": json.loads(row["tags"]) if row["tags"] else []
        }
        
        # Add cancel_requested field if it exists in the row
        if "cancel_requested" in row.keys():
            job_data["cancel_requested"] = bool(row["cancel_requested"])
        
        return JobMetadata(**job_data)
    
    def create_paired_device(
        self,
        device_id: str,
        device_name: Optional[str] = None,
        auth_token: Optional[str] = None
    ) -> None:
        """Create or update a paired device entry."""
        with self.db.transaction() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO paired_devices (
                    device_id, device_name, auth_token, last_seen, is_active, created_at
                ) VALUES (?, ?, ?, CURRENT_TIMESTAMP, TRUE, CURRENT_TIMESTAMP)
            """, (device_id, device_name, auth_token))
            
            logger.info(f"Created/updated paired device {device_id}")


# Global repository instance
_job_repository: Optional[JobRepository] = None


def get_job_repository() -> JobRepository:
    """Get global job repository instance."""
    global _job_repository
    if _job_repository is None:
        _job_repository = JobRepository()
    return _job_repository