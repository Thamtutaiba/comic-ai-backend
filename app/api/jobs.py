"""Job management endpoints."""

import uuid
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, status, Query
from app.schemas import (
    JobCreateRequest, JobResponse, JobListResponse, JobStatus,
    PaginatedRequest, BulkOperationRequest, BulkOperationResponse,
    ErrorResponse, ErrorCategory
)
from app.api.auth import verify_token
from app.repository import get_job_repository
from app.job_schema import JobMetadata

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def generate_job_id() -> str:
    """Generate unique job identifier."""
    return str(uuid.uuid4())


def convert_job_to_response(job: JobMetadata) -> JobResponse:
    """Convert JobMetadata to JobResponse."""
    from app.schemas import ComicFolderInfo, ProcessingOptions
    
    # Convert comic folders
    comic_folders = []
    for folder_data in job.comic_folders:
        comic_folders.append(ComicFolderInfo(**folder_data))
    
    # Convert processing options
    processing_options = ProcessingOptions(**job.processing_options)
    
    return JobResponse(
        job_id=job.job_id,
        status=JobStatus(job.status),
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        progress=job.progress,
        comic_folders=comic_folders,
        processing_options=processing_options,
        error_message=job.error_message,
        estimated_completion=job.estimated_completion
    )


@router.post("/from-upload", response_model=JobResponse)
async def create_job_from_upload(
    upload_id: str,
    processing_options: dict,
    idempotency_key: Optional[str] = None,
    priority: int = 5,
    token_payload: dict = Depends(verify_token)
) -> JobResponse:
    """
    Create a new AI processing job from uploaded files.
    
    This bypasses Android path restrictions by using files uploaded via the upload API.
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    # Import upload session tracking
    from app.api.uploads import _upload_sessions
    
    # Validate upload session
    if upload_id not in _upload_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="UPLOAD_SESSION_NOT_FOUND",
                message=f"Upload session {upload_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check upload session ID", "Create a new upload session"]
            ).dict()
        )
    
    session_data = _upload_sessions[upload_id]
    
    # Verify session ownership
    if session_data["device_id"] != device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="UPLOAD_ACCESS_DENIED",
                message="Access denied to upload session",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check session ownership"]
            ).dict()
        )
    
    # Check if upload is completed
    if session_data["status"] != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="UPLOAD_NOT_COMPLETED",
                message=f"Upload session is {session_data['status']}, must be completed",
                category=ErrorCategory.VALIDATION,
                retriable=True,
                recovery_actions=["Complete the file upload first"]
            ).dict()
        )
    
    # Create comic folder info from uploaded files
    comic_folders_data = [{
        "name": session_data["folder_name"],
        "path": f"upload://{upload_id}",  # Special path format for uploaded files
        "image_count": session_data["uploaded_files"],
        "total_size_bytes": session_data["uploaded_bytes"],
        "folder_hash": upload_id,  # Use upload_id as hash
        "upload_session_id": upload_id,  # Track the upload session
        "file_paths": [file_info["upload_path"] for file_info in session_data["files"].values()]
    }]
    
    try:
        # Ensure device exists in paired_devices table
        job_repository.create_paired_device(device_id)
        
        # Create job with uploaded files
        job, is_duplicate = job_repository.create_job(
            device_id=device_id,
            comic_folders=comic_folders_data,
            processing_options=processing_options,
            idempotency_key=idempotency_key,
            priority=priority
        )
        
        return convert_job_to_response(job)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="JOB_CREATION_FAILED",
                message=f"Failed to create job from upload: {str(e)}",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Retry job creation", "Check upload session status"]
            ).dict()
        )


@router.post("", response_model=JobResponse)
async def create_job(
    request: JobCreateRequest,
    token_payload: dict = Depends(verify_token)
) -> JobResponse:
    """
    Create a new AI processing job.
    
    Supports:
    - Batch processing of multiple comic folders
    - Idempotency keys for duplicate prevention
    - Job priority levels
    - Folder hash-based deduplication
    
    Returns job ID and initial status for tracking.
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    # Validate batch size limits
    total_folders = len(request.comic_folders)
    if total_folders > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="BATCH_SIZE_EXCEEDED",
                message=f"Batch size {total_folders} exceeds maximum of 50 folders",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=[
                    "Split the batch into smaller chunks",
                    "Process folders individually"
                ]
            ).dict()
        )
    
    try:
        # Convert comic folders to dict format (handle both string and object formats)
        comic_folders_data = []
        for folder in request.comic_folders:
            folder_path = None
            
            if isinstance(folder, str):
                # Handle legacy string format from mobile app
                folder_path = folder
                comic_folders_data.append({
                    "name": folder,
                    "path": folder,  # Add path field
                    "image_count": 1,  # Default value
                    "total_size_bytes": 0,  # Default value
                    "folder_hash": None  # Will be generated by backend
                })
            else:
                # Handle proper ComicFolderInfo object
                folder_path = getattr(folder, 'path', None) or getattr(folder, 'name', '')
                comic_folders_data.append(folder.dict())
            
            # FAIL-FAST: Check for Android paths before creating job
            if folder_path and isinstance(folder_path, str) and (
                folder_path.startswith('/storage/emulated/') or 
                folder_path.startswith('/sdcard/') or
                folder_path.startswith('/android_asset/')
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=ErrorResponse(
                        error_code="ANDROID_PATH_NOT_SUPPORTED",
                        message=f"Android path detected: {folder_path}. PC backend cannot access Android file system directly.",
                        category=ErrorCategory.VALIDATION,
                        retriable=False,
                        recovery_actions=[
                            "Use file upload feature to transfer files to PC",
                            "Map Android folder to PC via SMB/shared folder",
                            "Copy files to PC-accessible location",
                            "Use cloud storage sync (Google Drive, Dropbox, etc.)"
                        ]
                    ).dict()
                )
        
        processing_options_data = request.processing_options.dict()
        
        # Ensure device exists in paired_devices table
        job_repository.create_paired_device(device_id)
        
        # Create job with idempotency and deduplication
        job, is_duplicate = job_repository.create_job(
            device_id=device_id,
            comic_folders=comic_folders_data,
            processing_options=processing_options_data,
            idempotency_key=request.idempotency_key,
            priority=request.priority
        )
        
        # TODO: Add job to processing queue in task 6
        
        return convert_job_to_response(job)
        
    except HTTPException:
        # Re-raise HTTPExceptions (like Android path validation) without wrapping
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="JOB_CREATION_FAILED",
                message=f"Failed to create job: {str(e)}",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Retry job creation", "Check system status"]
            ).dict()
        )


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    token_payload: dict = Depends(verify_token)
) -> JobResponse:
    """
    Get job status and details.
    
    Returns current job status, progress, and results if completed.
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    job = job_repository.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="JOB_NOT_FOUND",
                message=f"Job {job_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check job ID", "List available jobs"]
            ).dict()
        )
    
    # Verify job ownership
    if job.device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="JOB_ACCESS_DENIED",
                message="Access denied to job",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership"]
            ).dict()
        )
    
    return convert_job_to_response(job)


@router.get("", response_model=JobListResponse)
async def list_jobs(
    token_payload: dict = Depends(verify_token),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status_filter: Optional[JobStatus] = Query(None, description="Filter by job status"),
    sort_by: str = Query("created_at", description="Sort field"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$", description="Sort order")
) -> JobListResponse:
    """
    List jobs for the authenticated device.
    
    Supports:
    - Pagination
    - Status filtering
    - Sorting by various fields
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    # Get jobs for device with status filter
    status_filter_str = status_filter.value if status_filter else None
    device_jobs = job_repository.list_jobs(
        device_id=device_id,
        status_filter=status_filter_str
    )
    
    # Sort jobs
    reverse = sort_order == "desc"
    if sort_by == "created_at":
        device_jobs.sort(key=lambda x: x.created_at, reverse=reverse)
    elif sort_by == "priority":
        device_jobs.sort(key=lambda x: x.priority, reverse=reverse)
    elif sort_by == "progress":
        device_jobs.sort(key=lambda x: x.progress, reverse=reverse)
    elif sort_by == "updated_at":
        device_jobs.sort(key=lambda x: x.updated_at, reverse=reverse)
    
    # Apply pagination
    total_count = len(device_jobs)
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paginated_jobs = device_jobs[start_idx:end_idx]
    
    # Convert to response format
    job_responses = [convert_job_to_response(job) for job in paginated_jobs]
    
    return JobListResponse(
        jobs=job_responses,
        total_count=total_count,
        page=page,
        page_size=page_size
    )


@router.delete("/{job_id}")
async def cancel_job(
    job_id: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Cancel a queued or processing job.
    
    Performs resource cleanup and updates job status.
    Cannot cancel completed jobs.
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    job = job_repository.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="JOB_NOT_FOUND",
                message=f"Job {job_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check job ID"]
            ).dict()
        )
    
    # Verify job ownership
    if job.device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="JOB_ACCESS_DENIED",
                message="Access denied to job",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership"]
            ).dict()
        )
    
    current_status = JobStatus(job.status)
    
    # Check if job can be cancelled
    if current_status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="JOB_NOT_CANCELLABLE",
                message=f"Job in status '{current_status.value}' cannot be cancelled",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check job status"]
            ).dict()
        )
    
    # Update job status
    job_repository.cancel_job(job_id, "user_requested")
    
    # TODO: Perform actual job cancellation and cleanup in task 6
    
    return {
        "success": True,
        "message": f"Job {job_id} cancelled successfully",
        "job_id": job_id,
        "status": JobStatus.CANCELLED.value
    }


@router.delete("/{job_id}/permanent")
async def delete_job_permanently(
    job_id: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Permanently delete a job from the database and queue.
    
    This completely removes the job and all associated data.
    Use with caution - this action cannot be undone.
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    job = job_repository.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="JOB_NOT_FOUND",
                message=f"Job {job_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check job ID"]
            ).dict()
        )
    
    # Verify job ownership
    if job.device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="JOB_ACCESS_DENIED",
                message="Access denied to job",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership"]
            ).dict()
        )
    
    current_status = JobStatus(job.status)
    
    # Cannot delete currently processing jobs
    if current_status == JobStatus.PROCESSING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="JOB_CURRENTLY_PROCESSING",
                message="Cannot delete job that is currently being processed. Cancel it first.",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Cancel the job first", "Wait for processing to complete"]
            ).dict()
        )
    
    try:
        # Delete job permanently from database
        success = job_repository.delete_job_permanently(job_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=ErrorResponse(
                    error_code="JOB_DELETION_FAILED",
                    message="Failed to delete job from database",
                    category=ErrorCategory.SYSTEM,
                    retriable=True,
                    recovery_actions=["Retry deletion", "Check system status"]
                ).dict()
            )
        
        return {
            "success": True,
            "message": f"Job {job_id} permanently deleted",
            "job_id": job_id
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="JOB_DELETION_ERROR",
                message=f"Error deleting job: {str(e)}",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Retry deletion", "Check system logs"]
            ).dict()
        )


@router.get("/queue/status")
async def get_queue_status(
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Get current job queue status and statistics.
    
    Shows how many jobs are queued, processing, completed, etc.
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    # Get queue statistics
    stats = job_repository.get_job_statistics(device_id=device_id)
    status_counts = stats.get("status_counts", {})
    
    # Get currently processing job
    processing_jobs = job_repository.list_jobs(device_id=device_id, status_filter="processing")
    current_job = processing_jobs[0] if processing_jobs else None
    
    # Get queued jobs (waiting to be processed)
    queued_jobs = job_repository.list_jobs(device_id=device_id, status_filter="queued")
    
    return {
        "success": True,
        "queue_status": {
            "total_jobs": stats.get("total_jobs", 0),
            "queued": status_counts.get("queued", 0),
            "processing": status_counts.get("processing", 0),
            "completed": status_counts.get("completed", 0),
            "failed": status_counts.get("failed", 0),
            "cancelled": status_counts.get("cancelled", 0),
            "current_processing_job": {
                "job_id": current_job.job_id,
                "progress": current_job.progress,
                "current_task": current_job.custom_metadata.get("current_task") if current_job.custom_metadata else None,
                "started_at": current_job.started_at
            } if current_job else None,
            "queue_position": {
                job.job_id: i + 1 for i, job in enumerate(queued_jobs)
            },
            "estimated_wait_time_minutes": len(queued_jobs) * 5  # Rough estimate: 5 min per job
        }
    }


@router.delete("/queue/clear")
async def clear_job_queue(
    token_payload: dict = Depends(verify_token),
    confirm: bool = Query(False, description="Must be true to confirm queue clearing")
) -> dict:
    """
    Clear all queued jobs for the authenticated device.
    
    This will delete all jobs with status 'queued'.
    Currently processing jobs will not be affected.
    """
    if not confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="CONFIRMATION_REQUIRED",
                message="Must set confirm=true to clear the queue",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Add ?confirm=true to the request"]
            ).dict()
        )
    
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    # Get all queued jobs for this device
    queued_jobs = job_repository.list_jobs(device_id=device_id, status_filter="queued")
    
    deleted_count = 0
    failed_deletions = []
    
    for job in queued_jobs:
        try:
            success = job_repository.delete_job_permanently(job.job_id)
            if success:
                deleted_count += 1
            else:
                failed_deletions.append(job.job_id)
        except Exception as e:
            failed_deletions.append(f"{job.job_id}: {str(e)}")
    
    return {
        "success": True,
        "message": f"Cleared {deleted_count} jobs from queue",
        "deleted_count": deleted_count,
        "failed_deletions": failed_deletions,
        "total_queued_jobs": len(queued_jobs)
    }


@router.post("/bulk", response_model=BulkOperationResponse)
async def bulk_operation(
    request: BulkOperationRequest,
    token_payload: dict = Depends(verify_token)
) -> BulkOperationResponse:
    """
    Perform bulk operations on multiple jobs.
    
    Supported operations:
    - cancel: Cancel multiple jobs
    - delete: Delete completed jobs
    - retry: Retry failed jobs
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    successful = []
    failed = []
    
    for job_id in request.job_ids:
        try:
            job = job_repository.get_job(job_id)
            if not job:
                failed.append({
                    "job_id": job_id,
                    "error": "Job not found"
                })
                continue
            
            # Verify ownership
            if job.device_id != device_id:
                failed.append({
                    "job_id": job_id,
                    "error": "Access denied"
                })
                continue
            
            # Perform operation
            if request.operation == "cancel":
                current_status = JobStatus(job.status)
                if current_status not in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
                    job_repository.cancel_job(job_id, "bulk_operation")
                    successful.append(job_id)
                else:
                    failed.append({
                        "job_id": job_id,
                        "error": f"Cannot cancel job in status '{current_status.value}'"
                    })
            elif request.operation == "delete":
                # TODO: Implement job deletion with cleanup
                successful.append(job_id)
            elif request.operation == "retry":
                # TODO: Implement job retry logic
                if job.can_retry():
                    job_repository.update_job_status(
                        job_id,
                        status="queued",
                        error_message=None
                    )
                    successful.append(job_id)
                else:
                    failed.append({
                        "job_id": job_id,
                        "error": "Job cannot be retried (max retries exceeded)"
                    })
            else:
                failed.append({
                    "job_id": job_id,
                    "error": f"Unknown operation: {request.operation}"
                })
        
        except Exception as e:
            failed.append({
                "job_id": job_id,
                "error": str(e)
            })
    
    return BulkOperationResponse(
        successful=successful,
        failed=failed,
        total_processed=len(request.job_ids)
    )


@router.get("/{job_id}/duplicates")
async def get_job_duplicates(
    job_id: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Get duplicate analysis for a job.
    
    Returns information about folder overlaps and batch duplicates.
    """
    device_id = token_payload["device_id"]
    job_repository = get_job_repository()
    
    job = job_repository.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="JOB_NOT_FOUND",
                message=f"Job {job_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check job ID"]
            ).dict()
        )
    
    # Verify job ownership
    if job.device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error_code="JOB_ACCESS_DENIED",
                message="Access denied to job",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Check job ownership"]
            ).dict()
        )
    
    duplicate_analysis = job_repository.get_duplicate_analysis(job_id)
    return {
        "success": True,
        "job_id": job_id,
        "duplicate_analysis": duplicate_analysis
    }