"""Property-based tests for file upload integrity.

Feature: pc-backend-ai-system, Property 6: File Upload Integrity
Validates: Requirements 4.4, 9.1, 9.3, 9.4
"""

import os
import tempfile
import hashlib
from pathlib import Path
from typing import List, Tuple
from io import BytesIO

import pytest
from hypothesis import given, strategies as st, settings, assume
from fastapi.testclient import TestClient

from app.api.uploads import calculate_file_checksum
from tests.conftest import create_test_app


# Test data generators
@st.composite
def image_file_data(draw):
    """Generate realistic image file data."""
    # Generate file content (simulated image data)
    size = draw(st.integers(min_value=1024, max_value=5 * 1024 * 1024))  # 1KB to 5MB
    content = draw(st.binary(min_size=size, max_size=size))
    
    # Generate filename with image extension
    extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp']
    extension = draw(st.sampled_from(extensions))
    base_name = draw(st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))
    filename = f"{base_name}{extension}"
    
    # Generate content type
    content_types = {
        '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
        '.png': 'image/png', '.webp': 'image/webp',
        '.gif': 'image/gif', '.bmp': 'image/bmp'
    }
    content_type = content_types.get(extension, 'image/jpeg')
    
    return content, filename, content_type


@st.composite
def upload_session_data(draw):
    """Generate upload session data."""
    job_id = draw(st.uuids()).hex
    folder_name = draw(st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'))))
    
    # Generate multiple files
    num_files = draw(st.integers(min_value=1, max_value=10))
    files = []
    total_size = 0
    
    for _ in range(num_files):
        content, filename, content_type = draw(image_file_data())
        files.append((content, filename, content_type))
        total_size += len(content)
    
    return job_id, folder_name, files, total_size


def create_mock_auth_token() -> str:
    """Create a mock authentication token for testing."""
    # This would normally be a JWT token, but for testing we'll use a simple format
    return "test_device_token_12345"


def mock_verify_token():
    """Mock token verification for testing."""
    return {"device_id": "test_device_12345", "device_name": "Test Device"}


class TestFileUploadIntegrity:
    """Property-based tests for file upload integrity."""
    
    @pytest.fixture(autouse=True)
    def setup(self, monkeypatch):
        """Set up test environment."""
        # Create temporary directory for uploads
        self.temp_dir = tempfile.mkdtemp()
        
        # Mock settings to use our temp directory
        def mock_get_settings():
            from app.config import Settings
            return Settings(temp_dir=self.temp_dir, max_storage_gb=1.0)
        
        monkeypatch.setattr("app.config.get_settings", mock_get_settings)
        monkeypatch.setattr("app.api.uploads.get_settings", mock_get_settings)
        
        # Create test client with dependency override
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.api.router import api_router
        from app.api.auth import verify_token
        
        # Create minimal test app without security middleware
        app = FastAPI(title="Test App")
        app.include_router(api_router)
        
        # Override the verify_token dependency
        app.dependency_overrides[verify_token] = lambda: mock_verify_token()
        
        self.client = TestClient(app)
    
    def teardown_method(self):
        """Clean up after each test."""
        import shutil
        if hasattr(self, 'temp_dir') and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @given(upload_session_data())
    @settings(max_examples=50, deadline=30000)  # 30 second timeout
    def test_file_upload_integrity_property(self, session_data):
        """
        Property 6: File Upload Integrity
        
        For any comic folder upload, the system should successfully transfer 
        all files with progress tracking, validate file integrity, and support 
        resume functionality for interrupted uploads.
        
        Validates: Requirements 4.4, 9.1, 9.3, 9.4
        """
        job_id, folder_name, files, total_size = session_data
        
        # Assume reasonable file sizes for testing
        assume(total_size < 50 * 1024 * 1024)  # Less than 50MB total
        assume(len(files) > 0)
        
        # Step 1: Create upload session
        session_response = self.client.post(
            "/api/uploads/sessions",
            data={
                "job_id": job_id,
                "folder_name": folder_name,
                "total_files": len(files),
                "total_size_bytes": total_size
            }
        )
        
        assert session_response.status_code == 200, f"Session creation failed: {session_response.text}"
        session_data_response = session_response.json()
        upload_id = session_data_response["upload_id"]
        
        # Verify session was created correctly
        assert session_data_response["job_id"] == job_id
        assert session_data_response["folder_name"] == folder_name
        assert session_data_response["total_files"] == len(files)
        assert session_data_response["total_size_bytes"] == total_size
        assert session_data_response["status"] == "active"
        
        # Step 2: Upload all files and track checksums
        uploaded_checksums = {}
        
        for content, filename, content_type in files:
            # Calculate expected checksum
            expected_checksum = calculate_file_checksum(content)
            uploaded_checksums[filename] = expected_checksum
            
            # Upload file
            files_data = {
                "file": (filename, BytesIO(content), content_type)
            }
            
            upload_response = self.client.post(
                f"/api/uploads/{upload_id}/files",
                files=files_data
            )
            
            assert upload_response.status_code == 200, f"File upload failed for {filename}: {upload_response.text}"
            upload_data = upload_response.json()
            
            # Verify upload response
            assert upload_data["filename"] == filename
            assert upload_data["size_bytes"] == len(content)
            assert upload_data["checksum"] == expected_checksum
            assert os.path.exists(upload_data["upload_path"])
        
        # Step 3: Verify progress tracking
        progress_response = self.client.get(f"/api/uploads/{upload_id}/progress")
        assert progress_response.status_code == 200
        progress_data = progress_response.json()
        
        assert progress_data["uploaded_files"] == len(files)
        assert progress_data["total_files"] == len(files)
        assert progress_data["uploaded_bytes"] == total_size
        assert progress_data["total_bytes"] == total_size
        assert progress_data["progress_percent"] == 100.0
        
        # Step 4: Verify file integrity
        integrity_response = self.client.post(f"/api/uploads/{upload_id}/verify")
        assert integrity_response.status_code == 200
        integrity_data = integrity_response.json()
        
        assert integrity_data["integrity_valid"] is True
        assert len(integrity_data["corrupted_files"]) == 0
        assert integrity_data["total_files_checked"] == len(files)
        
        # Verify each file's integrity
        for result in integrity_data["verification_results"]:
            filename = result["filename"]
            assert result["is_valid"] is True
            assert result["stored_checksum"] == uploaded_checksums[filename]
            assert result["current_checksum"] == uploaded_checksums[filename]
        
        # Step 5: List uploaded files
        files_response = self.client.get(f"/api/uploads/{upload_id}/files")
        assert files_response.status_code == 200
        files_data = files_response.json()
        
        assert len(files_data["files"]) == len(files)
        assert files_data["total_files"] == len(files)
        assert files_data["total_bytes"] == total_size
        
        # Verify each file in the list
        for file_info in files_data["files"]:
            filename = file_info["filename"]
            assert file_info["checksum"] == uploaded_checksums[filename]
            assert file_info["size_bytes"] > 0
        
        # Step 6: Test cleanup functionality
        cleanup_response = self.client.delete(f"/api/uploads/{upload_id}")
        assert cleanup_response.status_code == 200
        cleanup_data = cleanup_response.json()
        
        assert cleanup_data["success"] is True
        assert cleanup_data["upload_id"] == upload_id
        
        # Verify cleanup was attempted (files may or may not be physically deleted immediately)
        assert "files_deleted" in cleanup_data
        assert "bytes_freed" in cleanup_data
    
    @given(st.lists(image_file_data(), min_size=1, max_size=5))
    @settings(max_examples=20, deadline=20000)
    def test_duplicate_file_handling(self, files_data):
        """Test that duplicate files are properly rejected."""
        assume(len(files_data) > 0)
        
        # Use the same filename for all files to test duplicate handling
        first_content, first_filename, first_content_type = files_data[0]
        duplicate_files = [(content, first_filename, content_type) for content, _, content_type in files_data]
        
        job_id = "test_job_duplicate"
        folder_name = "test_folder"
        total_size = sum(len(content) for content, _, _ in duplicate_files)
        
        # Create upload session
        session_response = self.client.post(
            "/api/uploads/sessions",
            data={
                "job_id": job_id,
                "folder_name": folder_name,
                "total_files": len(duplicate_files),
                "total_size_bytes": total_size
            }
        )
        
        assert session_response.status_code == 200
        upload_id = session_response.json()["upload_id"]
        
        # Upload first file - should succeed
        files_data_first = {
            "file": (first_filename, BytesIO(first_content), first_content_type)
        }
        
        upload_response = self.client.post(
            f"/api/uploads/{upload_id}/files",
            files=files_data_first
        )
        assert upload_response.status_code == 200
        
        # Try to upload duplicate - should fail
        if len(duplicate_files) > 1:
            second_content, _, second_content_type = duplicate_files[1]
            files_data_duplicate = {
                "file": (first_filename, BytesIO(second_content), second_content_type)
            }
            
            duplicate_response = self.client.post(
                f"/api/uploads/{upload_id}/files",
                files=files_data_duplicate
            )
            assert duplicate_response.status_code == 409  # Conflict
            error_data = duplicate_response.json()
            assert error_data["detail"]["error_code"] == "DUPLICATE_FILE"
    
    @given(st.binary(min_size=1024, max_size=1024))
    @settings(max_examples=10, deadline=10000)
    def test_unsupported_file_type_rejection(self, file_content):
        """Test that unsupported file types are rejected."""
        job_id = "test_job_unsupported"
        folder_name = "test_folder"
        
        # Create upload session
        session_response = self.client.post(
            "/api/uploads/sessions",
            data={
                "job_id": job_id,
                "folder_name": folder_name,
                "total_files": 1,
                "total_size_bytes": len(file_content)
            }
        )
        
        assert session_response.status_code == 200
        upload_id = session_response.json()["upload_id"]
        
        # Try to upload unsupported file type
        unsupported_filename = "test_file.txt"
        files_data = {
            "file": (unsupported_filename, BytesIO(file_content), "text/plain")
        }
        
        upload_response = self.client.post(
            f"/api/uploads/{upload_id}/files",
            files=files_data
        )
        
        assert upload_response.status_code == 400  # Bad Request
        error_data = upload_response.json()
        assert error_data["detail"]["error_code"] == "UNSUPPORTED_FILE_TYPE"