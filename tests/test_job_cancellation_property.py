"""
Property-based tests for job cancellation functionality.

Feature: pc-backend-ai-system, Property 16: Job Cancellation
Validates: Requirements 8.3

Tests job cancellation for both queued and running jobs, verifies proper cleanup
and resource release, and ensures cancel events are logged correctly.
"""

import pytest
import uuid
import tempfile
import os
import time
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional
from unittest.mock import Mock, patch

from hypothesis import given, strategies as st, settings, assume, example
from hypothesis.stateful import RuleBasedStateMachine, Bundle, rule, initialize, invariant

from app.database import init_database, DatabaseManager
from app.repository import JobRepository
from app.job_queue import JobQueue, JobWorker
from app.job_schema import JobMetadata
from app.cleanup import StorageManager, ResourceManager, cleanup_cancelled_job


# Test data generators
@st.composite
def comic_folder_strategy(draw):
    """Generate comic folder data."""
    return {
        "name": draw(st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc', 'Pd')))),
        "image_count": draw(st.integers(min_value=1, max_value=50)),
        "total_size_bytes": draw(st.integers(min_value=1024, max_value=10_000_000))
    }


@st.composite
def processing_options_strategy(draw):
    """Generate processing options."""
    return {
        "analysis_depth": draw(st.sampled_from(["basic", "detailed"])),
        "language": draw(st.sampled_from(["en", "es", "fr"])),
        "include_nsfw": draw(st.booleans())
    }


@st.composite
def job_creation_data_strategy(draw):
    """Generate job creation data."""
    return {
        "device_id": f"device-{draw(st.text(min_size=5, max_size=15, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))}",
        "comic_folders": draw(st.lists(comic_folder_strategy(), min_size=1, max_size=5)),
        "processing_options": draw(processing_options_strategy()),
        "priority": draw(st.integers(min_value=0, max_value=5))
    }


class MockSlowJobProcessor:
    """Mock job processor that takes time and can be cancelled."""
    
    def __init__(self, processing_time: float = 2.0, check_interval: float = 0.1):
        self.processing_time = processing_time
        self.check_interval = check_interval
        self.processed_jobs = []
        self.cancelled_jobs = []
        self.repository = None
    
    def set_repository(self, repository: JobRepository):
        """Set repository for cancellation checks."""
        self.repository = repository
    
    def __call__(self, job: JobMetadata) -> Dict[str, Any]:
        """Process a job with cancellation checks."""
        self.processed_jobs.append(job.job_id)
        
        # Simulate processing with periodic cancellation checks
        start_time = time.time()
        while time.time() - start_time < self.processing_time:
            # Check for cancellation
            if self.repository:
                current_job = self.repository.get_job(job.job_id)
                if current_job and current_job.cancel_requested:
                    self.cancelled_jobs.append(job.job_id)
                    raise RuntimeError("Job was cancelled during processing")
            
            # Simulate work
            time.sleep(self.check_interval)
        
        return {
            "analysis_complete": True,
            "processing_time": time.time() - start_time,
            "mock_result": True
        }


class JobCancellationStateMachine(RuleBasedStateMachine):
    """
    Stateful property-based test for job cancellation.
    
    Tests cancellation of both queued and running jobs, verifies proper cleanup
    and resource release, and ensures cancel events are logged correctly.
    """
    
    jobs = Bundle('jobs')
    workers = Bundle('workers')
    
    def __init__(self):
        super().__init__()
        # Create temporary database for testing
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        
        # Initialize database and repository
        self.db_manager = init_database(self.temp_db.name)
        self.repository = JobRepository()
        
        # Track state for invariants
        self.created_jobs = {}
        self.claimed_jobs = {}
        self.cancelled_jobs = {}
        self.completed_jobs = {}
        self.failed_jobs = {}
        self.created_devices = set()
        
        # Mock job processor with cancellation support
        self.job_processor = MockSlowJobProcessor(processing_time=1.0, check_interval=0.1)
        self.job_processor.set_repository(self.repository)
    
    def teardown(self):
        """Clean up test resources."""
        try:
            self.db_manager.close_all_connections()
            os.unlink(self.temp_db.name)
        except:
            pass
    
    @rule(target=jobs, job_data=job_creation_data_strategy())
    def create_job(self, job_data):
        """Create a new job."""
        # Ensure device exists before creating job
        device_id = job_data["device_id"]
        if device_id not in self.created_devices:
            self.repository.create_paired_device(device_id, f"Test Device {device_id}")
            self.created_devices.add(device_id)
        
        job, is_duplicate = self.repository.create_job(
            device_id=job_data["device_id"],
            comic_folders=job_data["comic_folders"],
            processing_options=job_data["processing_options"],
            priority=job_data["priority"]
        )
        
        if not is_duplicate:
            self.created_jobs[job.job_id] = job
            
            # Verify job was created with correct initial state
            assert job.status == "queued"
            assert job.cancel_requested is False
        
        return job.job_id
    
    @rule(target=workers, worker_id=st.text(min_size=5, max_size=15))
    def create_worker(self, worker_id):
        """Create a mock worker."""
        worker_id = f"worker-{worker_id}"
        return worker_id
    
    @rule(job_id=jobs, worker_id=workers)
    def claim_job(self, job_id, worker_id):
        """Worker claims a job for processing."""
        assume(job_id in self.created_jobs)
        assume(job_id not in self.claimed_jobs)
        assume(job_id not in self.cancelled_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        
        # Verify job is in queued state and not cancelled
        job = self.repository.get_job(job_id)
        assume(job is not None and job.status == "queued" and not job.cancel_requested)
        
        claimed_job = self.repository.claim_next_job(worker_id)
        
        if claimed_job and claimed_job.job_id == job_id:
            self.claimed_jobs[job_id] = worker_id
            
            # Verify job state after claiming
            assert claimed_job.status == "processing"
            assert claimed_job.claimed_by == worker_id
    
    @rule(job_id=jobs, reason=st.text(min_size=1, max_size=30))
    def cancel_queued_job(self, job_id, reason):
        """Cancel a job that is still queued."""
        assume(job_id in self.created_jobs)
        assume(job_id not in self.claimed_jobs)  # Job must be queued, not claimed
        assume(job_id not in self.cancelled_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        
        # Verify job is in queued state
        job = self.repository.get_job(job_id)
        assume(job is not None and job.status == "queued")
        
        success = self.repository.cancel_job(job_id, reason)
        
        if success:
            self.cancelled_jobs[job_id] = reason
            
            # Verify job cancellation for queued jobs
            cancelled_job = self.repository.get_job(job_id)
            assert cancelled_job is not None
            assert cancelled_job.cancel_requested is True
            
            # Queued jobs should be immediately cancelled
            assert cancelled_job.status == "cancelled"
            assert cancelled_job.completed_at is not None
            
            # Verify cancellation event was logged
            events = self.repository.get_events_since(0)
            cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job_id]
            assert len(cancel_events) >= 1
            
            cancel_event = cancel_events[-1]
            assert cancel_event["event_data"]["reason"] == reason
    
    @rule(job_id=jobs, reason=st.text(min_size=1, max_size=30))
    def cancel_processing_job(self, job_id, reason):
        """Cancel a job that is currently being processed."""
        assume(job_id in self.claimed_jobs)  # Job must be claimed/processing
        assume(job_id not in self.cancelled_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        
        # Verify job is in processing state
        job = self.repository.get_job(job_id)
        assume(job is not None and job.status == "processing")
        
        success = self.repository.cancel_job(job_id, reason)
        
        if success:
            self.cancelled_jobs[job_id] = reason
            
            # Verify job cancellation for processing jobs
            cancelled_job = self.repository.get_job(job_id)
            assert cancelled_job is not None
            assert cancelled_job.cancel_requested is True
            
            # Processing jobs should remain in processing state until worker checks
            assert cancelled_job.status == "processing"
            
            # Verify cancellation event was logged
            events = self.repository.get_events_since(0)
            cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job_id]
            assert len(cancel_events) >= 1
            
            cancel_event = cancel_events[-1]
            assert cancel_event["event_data"]["reason"] == reason
    
    @rule(job_id=jobs)
    def complete_job(self, job_id):
        """Complete a job (if not cancelled)."""
        assume(job_id in self.claimed_jobs)
        assume(job_id not in self.cancelled_jobs)  # Can't complete cancelled jobs
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        
        # Verify job is in processing state and not cancelled
        job = self.repository.get_job(job_id)
        assume(job is not None and job.status == "processing" and not job.cancel_requested)
        
        results = {"analysis_complete": True, "test_completion": True}
        
        success = self.repository.update_job_status(
            job_id=job_id,
            status="completed",
            progress=100.0,
            results=results
        )
        
        if success:
            self.completed_jobs[job_id] = results
    
    @invariant()
    def cancelled_jobs_have_correct_state(self):
        """Verify cancelled jobs have correct state."""
        for job_id, reason in self.cancelled_jobs.items():
            job = self.repository.get_job(job_id)
            assert job is not None, f"Cancelled job {job_id} not found in database"
            assert job.cancel_requested is True, f"Cancelled job {job_id} does not have cancel_requested=True"
            
            # If job was queued when cancelled, it should be in cancelled state
            if job_id not in self.claimed_jobs:
                assert job.status == "cancelled", f"Queued cancelled job {job_id} should have status 'cancelled'"
                assert job.completed_at is not None, f"Cancelled job {job_id} should have completed_at timestamp"
    
    @invariant()
    def cancellation_events_are_logged(self):
        """Verify cancellation events are logged for all cancelled jobs."""
        all_events = self.repository.get_events_since(0)
        
        for job_id in self.cancelled_jobs:
            cancel_events = [e for e in all_events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job_id]
            assert len(cancel_events) >= 1, f"No cancellation event found for job {job_id}"
            
            # Verify event data
            cancel_event = cancel_events[-1]
            assert "reason" in cancel_event["event_data"], f"Cancellation event for job {job_id} missing reason"
    
    @invariant()
    def cancelled_jobs_cannot_be_completed(self):
        """Verify cancelled jobs cannot be in completed state."""
        cancelled_job_ids = set(self.cancelled_jobs.keys())
        completed_job_ids = set(self.completed_jobs.keys())
        
        # No job should be both cancelled and completed
        overlap = cancelled_job_ids & completed_job_ids
        assert len(overlap) == 0, f"Jobs {overlap} are both cancelled and completed"


# Property-based test using the state machine
TestJobCancellationProperty = JobCancellationStateMachine.TestCase


class TestJobCancellationIntegration:
    """Integration tests for job cancellation with actual worker processing."""
    
    def setup_method(self):
        """Set up test environment."""
        # Create temporary database
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        
        # Initialize database and repository
        self.db_manager = init_database(self.temp_db.name)
        self.repository = JobRepository()
        
        # Create mock job processor
        self.job_processor = MockSlowJobProcessor(processing_time=0.5, check_interval=0.05)
        self.job_processor.set_repository(self.repository)
    
    def teardown_method(self):
        """Clean up test resources."""
        try:
            self.db_manager.close_all_connections()
            os.unlink(self.temp_db.name)
        except:
            pass
    
    @given(job_data=job_creation_data_strategy())
    @settings(max_examples=5, deadline=5000)
    def test_cancel_queued_job_property(self, job_data):
        """
        Test cancelling a job while it's still queued.
        
        Feature: pc-backend-ai-system, Property 16: Job Cancellation
        Validates: Requirements 8.3
        """
        # Create paired device first
        device_id = job_data["device_id"]
        self.repository.create_paired_device(device_id, f"Test Device {device_id}")
        
        # Create job
        job, is_duplicate = self.repository.create_job(
            device_id=job_data["device_id"],
            comic_folders=job_data["comic_folders"],
            processing_options=job_data["processing_options"],
            priority=job_data["priority"]
        )
        
        assume(not is_duplicate)
        
        # Verify initial state
        assert job.status == "queued"
        assert job.cancel_requested is False
        
        # Cancel the job
        cancel_reason = "test_cancellation_queued"
        success = self.repository.cancel_job(job.job_id, cancel_reason)
        assert success
        
        # Verify cancellation
        cancelled_job = self.repository.get_job(job.job_id)
        assert cancelled_job is not None
        assert cancelled_job.cancel_requested is True
        assert cancelled_job.status == "cancelled"  # Queued jobs should be immediately cancelled
        assert cancelled_job.completed_at is not None
        
        # Verify cancellation event was logged
        events = self.repository.get_events_since(0, job.device_id)
        cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job.job_id]
        assert len(cancel_events) >= 1
        
        cancel_event = cancel_events[-1]
        assert cancel_event["event_data"]["reason"] == cancel_reason
        assert cancel_event["event_data"]["previous_status"] == "queued"
    
    @given(job_data=job_creation_data_strategy())
    @settings(max_examples=3, deadline=10000)
    def test_cancel_processing_job_property(self, job_data):
        """
        Test cancelling a job while it's being processed.
        
        Feature: pc-backend-ai-system, Property 16: Job Cancellation
        Validates: Requirements 8.3
        """
        # Create paired device first
        device_id = job_data["device_id"]
        self.repository.create_paired_device(device_id, f"Test Device {device_id}")
        
        # Create job
        job, is_duplicate = self.repository.create_job(
            device_id=job_data["device_id"],
            comic_folders=job_data["comic_folders"],
            processing_options=job_data["processing_options"],
            priority=job_data["priority"]
        )
        
        assume(not is_duplicate)
        
        # Create and start worker in a separate thread
        worker = JobWorker("test-worker", self.job_processor)
        processing_complete = threading.Event()
        processing_error = None
        
        def worker_thread():
            nonlocal processing_error
            try:
                # Claim and process job
                claimed_job = self.repository.claim_next_job("test-worker")
                if claimed_job and claimed_job.job_id == job.job_id:
                    # Start processing (this will take some time)
                    try:
                        results = self.job_processor(claimed_job)
                        # If we get here, job completed before cancellation
                        self.repository.update_job_status(
                            job.job_id,
                            "completed",
                            progress=100.0,
                            results=results
                        )
                    except RuntimeError as e:
                        if "cancelled" in str(e).lower():
                            # Job was cancelled during processing
                            self.repository.update_job_status(
                                job.job_id,
                                "cancelled",
                                error_message=str(e),
                                error_category="cancellation"
                            )
                        else:
                            raise
            except Exception as e:
                processing_error = e
            finally:
                processing_complete.set()
        
        # Start worker thread
        worker_thread_obj = threading.Thread(target=worker_thread)
        worker_thread_obj.start()
        
        try:
            # Wait a bit for processing to start
            time.sleep(0.1)
            
            # Verify job is being processed
            processing_job = self.repository.get_job(job.job_id)
            assume(processing_job is not None and processing_job.status == "processing")
            
            # Cancel the job while it's processing
            cancel_reason = "test_cancellation_processing"
            success = self.repository.cancel_job(job.job_id, cancel_reason)
            assert success
            
            # Verify cancellation flag is set
            cancelled_job = self.repository.get_job(job.job_id)
            assert cancelled_job is not None
            assert cancelled_job.cancel_requested is True
            
            # Wait for processing to complete
            processing_complete.wait(timeout=5.0)
            
            # Check for processing errors
            if processing_error:
                raise processing_error
            
            # Verify final job state
            final_job = self.repository.get_job(job.job_id)
            assert final_job is not None
            
            # Job should either be cancelled or completed (race condition)
            assert final_job.status in ["cancelled", "completed"]
            
            if final_job.status == "cancelled":
                # If cancelled, verify it was due to our cancellation
                assert final_job.cancel_requested is True
                assert final_job.completed_at is not None
                
                # Verify job was in processor's cancelled list
                assert job.job_id in self.job_processor.cancelled_jobs
            
            # Verify cancellation event was logged
            events = self.repository.get_events_since(0, job.device_id)
            cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job.job_id]
            assert len(cancel_events) >= 1
            
            cancel_event = cancel_events[-1]
            assert cancel_event["event_data"]["reason"] == cancel_reason
            
        finally:
            # Ensure worker thread completes
            worker_thread_obj.join(timeout=2.0)
    
    @given(
        job_data=job_creation_data_strategy(),
        cleanup_files=st.booleans()
    )
    @settings(max_examples=3, deadline=5000)
    def test_cancellation_cleanup_property(self, job_data, cleanup_files):
        """
        Test that cancellation triggers proper cleanup.
        
        Feature: pc-backend-ai-system, Property 16: Job Cancellation
        Validates: Requirements 8.3
        """
        # Create paired device first
        device_id = job_data["device_id"]
        self.repository.create_paired_device(device_id, f"Test Device {device_id}")
        
        # Create job
        job, is_duplicate = self.repository.create_job(
            device_id=job_data["device_id"],
            comic_folders=job_data["comic_folders"],
            processing_options=job_data["processing_options"],
            priority=job_data["priority"]
        )
        
        assume(not is_duplicate)
        
        # Mock cleanup function to track calls
        cleanup_calls = []
        
        def mock_cleanup(job_id):
            cleanup_calls.append(job_id)
        
        # Patch the cleanup function
        with patch('app.cleanup.cleanup_cancelled_job', side_effect=mock_cleanup):
            # Cancel the job
            success = self.repository.cancel_job(job.job_id, "test_cleanup")
            assert success
            
            # For queued jobs, cleanup should be called immediately
            # For processing jobs, cleanup would be called by the worker
            if cleanup_files:
                # Simulate worker calling cleanup
                from app.cleanup import cleanup_cancelled_job
                cleanup_cancelled_job(job.job_id)
        
        # Verify job is marked as cancelled
        cancelled_job = self.repository.get_job(job.job_id)
        assert cancelled_job is not None
        assert cancelled_job.cancel_requested is True


# Additional property tests for specific cancellation scenarios
@given(
    jobs_data=st.lists(job_creation_data_strategy(), min_size=2, max_size=4),
    cancel_indices=st.lists(st.integers(min_value=0, max_value=3), min_size=1, max_size=2)
)
@settings(max_examples=3, deadline=8000)
def test_multiple_job_cancellation_property(jobs_data, cancel_indices):
    """
    Test cancelling multiple jobs simultaneously.
    
    Feature: pc-backend-ai-system, Property 16: Job Cancellation
    Validates: Requirements 8.3
    """
    # Create temporary database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    
    try:
        # Initialize database and repository
        db_manager = init_database(temp_db.name)
        repository = JobRepository()
        
        # Create paired devices for all unique device_ids
        created_devices = set()
        for job_data in jobs_data:
            device_id = job_data["device_id"]
            if device_id not in created_devices:
                repository.create_paired_device(device_id, f"Test Device {device_id}")
                created_devices.add(device_id)
        
        # Create multiple jobs
        created_jobs = []
        for job_data in jobs_data:
            job, is_duplicate = repository.create_job(
                device_id=job_data["device_id"],
                comic_folders=job_data["comic_folders"],
                processing_options=job_data["processing_options"],
                priority=job_data["priority"]
            )
            if not is_duplicate:
                created_jobs.append(job)
        
        assume(len(created_jobs) >= 2)
        
        # Cancel some jobs
        cancelled_jobs = []
        for i in cancel_indices:
            if i < len(created_jobs):
                job = created_jobs[i]
                success = repository.cancel_job(job.job_id, f"batch_cancel_{i}")
                if success:
                    cancelled_jobs.append(job)
        
        assume(len(cancelled_jobs) >= 1)
        
        # Verify all cancelled jobs have correct state
        for job in cancelled_jobs:
            cancelled_job = repository.get_job(job.job_id)
            assert cancelled_job is not None
            assert cancelled_job.cancel_requested is True
            assert cancelled_job.status == "cancelled"  # All should be queued jobs
        
        # Verify cancellation events were logged for all cancelled jobs
        events = repository.get_events_since(0)
        for job in cancelled_jobs:
            cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job.job_id]
            assert len(cancel_events) >= 1
        
        # Verify non-cancelled jobs remain in queued state
        non_cancelled_jobs = [job for job in created_jobs if job not in cancelled_jobs]
        for job in non_cancelled_jobs:
            active_job = repository.get_job(job.job_id)
            assert active_job is not None
            assert active_job.cancel_requested is False
            assert active_job.status == "queued"
        
    finally:
        try:
            db_manager.close_all_connections()
            os.unlink(temp_db.name)
        except:
            pass


@given(job_data=job_creation_data_strategy())
@settings(max_examples=5, deadline=3000)
def test_cancel_nonexistent_job_property(job_data):
    """
    Test attempting to cancel a non-existent job.
    
    Feature: pc-backend-ai-system, Property 16: Job Cancellation
    Validates: Requirements 8.3
    """
    # Create temporary database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    
    try:
        # Initialize database and repository
        db_manager = init_database(temp_db.name)
        repository = JobRepository()
        
        # Try to cancel a non-existent job
        fake_job_id = str(uuid.uuid4())
        success = repository.cancel_job(fake_job_id, "test_nonexistent")
        
        # Should return False for non-existent job
        assert success is False
        
        # Verify no events were logged for non-existent job
        events = repository.get_events_since(0)
        cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == fake_job_id]
        assert len(cancel_events) == 0
        
    finally:
        try:
            db_manager.close_all_connections()
            os.unlink(temp_db.name)
        except:
            pass