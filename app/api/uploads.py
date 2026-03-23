"""File upload endpoints for bypassing Android path restrictions."""

import os
import uuid
import shutil
import hashlib
import mimetypes
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Depends, status, UploadFile, File, Form
from fastapi.responses import JSONResponse

from app.api.auth import verify_token
from app.schemas import ErrorResponse, ErrorCategory

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

# Supported image formats for vision analysis
SUPPORTED_IMAGE_FORMATS = {
    'image/jpeg', 'image/jpg', 'image/png', 'image/webp', 
    'image/bmp', 'image/tiff', 'image/gif'
}

# Maximum file size (50MB per file)
MAX_FILE_SIZE = 50 * 1024 * 1024

# Maximum files per batch
MAX_FILES_PER_BATCH = 100

# In-memory upload session tracking
_upload_sessions: Dict[str, Dict[str, Any]] = {}


def get_upload_directory() -> Path:
    """Get the upload directory path."""
    upload_dir = Path.home() / ".cache" / "pc-backend-uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def calculate_file_checksum(content: bytes) -> str:
    """Calculate SHA256 checksum of file content."""
    return hashlib.sha256(content).hexdigest()


def validate_file_type(filename: str, content_type: Optional[str]) -> bool:
    """Validate if file type is supported for vision analysis."""
    if content_type and content_type in SUPPORTED_IMAGE_FORMATS:
        return True
    
    # Check by file extension if content type is not available
    if filename:
        ext = Path(filename).suffix.lower()
        image_extensions = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tiff', '.gif'}
        return ext in image_extensions
    
    return False


def get_upload_path(upload_id: str, filename: str) -> str:
    """Get full path for uploaded file."""
    upload_dir = get_upload_directory() / upload_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    return str(upload_dir / filename)


@router.post("/sessions")
async def create_upload_session(
    job_id: str = Form(...),
    folder_name: str = Form(...),
    total_files: int = Form(...),
    total_size_bytes: int = Form(...),
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Create a new upload session for batch file uploads.
    
    This bypasses Android path restrictions by allowing files to be uploaded
    to the PC backend directly.
    """
    # Validate inputs
    if total_files <= 0 or total_files > MAX_FILES_PER_BATCH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="INVALID_FILE_COUNT",
                message=f"Total files must be between 1 and {MAX_FILES_PER_BATCH}",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Reduce number of files", "Split into multiple batches"]
            ).dict()
        )
    
    if total_size_bytes <= 0 or total_size_bytes > (MAX_FILE_SIZE * MAX_FILES_PER_BATCH):
        max_total_size = MAX_FILE_SIZE * MAX_FILES_PER_BATCH
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="INVALID_TOTAL_SIZE",
                message=f"Total size must be between 1 and {max_total_size} bytes",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Reduce file sizes", "Split into multiple batches"]
            ).dict()
        )
    
    # Generate upload session
    upload_id = str(uuid.uuid4())
    now = datetime.utcnow()
    expires_at = now + timedelta(hours=24)  # 24 hour expiration
    
    session_data = {
        "job_id": job_id,
        "folder_name": folder_name,
        "total_files": total_files,
        "total_size_bytes": total_size_bytes,
        "uploaded_files": 0,
        "uploaded_bytes": 0,
        "status": "active",
        "created_at": now,
        "expires_at": expires_at,
        "device_id": token_payload["device_id"],
        "files": {}  # Track individual file uploads
    }
    
    _upload_sessions[upload_id] = session_data
    
    return {
        "success": True,
        "upload_id": upload_id,
        "job_id": job_id,
        "folder_name": folder_name,
        "total_files": total_files,
        "total_size_bytes": total_size_bytes,
        "uploaded_files": 0,
        "uploaded_bytes": 0,
        "status": "active",
        "created_at": now.isoformat(),
        "expires_at": expires_at.isoformat()
    }

@router.post("/{upload_id}/files")
async def upload_file(
    upload_id: str,
    file: UploadFile = File(...),
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Upload a single file to an upload session.
    
    Features:
    - File integrity validation with checksums
    - Progress tracking
    - Duplicate detection
    - Size validation
    """
    device_id = token_payload["device_id"]
    
    # Validate upload session
    if upload_id not in _upload_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="UPLOAD_SESSION_NOT_FOUND",
                message=f"Upload session {upload_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Create a new upload session"]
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
    
    # Check session expiration
    if datetime.utcnow() > session_data["expires_at"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="UPLOAD_SESSION_EXPIRED",
                message="Upload session has expired",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Create a new upload session"]
            ).dict()
        )
    
    # Check session status
    if session_data["status"] != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="UPLOAD_SESSION_INACTIVE",
                message=f"Upload session is {session_data['status']}",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Create a new upload session"]
            ).dict()
        )
    
    # Validate file
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="INVALID_FILENAME",
                message="File must have a filename",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Provide a valid filename"]
            ).dict()
        )
    
    # Validate file type
    if not validate_file_type(file.filename, file.content_type):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="UNSUPPORTED_FILE_TYPE",
                message=f"File type not supported: {file.filename}. Only image files are allowed.",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Convert to supported format (JPG, PNG, WebP, etc.)"]
            ).dict()
        )
    
    # Check for duplicate file
    if file.filename in session_data["files"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=ErrorResponse(
                error_code="DUPLICATE_FILE",
                message=f"File '{file.filename}' already uploaded",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Skip this file", "Use a different filename"]
            ).dict()
        )
    
    try:
        # Read file content
        file_content = await file.read()
        file_size = len(file_content)
        
        # Validate file size (max 50MB per file)
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=ErrorResponse(
                    error_code="FILE_TOO_LARGE",
                    message=f"File size {file_size} bytes exceeds maximum of {MAX_FILE_SIZE} bytes",
                    category=ErrorCategory.VALIDATION,
                    retriable=False,
                    recovery_actions=["Compress the file", "Split into smaller files"]
                ).dict()
            )
        
        # Calculate checksum for integrity
        checksum = calculate_file_checksum(file_content)
        
        # Detect content type if not provided
        if not file.content_type:
            file.content_type = mimetypes.guess_type(file.filename)[0] or "application/octet-stream"
        
        # Save file to storage with atomic write
        upload_path = get_upload_path(upload_id, file.filename)
        temp_path = upload_path + ".tmp"
        
        try:
            with open(temp_path, "wb") as f:
                f.write(file_content)
            
            # Atomic move to final location
            os.rename(temp_path, upload_path)
        except Exception as e:
            # Clean up temp file if it exists
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise e
        
        # Update session tracking
        session_data["files"][file.filename] = {
            "size_bytes": file_size,
            "checksum": checksum,
            "upload_path": upload_path,
            "uploaded_at": datetime.utcnow(),
            "content_type": file.content_type
        }
        
        session_data["uploaded_files"] += 1
        session_data["uploaded_bytes"] += file_size
        
        # Check if upload is complete
        if session_data["uploaded_files"] >= session_data["total_files"]:
            session_data["status"] = "completed"
        
        return {
            "success": True,
            "filename": file.filename,
            "size_bytes": file_size,
            "checksum": checksum,
            "upload_path": upload_path,
            "session_status": session_data["status"],
            "progress": {
                "uploaded_files": session_data["uploaded_files"],
                "total_files": session_data["total_files"],
                "uploaded_bytes": session_data["uploaded_bytes"],
                "total_bytes": session_data["total_size_bytes"]
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        # Clean up partial upload
        upload_path = get_upload_path(upload_id, file.filename)
        temp_path = upload_path + ".tmp"
        
        # Clean up both temp and final files
        for path in [temp_path, upload_path]:
            if os.path.exists(path):
                try:
                    os.remove(path)
                except:
                    pass  # Ignore cleanup errors
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="UPLOAD_FAILED",
                message=f"File upload failed: {str(e)}",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=["Retry the upload", "Check file integrity", "Check available storage"]
            ).dict()
        )


@router.get("/{upload_id}/progress")
async def get_upload_progress(
    upload_id: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Get upload session progress.
    
    Returns current upload status, progress percentage,
    and estimated completion time.
    """
    device_id = token_payload["device_id"]
    
    if upload_id not in _upload_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="UPLOAD_SESSION_NOT_FOUND",
                message=f"Upload session {upload_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check upload session ID"]
            ).dict()
        )
    
    session_data = _upload_sessions[upload_id]
    
    # Verify ownership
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
    
    # Calculate progress
    progress_percent = 0.0
    if session_data["total_files"] > 0:
        progress_percent = (session_data["uploaded_files"] / session_data["total_files"]) * 100
    
    # Calculate transfer rate (simplified)
    elapsed_time = (datetime.utcnow() - session_data["created_at"]).total_seconds()
    transfer_rate_mbps = 0.0
    if elapsed_time > 0:
        transfer_rate_mbps = (session_data["uploaded_bytes"] / (1024 * 1024)) / elapsed_time
    
    # Estimate completion time
    estimated_completion = None
    if transfer_rate_mbps > 0 and session_data["uploaded_bytes"] < session_data["total_size_bytes"]:
        remaining_bytes = session_data["total_size_bytes"] - session_data["uploaded_bytes"]
        remaining_seconds = (remaining_bytes / (1024 * 1024)) / transfer_rate_mbps
        estimated_completion = datetime.utcnow() + timedelta(seconds=remaining_seconds)
    
    return {
        "success": True,
        "upload_id": upload_id,
        "progress_percent": progress_percent,
        "uploaded_files": session_data["uploaded_files"],
        "total_files": session_data["total_files"],
        "uploaded_bytes": session_data["uploaded_bytes"],
        "total_bytes": session_data["total_size_bytes"],
        "transfer_rate_mbps": transfer_rate_mbps,
        "estimated_completion": estimated_completion.isoformat() if estimated_completion else None,
        "status": session_data["status"]
    }


@router.post("/{upload_id}/complete")
async def complete_upload_session(
    upload_id: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Mark upload session as complete and trigger job processing.
    
    This converts uploaded files to a format that can be processed by the AI system.
    """
    device_id = token_payload["device_id"]
    
    if upload_id not in _upload_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="UPLOAD_SESSION_NOT_FOUND",
                message=f"Upload session {upload_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check upload session ID"]
            ).dict()
        )
    
    session_data = _upload_sessions[upload_id]
    
    # Verify ownership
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
    
    # Mark as completed
    session_data["status"] = "completed"
    session_data["completed_at"] = datetime.utcnow()
    
    # Create file paths list for job processing
    uploaded_file_paths = []
    for filename, file_info in session_data["files"].items():
        uploaded_file_paths.append(file_info["upload_path"])
    
    return {
        "success": True,
        "upload_id": upload_id,
        "job_id": session_data["job_id"],
        "status": "completed",
        "uploaded_files": len(uploaded_file_paths),
        "file_paths": uploaded_file_paths,
        "message": "Upload session completed. Files are ready for AI processing.",
        "next_steps": [
            "Files have been uploaded to PC backend",
            "Job can now be processed using uploaded file paths",
            "Use the returned file_paths in job submission"
        ]
    }


@router.get("/{upload_id}/test")
async def test_endpoint(upload_id: str) -> dict:
    """Test endpoint to verify routing works."""
    return {"success": True, "upload_id": upload_id, "message": "Test endpoint works"}


@router.delete("/{upload_id}")
async def cancel_upload(
    upload_id: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Cancel upload session and cleanup files.
    
    Removes all uploaded files and session data.
    """
    device_id = token_payload["device_id"]
    
    if upload_id not in _upload_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="UPLOAD_SESSION_NOT_FOUND",
                message=f"Upload session {upload_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check upload session ID"]
            ).dict()
        )
    
    session_data = _upload_sessions[upload_id]
    
    # Verify ownership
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
    
    # Cleanup uploaded files
    files_deleted = 0
    bytes_freed = 0
    errors = []
    
    for filename, file_info in session_data["files"].items():
        try:
            upload_path = file_info["upload_path"]
            if os.path.exists(upload_path):
                file_size = os.path.getsize(upload_path)
                os.remove(upload_path)
                files_deleted += 1
                bytes_freed += file_size
        except Exception as e:
            errors.append(f"Failed to delete {filename}: {str(e)}")
    
    # Remove upload directory if empty
    try:
        upload_dir = get_upload_directory() / upload_id
        if upload_dir.exists():
            upload_dir.rmdir()
    except:
        pass  # Ignore if directory not empty or other issues
    
    # Remove session from memory
    del _upload_sessions[upload_id]
    
    return {
        "success": True,
        "message": f"Upload session {upload_id} cancelled and cleaned up",
        "upload_id": upload_id,
        "files_deleted": files_deleted,
        "bytes_freed": bytes_freed,
        "cleanup_errors": errors
    }