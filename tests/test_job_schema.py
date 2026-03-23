"""
Unit tests for job schema and idempotency management.

Tests cover:
- Job schema validation and versioning
- Idempotency key functionality
- Deduplication logic
- Schema migration compatibility
"""

import pytest
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any

from app.job_schema import (
    JobManager, JobMetadata, JobSchemaVersion, JobSchemaMigrator,
    IdempotencyKey, FolderHasher, get_job_manager,
    JobMetadataV1_0, JobMetadataV1_1, CURRENT_SCHEMA_VERSION,
    validate_job_schema, export_job_schema
)


class TestJobSchemaVersioning:
    """Test job schema versioning and validation."""
    
    def test_current_schema_version(self):
        """Test that current schema version is correctly set."""
        assert CURRENT_SCHEMA_VERSION == JobSchemaVersion.V1_1
    
    def test_job_metadata_v1_1_creation(self):
        """Test creating JobMetadata with v1.1 schema."""
        job_data = {
            "job_id": str(uuid.uuid4()),
            "device_id": "test-device",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "status": "queued",
            "comic_folders": [
                {
                    "name": "test-comic",
                    "image_count": 10,
                    "total_size_bytes": 1024000
                }
            ],
            "processing_options": {
                "analysis_depth": "detailed",
                "language": "en"
            }
        }
        
        job = JobMetadata(**job_data)
        
        assert job.schema_version == JobSchemaVersion.V1_1.value
        assert job.job_id == job_data["job_id"]
        assert job.device_id == job_data["device_id"]
        assert job.status == "queued"
        assert len(job.comic_folders) == 1
        assert job.progress == 0.0
        assert job.priority == 0
        assert job.retry_count == 0
    
    def test_job_metadata_validation(self):
        """Test job metadata field validation."""
        # Test priority validation
        with pytest.raises(ValueError):
            JobMetadata(
                job_id=str(uuid.uuid4()),
                device_id="test",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                status="queued",
                comic_folders=[],
                processing_options={},
                priority=-1  # Invalid priority
            )
        
        with pytest.raises(ValueError):
            JobMetadata(
                job_id=str(uuid.uuid4()),
                device_id="test",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                status="queued",
                comic_folders=[],
                processing_options={},
                priority=11  # Invalid priority
            )
        
        # Test progress validation
        with pytest.raises(ValueError):
            JobMetadata(
                job_id=str(uuid.uuid4()),
                device_id="test",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                status="queued",
                comic_folders=[],
                processing_options={},
                progress=-1.0  # Invalid progress
            )
    
    def test_job_metadata_methods(self):
        """Test JobMetadata helper methods."""
        job = JobMetadata(
            job_id=str(uuid.uuid4()),
            device_id="test",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            status="queued",
            comic_folders=[],
            processing_options={}
        )
        
        # Test update_progress
        job.update_progress(50.0, "processing images")
        assert job.progress == 50.0
        assert job.custom_metadata["current_task"] == "processing images"
        
        # Test mark_started
        job.mark_started()
        assert job.status == "processing"
        assert job.started_at is not None
        
        # Test mark_completed
        results = {"analysis": "complete"}
        job.mark_completed(results)
        assert job.status == "completed"
        assert job.completed_at is not None
        assert job.progress == 100.0
        assert job.results == results
        
        # Test mark_failed
        job_failed = JobMetadata(
            job_id=str(uuid.uuid4()),
            device_id="test",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            status="processing",
            comic_folders=[],
            processing_options={}
        )
        
        job_failed.mark_failed("GPU error", "resource")
        assert job_failed.status == "failed"
        assert job_failed.completed_at is not None
        assert job_failed.error_message == "GPU error"
        assert job_failed.error_category == "resource"
        assert job_failed.retry_count == 1
        
        # Test can_retry
        assert job_failed.can_retry()
        
        # Exceed max retries
        job_failed.retry_count = 3
        assert not job_failed.can_retry()
    
    def test_validate_job_schema(self):
        """Test job schema validation function."""
        valid_job_data = {
            "schema_version": "1.1",
            "job_id": str(uuid.uuid4()),
            "device_id": "test",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "status": "queued",
            "comic_folders": [],
            "processing_options": {}
        }
        
        assert validate_job_schema(valid_job_data) is True
        
        # Test invalid schema
        invalid_job_data = {
            "job_id": str(uuid.uuid4()),
            # Missing required fields
        }
        
        assert validate_job_schema(invalid_job_data) is False
    
    def test_export_job_schema(self):
        """Test job schema export function."""
        schema_info = export_job_schema()
        
        assert "current_version" in schema_info
        assert "supported_versions" in schema_info
        assert "schema" in schema_info
        assert "migration_path" in schema_info
        
        assert schema_info["current_version"] == CURRENT_SCHEMA_VERSION.value
        assert JobSchemaVersion.V1_0.value in schema_info["supported_versions"]
        assert JobSchemaVersion.V1_1.value in schema_info["supported_versions"]


class TestSchemaMigration:
    """Test schema migration functionality."""
    
    def test_detect_version(self):
        """Test schema version detection."""
        # Test v1.0 detection
        v1_0_data = {"schema_version": "1.0"}
        assert JobSchemaMigrator.detect_version(v1_0_data) == JobSchemaVersion.V1_0
        
        # Test v1.1 detection
        v1_1_data = {"schema_version": "1.1"}
        assert JobSchemaMigrator.detect_version(v1_1_data) == JobSchemaVersion.V1_1
        
        # Test default version for missing schema_version
        no_version_data = {}
        assert JobSchemaMigrator.detect_version(no_version_data) == JobSchemaVersion.V1_0
        
        # Test unknown version raises error
        unknown_version_data = {"schema_version": "2.0"}
        with pytest.raises(ValueError, match="Unknown schema version"):
            JobSchemaMigrator.detect_version(unknown_version_data)
    
    def test_migrate_v1_0_to_v1_1(self):
        """Test migration from v1.0 to v1.1."""
        v1_0_data = {
            "schema_version": "1.0",
            "job_id": str(uuid.uuid4()),
            "device_id": "test-device",
            "created_at": datetime.utcnow(),
            "status": "queued",
            "comic_folders": [
                {
                    "name": "test-comic",
                    "image_count": 5,
                    "total_size_bytes": 512000
                }
            ],
            "processing_options": {
                "analysis_depth": "basic"
            }
        }
        
        migrated_job = JobSchemaMigrator.migrate_to_current(v1_0_data)
        
        assert migrated_job.schema_version == JobSchemaVersion.V1_1.value
        assert migrated_job.job_id == v1_0_data["job_id"]
        assert migrated_job.device_id == v1_0_data["device_id"]
        assert migrated_job.status == v1_0_data["status"]
        
        # Check that new v1.1 fields are populated
        assert len(migrated_job.folder_hashes) == 1
        assert migrated_job.batch_hash is not None
        assert migrated_job.custom_metadata["migrated_from"] == "v1.0"
        assert migrated_job.updated_at is not None
        assert migrated_job.priority == 0
        assert migrated_job.retry_count == 0
    
    def test_migrate_current_version(self):
        """Test migration of current version (should return as-is)."""
        v1_1_data = {
            "schema_version": "1.1",
            "job_id": str(uuid.uuid4()),
            "device_id": "test-device",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "status": "queued",
            "comic_folders": [],
            "processing_options": {}
        }
        
        migrated_job = JobSchemaMigrator.migrate_to_current(v1_1_data)
        
        assert migrated_job.schema_version == JobSchemaVersion.V1_1.value
        assert migrated_job.job_id == v1_1_data["job_id"]
    
    def test_migrate_unsupported_version(self):
        """Test migration of unsupported version raises error."""
        unsupported_data = {
            "schema_version": "3.0",
            "job_id": str(uuid.uuid4())
        }
        
        with pytest.raises(ValueError, match="Unknown schema version"):
            JobSchemaMigrator.migrate_to_current(unsupported_data)


class TestIdempotencyKey:
    """Test idempotency key functionality."""
    
    def test_idempotency_key_creation(self):
        """Test creating idempotency keys."""
        key = "test-key"
        device_id = "test-device"
        created_at = datetime.utcnow()
        expires_at = created_at + timedelta(hours=24)
        
        idem_key = IdempotencyKey(
            key=key,
            device_id=device_id,
            created_at=created_at,
            expires_at=expires_at
        )
        
        assert idem_key.key == key
        assert idem_key.device_id == device_id
        assert idem_key.created_at == created_at
        assert idem_key.expires_at == expires_at
        assert not idem_key.is_expired()
    
    def test_idempotency_key_expiration(self):
        """Test idempotency key expiration."""
        # Create expired key
        expired_key = IdempotencyKey(
            key="expired-key",
            device_id="test-device",
            created_at=datetime.utcnow() - timedelta(hours=25),
            expires_at=datetime.utcnow() - timedelta(hours=1)
        )
        
        assert expired_key.is_expired()
        
        # Create non-expired key
        valid_key = IdempotencyKey(
            key="valid-key",
            device_id="test-device",
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        
        assert not valid_key.is_expired()
    
    def test_idempotency_key_serialization(self):
        """Test idempotency key to/from dict conversion."""
        key = IdempotencyKey(
            key="test-key",
            device_id="test-device",
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(hours=24)
        )
        
        # Test to_dict
        key_dict = key.to_dict()
        assert key_dict["key"] == key.key
        assert key_dict["device_id"] == key.device_id
        assert isinstance(key_dict["created_at"], str)
        assert isinstance(key_dict["expires_at"], str)
        
        # Test from_dict
        restored_key = IdempotencyKey.from_dict(key_dict)
        assert restored_key.key == key.key
        assert restored_key.device_id == key.device_id
        assert restored_key.created_at == key.created_at
        assert restored_key.expires_at == key.expires_at


class TestFolderHasher:
    """Test folder hashing and deduplication functionality."""
    
    def test_generate_folder_hash(self):
        """Test folder hash generation."""
        folder_name = "test-comic"
        image_count = 10
        total_size = 1024000
        
        hash1 = FolderHasher.generate_folder_hash(folder_name, image_count, total_size)
        hash2 = FolderHasher.generate_folder_hash(folder_name, image_count, total_size)
        
        # Same inputs should produce same hash
        assert hash1 == hash2
        assert len(hash1) == 16  # Should be 16 characters (truncated SHA256)
        
        # Different inputs should produce different hashes
        hash3 = FolderHasher.generate_folder_hash("different-comic", image_count, total_size)
        assert hash1 != hash3
        
        hash4 = FolderHasher.generate_folder_hash(folder_name, 20, total_size)
        assert hash1 != hash4
        
        hash5 = FolderHasher.generate_folder_hash(folder_name, image_count, 2048000)
        assert hash1 != hash5
    
    def test_generate_file_checksum(self):
        """Test file checksum generation."""
        content1 = b"test file content"
        content2 = b"different content"
        
        checksum1 = FolderHasher.generate_file_checksum(content1)
        checksum2 = FolderHasher.generate_file_checksum(content1)
        checksum3 = FolderHasher.generate_file_checksum(content2)
        
        # Same content should produce same checksum
        assert checksum1 == checksum2
        assert len(checksum1) == 64  # Full SHA256 hash
        
        # Different content should produce different checksums
        assert checksum1 != checksum3
    
    def test_generate_batch_hash(self):
        """Test batch hash generation."""
        folder_hashes = ["hash1", "hash2", "hash3"]
        
        batch_hash1 = FolderHasher.generate_batch_hash(folder_hashes)
        batch_hash2 = FolderHasher.generate_batch_hash(folder_hashes)
        
        # Same folder hashes should produce same batch hash
        assert batch_hash1 == batch_hash2
        assert len(batch_hash1) == 16
        
        # Order shouldn't matter (hashes are sorted internally)
        shuffled_hashes = ["hash3", "hash1", "hash2"]
        batch_hash3 = FolderHasher.generate_batch_hash(shuffled_hashes)
        assert batch_hash1 == batch_hash3
        
        # Different folder hashes should produce different batch hash
        different_hashes = ["hash1", "hash2", "hash4"]
        batch_hash4 = FolderHasher.generate_batch_hash(different_hashes)
        assert batch_hash1 != batch_hash4


class TestJobManager:
    """Test JobManager functionality."""
    
    def setup_method(self):
        """Set up test environment."""
        # Create fresh job manager for each test
        self.job_manager = JobManager()
        self.device_id = "test-device-123"
        self.comic_folders = [
            {
                "name": "test-comic-1",
                "image_count": 10,
                "total_size_bytes": 1024000
            },
            {
                "name": "test-comic-2", 
                "image_count": 15,
                "total_size_bytes": 2048000
            }
        ]
        self.processing_options = {
            "analysis_depth": "detailed",
            "language": "en"
        }
    
    def test_generate_job_id(self):
        """Test job ID generation."""
        job_id1 = self.job_manager.generate_job_id()
        job_id2 = self.job_manager.generate_job_id()
        
        assert job_id1 != job_id2
        assert len(job_id1) == 36  # UUID4 format
        assert len(job_id2) == 36
    
    def test_create_job_basic(self):
        """Test basic job creation."""
        job, is_duplicate = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        assert not is_duplicate
        assert job.device_id == self.device_id
        assert job.status == "queued"
        assert len(job.comic_folders) == 2
        assert job.processing_options == self.processing_options
        assert len(job.folder_hashes) == 2
        assert job.batch_hash is not None
        assert job.priority == 0
    
    def test_create_job_with_idempotency(self):
        """Test job creation with idempotency key."""
        idempotency_key = "test-idem-key"
        
        # Create first job
        job1, is_duplicate1 = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options,
            idempotency_key=idempotency_key
        )
        
        assert not is_duplicate1
        assert job1.idempotency_key == idempotency_key
        
        # Create second job with same idempotency key
        job2, is_duplicate2 = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options,
            idempotency_key=idempotency_key
        )
        
        assert is_duplicate2
        assert job2.job_id == job1.job_id  # Should return same job
    
    def test_create_job_with_priority(self):
        """Test job creation with priority."""
        job, is_duplicate = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options,
            priority=5
        )
        
        assert not is_duplicate
        assert job.priority == 5
    
    def test_check_idempotency(self):
        """Test idempotency checking."""
        idempotency_key = "test-key"
        
        # No existing job
        result = self.job_manager.check_idempotency(idempotency_key, self.device_id)
        assert result is None
        
        # Create job with idempotency key
        job, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options,
            idempotency_key=idempotency_key
        )
        
        # Check idempotency returns job ID
        result = self.job_manager.check_idempotency(idempotency_key, self.device_id)
        assert result == job.job_id
        
        # Different device should not find job
        result = self.job_manager.check_idempotency(idempotency_key, "different-device")
        assert result is None
    
    def test_check_folder_duplicates(self):
        """Test folder duplicate detection."""
        # Create first job
        job1, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        # Check for overlaps with same folders
        overlapping_jobs = self.job_manager.check_folder_duplicates(job1.folder_hashes)
        assert job1.job_id in overlapping_jobs
        
        # Check for overlaps with partial match
        partial_folders = [self.comic_folders[0]]  # Only first folder
        job2, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=partial_folders,
            processing_options=self.processing_options
        )
        
        overlapping_jobs = self.job_manager.check_folder_duplicates(job2.folder_hashes)
        assert job1.job_id in overlapping_jobs
        assert job2.job_id in overlapping_jobs
    
    def test_check_batch_duplicate(self):
        """Test batch duplicate detection."""
        # Create first job
        job1, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        # Check for exact batch duplicate
        duplicate_job_id = self.job_manager.check_batch_duplicate(job1.batch_hash)
        assert duplicate_job_id == job1.job_id
        
        # Check for non-existent batch
        fake_hash = "nonexistent-hash"
        duplicate_job_id = self.job_manager.check_batch_duplicate(fake_hash)
        assert duplicate_job_id is None
    
    def test_batch_duplicate_prevention(self):
        """Test that exact batch duplicates are detected and prevented."""
        # Create first job
        job1, is_duplicate1 = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        assert not is_duplicate1
        
        # Try to create exact duplicate batch
        job2, is_duplicate2 = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,  # Same folders
            processing_options=self.processing_options
        )
        
        assert is_duplicate2
        assert job2.job_id == job1.job_id  # Should return existing job
    
    def test_get_job(self):
        """Test job retrieval."""
        # Create job
        job, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        # Retrieve job
        retrieved_job = self.job_manager.get_job(job.job_id)
        assert retrieved_job is not None
        assert retrieved_job.job_id == job.job_id
        assert retrieved_job.device_id == job.device_id
        
        # Try to retrieve non-existent job
        non_existent_job = self.job_manager.get_job("non-existent-id")
        assert non_existent_job is None
    
    def test_update_job(self):
        """Test job updates."""
        # Create job
        job, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        # Update job
        success = self.job_manager.update_job(
            job.job_id,
            status="processing",
            progress=50.0
        )
        
        assert success
        
        # Verify updates
        updated_job = self.job_manager.get_job(job.job_id)
        assert updated_job.status == "processing"
        assert updated_job.progress == 50.0
        
        # Try to update non-existent job
        success = self.job_manager.update_job("non-existent-id", status="failed")
        assert not success
    
    def test_list_jobs(self):
        """Test job listing with filtering."""
        # Create multiple jobs
        job1, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        job2, _ = self.job_manager.create_job(
            device_id="different-device",
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        # Update job1 status
        self.job_manager.update_job(job1.job_id, status="processing")
        
        # List all jobs for device
        device_jobs = self.job_manager.list_jobs(device_id=self.device_id)
        assert len(device_jobs) == 1
        assert device_jobs[0].job_id == job1.job_id
        
        # List jobs with status filter
        processing_jobs = self.job_manager.list_jobs(
            device_id=self.device_id,
            status_filter="processing"
        )
        assert len(processing_jobs) == 1
        assert processing_jobs[0].job_id == job1.job_id
        
        # List jobs with status filter (no matches)
        completed_jobs = self.job_manager.list_jobs(
            device_id=self.device_id,
            status_filter="completed"
        )
        assert len(completed_jobs) == 0
        
        # List jobs with limit
        limited_jobs = self.job_manager.list_jobs(limit=1)
        assert len(limited_jobs) == 1
    
    def test_cleanup_expired_keys(self):
        """Test cleanup of expired idempotency keys."""
        # Create idempotency key manually (expired)
        expired_key = IdempotencyKey(
            key="expired-key",
            device_id=self.device_id,
            created_at=datetime.utcnow() - timedelta(hours=25),
            expires_at=datetime.utcnow() - timedelta(hours=1)
        )
        self.job_manager._idempotency_keys["expired-key"] = expired_key
        
        # Create valid idempotency key
        valid_key = IdempotencyKey(
            key="valid-key",
            device_id=self.device_id,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        self.job_manager._idempotency_keys["valid-key"] = valid_key
        
        # Cleanup expired keys
        removed_count = self.job_manager.cleanup_expired_keys()
        
        assert removed_count == 1
        assert "expired-key" not in self.job_manager._idempotency_keys
        assert "valid-key" in self.job_manager._idempotency_keys
    
    def test_get_duplicate_analysis(self):
        """Test duplicate analysis functionality."""
        # Create job
        job, _ = self.job_manager.create_job(
            device_id=self.device_id,
            comic_folders=self.comic_folders,
            processing_options=self.processing_options
        )
        
        # Get duplicate analysis
        analysis = self.job_manager.get_duplicate_analysis(job.job_id)
        
        assert "job_id" in analysis
        assert "batch_hash" in analysis
        assert "folder_hashes" in analysis
        assert "folder_overlaps" in analysis
        assert "batch_duplicate" in analysis
        assert "is_duplicate" in analysis
        assert "duplicate_of" in analysis
        
        assert analysis["job_id"] == job.job_id
        assert analysis["batch_hash"] == job.batch_hash
        assert analysis["folder_hashes"] == job.folder_hashes
        assert not analysis["is_duplicate"]
        assert analysis["duplicate_of"] is None
        
        # Test with non-existent job
        analysis = self.job_manager.get_duplicate_analysis("non-existent-id")
        assert "error" in analysis
        assert analysis["error"] == "Job not found"


class TestGlobalJobManager:
    """Test global job manager instance."""
    
    def test_get_job_manager_singleton(self):
        """Test that get_job_manager returns singleton instance."""
        manager1 = get_job_manager()
        manager2 = get_job_manager()
        
        assert manager1 is manager2
        assert isinstance(manager1, JobManager)


class TestJobSchemaIntegration:
    """Integration tests for job schema with API compatibility."""
    
    def test_job_creation_with_api_data(self):
        """Test job creation with data from API requests."""
        job_manager = JobManager()
        
        # Simulate API request data
        api_comic_folders = [
            {
                "name": "Comic Volume 1",
                "image_count": 20,
                "total_size_bytes": 5242880,
                "folder_hash": None  # Will be generated
            }
        ]
        
        api_processing_options = {
            "analysis_depth": "comprehensive",
            "language": "en",
            "include_nsfw": False,
            "max_characters": 15,
            "generate_embeddings": True
        }
        
        # Create job
        job, is_duplicate = job_manager.create_job(
            device_id="mobile-app-123",
            comic_folders=api_comic_folders,
            processing_options=api_processing_options,
            idempotency_key="api-request-456",
            priority=3
        )
        
        assert not is_duplicate
        assert job.device_id == "mobile-app-123"
        assert job.idempotency_key == "api-request-456"
        assert job.priority == 3
        assert len(job.folder_hashes) == 1
        assert job.comic_folders[0]["folder_hash"] is not None
        
        # Verify folder hash was added to comic folder data
        assert "folder_hash" in job.comic_folders[0]
        assert job.comic_folders[0]["folder_hash"] in job.folder_hashes
    
    def test_schema_compatibility_across_versions(self):
        """Test that different schema versions can coexist."""
        # Create v1.0 job data
        v1_0_job_data = {
            "schema_version": "1.0",
            "job_id": str(uuid.uuid4()),
            "device_id": "legacy-device",
            "created_at": datetime.utcnow(),
            "status": "completed",
            "comic_folders": [
                {
                    "name": "Legacy Comic",
                    "image_count": 12,
                    "total_size_bytes": 3145728
                }
            ],
            "processing_options": {
                "analysis_depth": "basic"
            }
        }
        
        # Migrate to current version
        migrated_job = JobSchemaMigrator.migrate_to_current(v1_0_job_data)
        
        # Verify migration preserved data and added new fields
        assert migrated_job.schema_version == CURRENT_SCHEMA_VERSION.value
        assert migrated_job.job_id == v1_0_job_data["job_id"]
        assert migrated_job.device_id == v1_0_job_data["device_id"]
        assert migrated_job.status == v1_0_job_data["status"]
        assert len(migrated_job.comic_folders) == 1
        assert migrated_job.comic_folders[0]["name"] == "Legacy Comic"
        
        # Verify new v1.1 fields are present
        assert len(migrated_job.folder_hashes) == 1
        assert migrated_job.batch_hash is not None
        assert migrated_job.updated_at is not None
        assert migrated_job.priority == 0
        assert migrated_job.retry_count == 0
        assert "migrated_from" in migrated_job.custom_metadata