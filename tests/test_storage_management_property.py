"""Property-based tests for storage management.

Feature: pc-backend-ai-system, Property 17: Storage Management
Validates: Requirements 9.5, 10.3, 10.5
"""

import os
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Tuple

import pytest
from hypothesis import given, strategies as st, settings, assume

from app.storage_manager import StorageManager
from app.config import Settings


# Test data generators
@st.composite
def file_age_data(draw):
    """Generate file age data for testing cleanup."""
    # Generate files with different ages
    num_files = draw(st.integers(min_value=1, max_value=20))
    files = []
    
    for i in range(num_files):
        # File size between 1KB and 1MB
        size = draw(st.integers(min_value=1024, max_value=1024*1024))
        
        # Age in hours (0 to 72 hours old)
        age_hours = draw(st.integers(min_value=0, max_value=72))
        
        # Generate unique filename using index to avoid duplicates
        base_name = draw(st.text(min_size=1, max_size=15, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))
        filename = f"{base_name}_{i}.tmp"
        
        files.append((filename, size, age_hours))
    
    return files


@st.composite
def storage_scenario(draw):
    """Generate storage scenario with multiple upload sessions."""
    # Generate upload sessions
    num_sessions = draw(st.integers(min_value=1, max_value=10))
    sessions = []
    
    for _ in range(num_sessions):
        session_id = draw(st.uuids()).hex[:8]
        job_id = draw(st.uuids()).hex
        
        # Files in this session
        num_files = draw(st.integers(min_value=1, max_value=10))
        files = []
        
        for file_idx in range(num_files):
            base_name = draw(st.text(min_size=1, max_size=10, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))
            filename = f"{base_name}_{file_idx}.jpg"  # Make filename unique
            size = draw(st.integers(min_value=1024, max_value=5*1024*1024))  # 1KB to 5MB
            age_hours = draw(st.integers(min_value=0, max_value=48))
            
            files.append((filename, size, age_hours))
        
        sessions.append((session_id, job_id, files))
    
    return sessions


class TestStorageManagement:
    """Property-based tests for storage management."""
    
    @pytest.fixture(autouse=True)
    def setup(self, monkeypatch):
        """Set up test environment."""
        # Create temporary directory for testing
        self.temp_dir = Path(tempfile.mkdtemp())
        
        # Mock settings
        self.mock_settings = Settings(
            temp_dir=str(self.temp_dir),
            max_storage_gb=1.0  # 1GB limit for testing
        )
        
        # Create storage manager with test settings
        self.storage_manager = StorageManager()
        self.storage_manager.temp_dir = self.temp_dir
        self.storage_manager.max_storage_bytes = int(1.0 * (1024 ** 3))  # 1GB
        
        # Mock get_settings
        monkeypatch.setattr("app.storage_manager.get_settings", lambda: self.mock_settings)
    
    def teardown_method(self):
        """Clean up after each test."""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def create_test_file(self, file_path: Path, size: int, age_hours: int):
        """Create a test file with specified size and age."""
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create file with specified size
        with open(file_path, 'wb') as f:
            f.write(b'0' * size)
        
        # Set file modification time to simulate age
        if age_hours > 0:
            old_time = datetime.now() - timedelta(hours=age_hours)
            timestamp = old_time.timestamp()
            os.utime(file_path, (timestamp, timestamp))
    
    @given(file_age_data())
    @settings(max_examples=30, deadline=20000)
    def test_storage_management_property(self, files_data):
        """
        Property 17: Storage Management
        
        For any completed job or low storage condition, the PC Backend should 
        automatically cleanup temporary files and provide manual deletion 
        options when requested.
        
        Validates: Requirements 9.5, 10.3, 10.5
        """
        assume(len(files_data) > 0)
        
        # Create test files with different ages in uploads directory structure
        created_files = []
        total_size = 0
        
        for i, (filename, size, age_hours) in enumerate(files_data):
            # Create files in separate session directories that cleanup_old_files expects
            session_id = f"test_session_{i}"
            file_path = self.temp_dir / "uploads" / session_id / filename
            self.create_test_file(file_path, size, age_hours)
            
            # Also set the session directory age to match the file age
            session_dir = file_path.parent
            if age_hours > 0:
                old_time = datetime.now() - timedelta(hours=age_hours)
                timestamp = old_time.timestamp()
                os.utime(session_dir, (timestamp, timestamp))
            
            created_files.append((file_path, size, age_hours))
            total_size += size
        
        # Verify files were created
        storage_info_before = self.storage_manager.get_storage_info()
        assert storage_info_before.used_bytes >= total_size
        assert storage_info_before.temp_files_count >= len(files_data)
        
        # Test cleanup of old files (older than 24 hours)
        cleanup_result = self.storage_manager.cleanup_old_files(max_age_hours=24)
        
        # Verify cleanup results
        assert cleanup_result.files_deleted >= 0
        assert cleanup_result.bytes_freed >= 0
        assert len(cleanup_result.errors) == 0  # Should not have errors in normal operation
        
        # Count expected deletions (sessions older than 24 hours)
        # Use 23.9 hours as boundary to account for timing precision
        expected_old_sessions = sum(1 for _, _, age in files_data if age > 23.9)
        
        # Verify cleanup behavior - should delete some files if there are old sessions
        if expected_old_sessions > 0:
            assert cleanup_result.files_deleted > 0, "Should delete files from old sessions"
            assert cleanup_result.bytes_freed > 0, "Should free some bytes"
            assert cleanup_result.directories_removed > 0, "Should remove old session directories"
        else:
            # If no old sessions, cleanup should not delete anything
            assert cleanup_result.files_deleted == 0, "Should not delete files from new sessions"
        
        # Verify storage info after cleanup
        storage_info_after = self.storage_manager.get_storage_info()
        
        # Files older than 24 hours should be deleted (account for timing precision)
        remaining_files = sum(1 for _, _, age in files_data if age <= 23.9)
        
        # Storage should have fewer or equal files after cleanup
        assert storage_info_after.temp_files_count <= storage_info_before.temp_files_count
        assert storage_info_after.used_bytes <= storage_info_before.used_bytes
        
        # Test storage health monitoring
        health_info = self.storage_manager.check_storage_health()
        
        assert "status" in health_info
        assert health_info["status"] in ["healthy", "warning", "critical"]
        assert "usage_percent" in health_info
        assert 0 <= health_info["usage_percent"] <= 100
        assert "warnings" in health_info
        assert "recommendations" in health_info
        
        # Test storage alerts
        alerts = self.storage_manager.get_storage_alerts()
        assert isinstance(alerts, list)
        
        for alert in alerts:
            assert "level" in alert
            assert alert["level"] in ["info", "warning", "critical"]
            assert "message" in alert
            assert "action_required" in alert
    
    @given(storage_scenario())
    @settings(max_examples=20, deadline=30000)
    def test_upload_session_cleanup_property(self, sessions_data):
        """Test cleanup of upload sessions."""
        assume(len(sessions_data) > 0)
        
        # Create upload sessions with files
        created_sessions = []
        total_files = 0
        total_size = 0
        
        for session_id, job_id, files in sessions_data:
            session_dir = self.temp_dir / "uploads" / session_id
            session_files = []
            
            for filename, size, age_hours in files:
                file_path = session_dir / filename
                self.create_test_file(file_path, size, age_hours)
                session_files.append((file_path, size, age_hours))
                total_files += 1
                total_size += size
            
            created_sessions.append((session_id, job_id, session_files))
        
        # Verify sessions were created
        storage_info_before = self.storage_manager.get_storage_info()
        assert storage_info_before.upload_sessions_count >= len(sessions_data)
        assert storage_info_before.used_bytes >= total_size
        
        # Test cleanup of specific upload session
        first_session_id = sessions_data[0][0]
        cleanup_result = self.storage_manager.cleanup_upload_session(first_session_id)
        
        # Verify session cleanup
        assert cleanup_result.files_deleted >= 0
        assert cleanup_result.bytes_freed >= 0
        assert cleanup_result.directories_removed <= 1
        
        # Session directory should be removed
        session_dir = self.temp_dir / "uploads" / first_session_id
        assert not session_dir.exists()
        
        # Test cleanup of job files
        first_job_id = sessions_data[0][1]
        job_cleanup_result = self.storage_manager.cleanup_job_files(first_job_id)
        
        # Should complete without errors
        assert isinstance(job_cleanup_result.errors, list)
    
    @given(st.integers(min_value=1, max_value=100))
    @settings(max_examples=10, deadline=10000)
    def test_force_cleanup_property(self, num_files):
        """Test force cleanup functionality."""
        # Create multiple files
        total_size = 0
        
        for i in range(num_files):
            file_path = self.temp_dir / f"test_file_{i}.tmp"
            size = 1024  # 1KB each
            self.create_test_file(file_path, size, 0)  # New files
            total_size += size
        
        # Verify files exist
        storage_info_before = self.storage_manager.get_storage_info()
        assert storage_info_before.temp_files_count >= num_files
        assert storage_info_before.used_bytes >= total_size
        
        # Force cleanup all files
        cleanup_result = self.storage_manager.force_cleanup_all()
        
        # Verify force cleanup
        assert cleanup_result.files_deleted >= num_files
        assert cleanup_result.bytes_freed >= total_size
        assert len(cleanup_result.errors) == 0
        
        # Temp directory should be recreated and empty
        assert self.temp_dir.exists()
        
        # Storage should be clean
        storage_info_after = self.storage_manager.get_storage_info()
        assert storage_info_after.used_bytes == 0
        assert storage_info_after.temp_files_count == 0
    
    @given(st.floats(min_value=0.1, max_value=2.0))
    @settings(max_examples=10, deadline=10000)
    def test_storage_health_thresholds_property(self, storage_gb):
        """Test storage health status based on usage thresholds."""
        # Create files to reach specific storage usage
        target_bytes = int(storage_gb * (1024 ** 3))
        
        # Create files in chunks to reach target size
        chunk_size = 1024 * 1024  # 1MB chunks
        num_chunks = min(target_bytes // chunk_size, 50)  # Limit for test performance
        
        if num_chunks > 0:
            for i in range(num_chunks):
                file_path = self.temp_dir / f"chunk_{i}.tmp"
                self.create_test_file(file_path, chunk_size, 0)
        
        # Check storage health
        health_info = self.storage_manager.check_storage_health()
        
        # Verify health status logic
        usage_percent = health_info["usage_percent"]
        status = health_info["status"]
        
        if usage_percent > 90:
            assert status == "critical"
        elif usage_percent > 75:
            assert status == "warning"
        else:
            assert status == "healthy"
        
        # Verify alerts correspond to health status
        alerts = self.storage_manager.get_storage_alerts()
        
        if status == "critical":
            assert any(alert["level"] == "critical" for alert in alerts)
        elif status == "warning":
            assert any(alert["level"] == "warning" for alert in alerts)
        
        # All alerts should have required fields
        for alert in alerts:
            assert "level" in alert
            assert "message" in alert
            assert "action_required" in alert
            assert "details" in alert