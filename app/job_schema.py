"""
Job schema and idempotency management for PC Backend AI System.

This module provides:
- Versioned job schema with migration support
- Idempotency key management for duplicate prevention
- Folder hash-based deduplication
- File checksum-based duplicate detection
- Extensible job metadata structure
"""

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from dataclasses import dataclass, asdict
from pathlib import Path

from pydantic import BaseModel, Field, validator


# ============================================================================
# Schema Version Management
# ============================================================================

class JobSchemaVersion(str, Enum):
    """Supported job schema versions."""
    V1_0 = "1.0"
    V1_1 = "1.1"  # Added idempotency and deduplication
    # Future versions can be added here


# Current schema version
CURRENT_SCHEMA_VERSION = JobSchemaVersion.V1_1


# ============================================================================
# Idempotency and Deduplication
# ============================================================================

@dataclass
class IdempotencyKey:
    """Idempotency key for preventing duplicate job submissions."""
    key: str
    device_id: str
    created_at: datetime
    expires_at: datetime
    
    def is_expired(self) -> bool:
        """Check if idempotency key has expired."""
        return datetime.utcnow() > self.expires_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            "key": self.key,
            "device_id": self.device_id,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "IdempotencyKey":
        """Create from dictionary."""
        return cls(
            key=data["key"],
            device_id=data["device_id"],
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"])
        )


class FolderHasher:
    """Utility for generating folder hashes for deduplication."""
    
    @staticmethod
    def generate_folder_hash(folder_name: str, image_count: int, total_size: int) -> str:
        """
        Generate a hash for folder deduplication.
        
        Uses folder name, image count, and total size to create a unique identifier
        that can detect duplicate folder submissions.
        """
        hash_input = f"{folder_name}:{image_count}:{total_size}"
        return hashlib.sha256(hash_input.encode()).hexdigest()[:16]
    
    @staticmethod
    def generate_file_checksum(file_content: bytes) -> str:
        """Generate checksum for file integrity validation."""
        return hashlib.sha256(file_content).hexdigest()
    
    @staticmethod
    def generate_batch_hash(folder_hashes: List[str]) -> str:
        """Generate hash for entire batch to detect duplicate submissions."""
        sorted_hashes = sorted(folder_hashes)
        batch_input = ":".join(sorted_hashes)
        return hashlib.sha256(batch_input.encode()).hexdigest()[:16]


# ============================================================================
# Versioned Job Schema
# ============================================================================

class JobMetadataV1_0(BaseModel):
    """Job metadata schema version 1.0 (legacy)."""
    schema_version: str = JobSchemaVersion.V1_0.value
    job_id: str
    device_id: str
    created_at: datetime
    status: str
    comic_folders: List[Dict[str, Any]]
    processing_options: Dict[str, Any]
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class JobMetadataV1_1(BaseModel):
    """Job metadata schema version 1.1 (current) with idempotency and deduplication."""
    schema_version: str = JobSchemaVersion.V1_1.value
    job_id: str
    device_id: str
    created_at: datetime
    updated_at: datetime
    status: str
    
    # Core job data
    comic_folders: List[Dict[str, Any]]
    processing_options: Dict[str, Any]
    priority: int = Field(default=0, ge=0, le=10)
    
    # Idempotency and deduplication
    idempotency_key: Optional[str] = None
    folder_hashes: List[str] = Field(default_factory=list)
    batch_hash: Optional[str] = None
    duplicate_of: Optional[str] = None  # Job ID if this is a duplicate
    
    # Progress and timing
    progress: float = Field(default=0.0, ge=0.0, le=100.0)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    estimated_completion: Optional[datetime] = None
    
    # Job claiming for worker assignment
    claimed_at: Optional[datetime] = None
    claimed_by: Optional[str] = None  # Worker identifier
    
    # Cancellation
    cancel_requested: bool = Field(default=False)
    
    # Results and errors
    results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    error_category: Optional[str] = None
    retry_count: int = Field(default=0, ge=0)
    
    # Extensible metadata for future features
    custom_metadata: Dict[str, Any] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    
    @validator('updated_at', pre=True, always=True)
    def set_updated_at(cls, v, values):
        """Automatically set updated_at to current time."""
        return datetime.utcnow()
    
    def update_progress(self, progress: float, current_task: str = "") -> None:
        """Update job progress and timestamp."""
        self.progress = max(0.0, min(100.0, progress))
        self.updated_at = datetime.utcnow()
        if current_task:
            self.custom_metadata["current_task"] = current_task
    
    def mark_started(self) -> None:
        """Mark job as started."""
        self.status = "processing"
        self.started_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
    
    def mark_completed(self, results: Optional[Dict[str, Any]] = None) -> None:
        """Mark job as completed."""
        self.status = "completed"
        self.completed_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        self.progress = 100.0
        if results:
            self.results = results
    
    def mark_failed(self, error_message: str, error_category: str = "processing") -> None:
        """Mark job as failed."""
        self.status = "failed"
        self.completed_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        self.error_message = error_message
        self.error_category = error_category
        self.retry_count += 1
    
    def can_retry(self, max_retries: int = 3) -> bool:
        """Check if job can be retried."""
        return self.status == "failed" and self.retry_count < max_retries
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


# Type alias for current job metadata
JobMetadata = JobMetadataV1_1


# ============================================================================
# Schema Migration
# ============================================================================

class JobSchemaMigrator:
    """Handles migration between job schema versions."""
    
    @staticmethod
    def detect_version(job_data: Dict[str, Any]) -> JobSchemaVersion:
        """Detect the schema version of job data."""
        version_str = job_data.get("schema_version", "1.0")
        try:
            return JobSchemaVersion(version_str)
        except ValueError:
            # For unknown versions, raise an error instead of defaulting
            raise ValueError(f"Unknown schema version: {version_str}")
    
    @staticmethod
    def migrate_to_current(job_data: Dict[str, Any]) -> JobMetadata:
        """Migrate job data to current schema version."""
        current_version = JobSchemaMigrator.detect_version(job_data)
        
        if current_version == JobSchemaVersion.V1_0:
            return JobSchemaMigrator._migrate_v1_0_to_v1_1(job_data)
        elif current_version == JobSchemaVersion.V1_1:
            return JobMetadata(**job_data)
        else:
            raise ValueError(f"Unsupported schema version: {current_version.value}")
    
    @staticmethod
    def _migrate_v1_0_to_v1_1(job_data: Dict[str, Any]) -> JobMetadata:
        """Migrate from v1.0 to v1.1 schema."""
        # Parse v1.0 data
        v1_0_data = JobMetadataV1_0(**job_data)
        
        # Generate folder hashes for existing data
        folder_hashes = []
        for folder in v1_0_data.comic_folders:
            folder_hash = FolderHasher.generate_folder_hash(
                folder.get("name", "unknown"),
                folder.get("image_count", 0),
                folder.get("total_size_bytes", 0)
            )
            folder_hashes.append(folder_hash)
        
        # Create v1.1 data
        v1_1_data = {
            "schema_version": JobSchemaVersion.V1_1.value,
            "job_id": v1_0_data.job_id,
            "device_id": v1_0_data.device_id,
            "created_at": v1_0_data.created_at,
            "updated_at": datetime.utcnow(),
            "status": v1_0_data.status,
            "comic_folders": v1_0_data.comic_folders,
            "processing_options": v1_0_data.processing_options,
            "folder_hashes": folder_hashes,
            "batch_hash": FolderHasher.generate_batch_hash(folder_hashes),
            "custom_metadata": {"migrated_from": "v1.0"}
        }
        
        return JobMetadata(**v1_1_data)


# ============================================================================
# Job Manager with Idempotency
# ============================================================================

class JobManager:
    """
    Manages job creation, idempotency, and deduplication.
    
    This class provides the core functionality for:
    - Creating jobs with idempotency support
    - Detecting and preventing duplicate submissions
    - Managing job lifecycle and metadata
    """
    
    def __init__(self):
        # In-memory storage (will be replaced with database in task 6)
        self._jobs: Dict[str, JobMetadata] = {}
        self._idempotency_keys: Dict[str, IdempotencyKey] = {}
        self._folder_hash_index: Dict[str, Set[str]] = {}  # hash -> set of job_ids
        self._batch_hash_index: Dict[str, str] = {}  # batch_hash -> job_id
        
        # Configuration
        self.idempotency_ttl_hours = 24
        self.max_retries = 3
        self.max_batch_size = 50
    
    def generate_job_id(self) -> str:
        """Generate unique job identifier."""
        return str(uuid.uuid4())
    
    def create_idempotency_key(self, device_id: str, key: Optional[str] = None) -> IdempotencyKey:
        """Create or retrieve idempotency key."""
        if key is None:
            key = str(uuid.uuid4())
        
        now = datetime.utcnow()
        expires_at = now + timedelta(hours=self.idempotency_ttl_hours)
        
        idempotency_key = IdempotencyKey(
            key=key,
            device_id=device_id,
            created_at=now,
            expires_at=expires_at
        )
        
        self._idempotency_keys[key] = idempotency_key
        return idempotency_key
    
    def check_idempotency(self, key: str, device_id: str) -> Optional[str]:
        """
        Check if job with idempotency key already exists.
        
        Returns job_id if found, None otherwise.
        """
        if key not in self._idempotency_keys:
            return None
        
        idempotency_key = self._idempotency_keys[key]
        
        # Check if key is expired
        if idempotency_key.is_expired():
            del self._idempotency_keys[key]
            return None
        
        # Check if device matches
        if idempotency_key.device_id != device_id:
            return None
        
        # Find job with this idempotency key
        for job_id, job in self._jobs.items():
            if job.idempotency_key == key and job.device_id == device_id:
                return job_id
        
        return None
    
    def check_folder_duplicates(self, folder_hashes: List[str]) -> List[str]:
        """
        Check for existing jobs with overlapping folder hashes.
        
        Returns list of job IDs that have overlapping folders.
        """
        overlapping_jobs = set()
        
        for folder_hash in folder_hashes:
            if folder_hash in self._folder_hash_index:
                overlapping_jobs.update(self._folder_hash_index[folder_hash])
        
        return list(overlapping_jobs)
    
    def check_batch_duplicate(self, batch_hash: str) -> Optional[str]:
        """
        Check if exact batch already exists.
        
        Returns job_id if found, None otherwise.
        """
        return self._batch_hash_index.get(batch_hash)
    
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
        # Check idempotency first
        if idempotency_key:
            existing_job_id = self.check_idempotency(idempotency_key, device_id)
            if existing_job_id:
                return self._jobs[existing_job_id], True
        
        # Generate folder hashes
        folder_hashes = []
        for folder in comic_folders:
            folder_hash = FolderHasher.generate_folder_hash(
                folder.get("name", "unknown"),
                folder.get("image_count", 0),
                folder.get("total_size_bytes", 0)
            )
            folder_hashes.append(folder_hash)
            
            # Update folder name with hash for tracking
            folder["folder_hash"] = folder_hash
        
        # Generate batch hash
        batch_hash = FolderHasher.generate_batch_hash(folder_hashes)
        
        # Check for exact batch duplicate
        existing_batch_job = self.check_batch_duplicate(batch_hash)
        if existing_batch_job and existing_batch_job in self._jobs:
            existing_job = self._jobs[existing_batch_job]
            if existing_job.device_id == device_id:
                # Mark as duplicate and return existing job
                return existing_job, True
        
        # Create new job
        job_id = self.generate_job_id()
        now = datetime.utcnow()
        
        job_data = {
            "schema_version": CURRENT_SCHEMA_VERSION.value,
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
        
        # Store job
        self._jobs[job_id] = job
        
        # Update indices
        for folder_hash in folder_hashes:
            if folder_hash not in self._folder_hash_index:
                self._folder_hash_index[folder_hash] = set()
            self._folder_hash_index[folder_hash].add(job_id)
        
        self._batch_hash_index[batch_hash] = job_id
        
        # Create idempotency key if provided
        if idempotency_key:
            self.create_idempotency_key(device_id, idempotency_key)
        
        return job, False
    
    def get_job(self, job_id: str) -> Optional[JobMetadata]:
        """Get job by ID."""
        return self._jobs.get(job_id)
    
    def update_job(self, job_id: str, **updates) -> bool:
        """Update job with new data."""
        if job_id not in self._jobs:
            return False
        
        job = self._jobs[job_id]
        for key, value in updates.items():
            if hasattr(job, key):
                setattr(job, key, value)
        
        job.updated_at = datetime.utcnow()
        return True
    
    def list_jobs(
        self,
        device_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[JobMetadata]:
        """List jobs with optional filtering."""
        jobs = list(self._jobs.values())
        
        if device_id:
            jobs = [job for job in jobs if job.device_id == device_id]
        
        if status_filter:
            jobs = [job for job in jobs if job.status == status_filter]
        
        # Sort by created_at descending
        jobs.sort(key=lambda x: x.created_at, reverse=True)
        
        if limit:
            jobs = jobs[:limit]
        
        return jobs
    
    def cleanup_expired_keys(self) -> int:
        """Remove expired idempotency keys. Returns count of removed keys."""
        expired_keys = [
            key for key, idem_key in self._idempotency_keys.items()
            if idem_key.is_expired()
        ]
        
        for key in expired_keys:
            del self._idempotency_keys[key]
        
        return len(expired_keys)
    
    def get_duplicate_analysis(self, job_id: str) -> Dict[str, Any]:
        """Get detailed duplicate analysis for a job."""
        if job_id not in self._jobs:
            return {"error": "Job not found"}
        
        job = self._jobs[job_id]
        
        # Find folder overlaps
        folder_overlaps = self.check_folder_duplicates(job.folder_hashes)
        folder_overlaps = [jid for jid in folder_overlaps if jid != job_id]
        
        # Find batch duplicates
        batch_duplicate = self.check_batch_duplicate(job.batch_hash)
        if batch_duplicate == job_id:
            batch_duplicate = None
        
        return {
            "job_id": job_id,
            "batch_hash": job.batch_hash,
            "folder_hashes": job.folder_hashes,
            "folder_overlaps": folder_overlaps,
            "batch_duplicate": batch_duplicate,
            "is_duplicate": job.duplicate_of is not None,
            "duplicate_of": job.duplicate_of
        }


# ============================================================================
# Global Job Manager Instance
# ============================================================================

# Global instance (will be replaced with database-backed version in task 6)
_job_manager: Optional[JobManager] = None


def get_job_manager() -> JobManager:
    """Get global job manager instance."""
    global _job_manager
    if _job_manager is None:
        _job_manager = JobManager()
    return _job_manager


# ============================================================================
# Utility Functions
# ============================================================================

def validate_job_schema(job_data: Dict[str, Any]) -> bool:
    """Validate job data against current schema."""
    try:
        JobSchemaMigrator.migrate_to_current(job_data)
        return True
    except Exception:
        return False


def export_job_schema() -> Dict[str, Any]:
    """Export current job schema for documentation."""
    return {
        "current_version": CURRENT_SCHEMA_VERSION.value,
        "supported_versions": [v.value for v in JobSchemaVersion],
        "schema": JobMetadata.schema(),
        "migration_path": {
            "1.0": "Adds idempotency_key, folder_hashes, batch_hash, and extended metadata",
            "1.1": "Current version"
        }
    }