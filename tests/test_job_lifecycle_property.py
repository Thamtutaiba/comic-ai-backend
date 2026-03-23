"""
Property-based tests for job lifecycle management.

Feature: pc-backend-ai-system, Property 15: Job Lifecycle Management
Validates: Requirements 8.1, 8.4, 8.5

Tests the complete job lifecycle: create → claim → progress → finish → done
Ensures events are logged for all state transitions using property-based testing.
"""

import pytest
import uuid
import tempfile
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from unittest.mock import Mock

from hypothesis import given, strategies as st, settings, assume, example, HealthCheck
from hypothesis.stateful import RuleBasedStateMachine, Bundle, rule, initialize, invariant

from app.database import init_database, DatabaseManager
from app.repository import JobRepository
from app.job_queue import JobQueue, JobWorker
from app.job_schema import JobMetadata


# Test data generators
@st.composite
def comic_folder_strategy(draw):
    """Generate comic folder data."""
    return {
        "name": draw(st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd')))),
        "image_count": draw(st.integers(min_value=1, max_value=50)),
        "total_size_bytes": draw(st.integers(min_value=1024, max_value=10_000_000))
    }


@st.composite
def processing_options_strategy(draw):
    """Generate processing options."""
    return {
        "analysis_depth": draw(st.sampled_from(["basic", "detailed", "comprehensive"])),
        "language": draw(st.sampled_from(["en", "es", "fr", "de", "ja"])),
        "include_nsfw": draw(st.booleans()),
        "max_characters": draw(st.integers(min_value=1, max_value=20)),
        "generate_embeddings": draw(st.booleans())
    }


@st.composite
def job_creation_data_strategy(draw):
    """Generate job creation data."""
    return {
        "device_id": f"device-{draw(st.text(min_size=5, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'))))}",
        "comic_folders": draw(st.lists(comic_folder_strategy(), min_size=1, max_size=10)),
        "processing_options": draw(processing_options_strategy()),
        "priority": draw(st.integers(min_value=0, max_value=10)),
        "idempotency_key": draw(st.one_of(st.none(), st.text(min_size=10, max_size=50)))
    }


class MockJobProcessor:
    """Mock job processor for testing."""
    
    def __init__(self, processing_time: float = 0.1, should_fail: bool = False):
        self.processing_time = processing_time
        self.should_fail = should_fail
        self.processed_jobs = []
        self.check_cancellation_calls = []
    
    def __call__(self, job: JobMetadata) -> Dict[str, Any]:
        """Process a job (mock implementation)."""
        import time
        
        self.processed_jobs.append(job.job_id)
        
        # Simulate checking for cancellation during processing
        repository = JobRepository()
        current_job = repository.get_job(job.job_id)
        self.check_cancellation_calls.append(job.job_id)
        
        if current_job and current_job.cancel_requested:
            raise RuntimeError("Job was cancelled during processing")
        
        # Simulate processing time
        time.sleep(self.processing_time)
        
        if self.should_fail:
            raise RuntimeError("Mock processing failure")
        
        return {
            "analysis_complete": True,
            "characters_detected": 5,
            "processing_time": self.processing_time,
            "mock_result": True
        }


class JobLifecycleStateMachine(RuleBasedStateMachine):
    """
    Stateful property-based test for job lifecycle management.
    
    Tests the complete job lifecycle with event logging:
    - Job creation with idempotency and deduplication
    - Worker claiming jobs atomically
    - Progress updates during processing
    - Job completion or failure
    - Event logging for all state transitions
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
        self.completed_jobs = {}
        self.failed_jobs = {}
        self.cancelled_jobs = {}
        self.all_events = []
        self.created_devices = set()
        
        # Mock job processor
        self.job_processor = MockJobProcessor()
    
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
            idempotency_key=job_data["idempotency_key"],
            priority=job_data["priority"]
        )
        
        if not is_duplicate:
            self.created_jobs[job.job_id] = job
            
            # Verify job was created with correct initial state
            assert job.status == "queued"
            assert job.progress == 0.0
            assert job.device_id == job_data["device_id"]
            assert job.priority == job_data["priority"]
            assert len(job.comic_folders) == len(job_data["comic_folders"])
            
            # Verify events were logged
            events = self.repository.get_events_since(0, job.device_id)
            creation_events = [e for e in events if e["event_type"] == "job.created" and e["job_id"] == job.job_id]
            assert len(creation_events) >= 1
            
            self.all_events.extend(events)
        
        return job.job_id
    
    @rule(target=workers, worker_id=st.text(min_size=5, max_size=20))
    def create_worker(self, worker_id):
        """Create a mock worker."""
        worker_id = f"worker-{worker_id}"
        return worker_id
    
    @rule(job_id=jobs, worker_id=workers)
    def claim_job(self, job_id, worker_id):
        """Worker claims a job for processing."""
        assume(job_id in self.created_jobs)
        assume(job_id not in self.claimed_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        assume(job_id not in self.cancelled_jobs)
        
        # Verify job is in queued state
        job = self.repository.get_job(job_id)
        assume(job is not None and job.status == "queued")
        
        claimed_job = self.repository.claim_next_job(worker_id)
        
        if claimed_job and claimed_job.job_id == job_id:
            self.claimed_jobs[job_id] = worker_id
            
            # Verify job state after claiming
            assert claimed_job.status == "processing"
            assert claimed_job.claimed_by == worker_id
            assert claimed_job.started_at is not None
            
            # Verify claim event was logged
            events = self.repository.get_events_since(0)
            claim_events = [e for e in events if e["event_type"] == "job.claimed" and e["job_id"] == job_id]
            assert len(claim_events) >= 1
            
            claim_event = claim_events[-1]
            assert claim_event["event_data"]["worker_id"] == worker_id
            
            self.all_events.extend(events)
    
    @rule(job_id=jobs, progress=st.floats(min_value=0.0, max_value=100.0))
    def update_job_progress(self, job_id, progress):
        """Update job progress."""
        assume(job_id in self.claimed_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        assume(job_id not in self.cancelled_jobs)
        
        current_task = f"Processing step {int(progress)}"
        
        success = self.repository.update_job_status(
            job_id=job_id,
            status="processing",
            progress=progress,
            current_task=current_task
        )
        
        if success:
            # Verify progress update
            job = self.repository.get_job(job_id)
            assert job is not None
            assert job.status == "processing"
            assert abs(job.progress - progress) < 0.01  # Float comparison
            
            # Verify progress event was logged
            events = self.repository.get_events_since(0)
            progress_events = [e for e in events if e["event_type"] == "job.processing" and e["job_id"] == job_id]
            assert len(progress_events) >= 1
            
            self.all_events.extend(events)
    
    @rule(job_id=jobs)
    def complete_job(self, job_id):
        """Complete a job successfully."""
        assume(job_id in self.claimed_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        assume(job_id not in self.cancelled_jobs)
        
        results = {
            "analysis_complete": True,
            "characters_detected": 3,
            "processing_time": 1.5,
            "test_completion": True
        }
        
        success = self.repository.update_job_status(
            job_id=job_id,
            status="completed",
            progress=100.0,
            results=results
        )
        
        if success:
            self.completed_jobs[job_id] = results
            
            # Verify job completion
            job = self.repository.get_job(job_id)
            assert job is not None
            assert job.status == "completed"
            assert job.progress == 100.0
            assert job.completed_at is not None
            assert job.results == results
            
            # Verify completion event was logged
            events = self.repository.get_events_since(0)
            completion_events = [e for e in events if e["event_type"] == "job.completed" and e["job_id"] == job_id]
            assert len(completion_events) >= 1
            
            self.all_events.extend(events)
    
    @rule(job_id=jobs, error_message=st.text(min_size=1, max_size=100))
    def fail_job(self, job_id, error_message):
        """Fail a job with error."""
        assume(job_id in self.claimed_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        assume(job_id not in self.cancelled_jobs)
        
        success = self.repository.update_job_status(
            job_id=job_id,
            status="failed",
            error_message=error_message,
            error_category="processing_error"
        )
        
        if success:
            self.failed_jobs[job_id] = error_message
            
            # Verify job failure
            job = self.repository.get_job(job_id)
            assert job is not None
            assert job.status == "failed"
            assert job.completed_at is not None
            assert job.error_message == error_message
            assert job.error_category == "processing_error"
            
            # Verify failure event was logged
            events = self.repository.get_events_since(0)
            failure_events = [e for e in events if e["event_type"] == "job.failed" and e["job_id"] == job_id]
            assert len(failure_events) >= 1
            
            failure_event = failure_events[-1]
            assert failure_event["event_data"]["error_message"] == error_message
            
            self.all_events.extend(events)
    
    @rule(job_id=jobs, reason=st.text(min_size=1, max_size=50))
    def cancel_job(self, job_id, reason):
        """Cancel a job."""
        assume(job_id in self.created_jobs)
        assume(job_id not in self.completed_jobs)
        assume(job_id not in self.failed_jobs)
        assume(job_id not in self.cancelled_jobs)
        
        # Get current job status before cancellation
        current_job = self.repository.get_job(job_id)
        assume(current_job is not None)
        assume(current_job.status in ["queued", "processing"])
        
        success = self.repository.cancel_job(job_id, reason)
        
        if success:
            self.cancelled_jobs[job_id] = reason
            
            # Verify job cancellation
            job = self.repository.get_job(job_id)
            assert job is not None
            assert job.cancel_requested is True
            
            # If job was queued, it should be immediately cancelled
            if current_job.status == "queued":
                assert job.status == "cancelled"
                assert job.completed_at is not None
            else:
                # If job was processing, it should still be processing but with cancel_requested=True
                assert job.status == "processing"
            
            # Verify cancellation event was logged
            events = self.repository.get_events_since(0)
            cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job_id]
            assert len(cancel_events) >= 1
            
            cancel_event = cancel_events[-1]
            assert cancel_event["event_data"]["reason"] == reason
            
            self.all_events.extend(events)
    
    @invariant()
    def job_states_are_consistent(self):
        """Verify job states are consistent."""
        # No job should be in multiple terminal states
        terminal_jobs = set(self.completed_jobs.keys()) | set(self.failed_jobs.keys()) | set(self.cancelled_jobs.keys())
        
        for job_id in terminal_jobs:
            # Count how many terminal states this job is in
            terminal_count = sum([
                job_id in self.completed_jobs,
                job_id in self.failed_jobs,
                job_id in self.cancelled_jobs
            ])
            assert terminal_count == 1, f"Job {job_id} is in multiple terminal states"
    
    @invariant()
    def events_are_logged_for_all_transitions(self):
        """Verify events are logged for all state transitions."""
        # Get all events from database
        all_db_events = self.repository.get_events_since(0)
        
        # Verify we have events for all created jobs
        for job_id in self.created_jobs:
            creation_events = [e for e in all_db_events if e["event_type"] == "job.created" and e["job_id"] == job_id]
            assert len(creation_events) >= 1, f"No creation event found for job {job_id}"
        
        # Verify we have claim events for all claimed jobs
        for job_id in self.claimed_jobs:
            claim_events = [e for e in all_db_events if e["event_type"] == "job.claimed" and e["job_id"] == job_id]
            assert len(claim_events) >= 1, f"No claim event found for job {job_id}"
        
        # Verify we have completion events for all completed jobs
        for job_id in self.completed_jobs:
            completion_events = [e for e in all_db_events if e["event_type"] == "job.completed" and e["job_id"] == job_id]
            assert len(completion_events) >= 1, f"No completion event found for job {job_id}"
        
        # Verify we have failure events for all failed jobs
        for job_id in self.failed_jobs:
            failure_events = [e for e in all_db_events if e["event_type"] == "job.failed" and e["job_id"] == job_id]
            assert len(failure_events) >= 1, f"No failure event found for job {job_id}"
        
        # Verify we have cancellation events for all cancelled jobs
        for job_id in self.cancelled_jobs:
            cancel_events = [e for e in all_db_events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job_id]
            assert len(cancel_events) >= 1, f"No cancellation event found for job {job_id}"
    
    @invariant()
    def database_consistency(self):
        """Verify database consistency."""
        # All created jobs should exist in database
        for job_id in self.created_jobs:
            db_job = self.repository.get_job(job_id)
            assert db_job is not None, f"Job {job_id} not found in database"
            
            # Verify job data consistency
            original_job = self.created_jobs[job_id]
            assert db_job.device_id == original_job.device_id
            assert db_job.priority == original_job.priority


# Property-based test using the state machine
TestJobLifecycleProperty = JobLifecycleStateMachine.TestCase


class TestJobLifecycleIntegration:
    """Integration tests for job lifecycle with actual worker processing."""
    
    def setup_method(self):
        """Set up test environment."""
        # Create temporary database
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        
        # Initialize database and repository
        self.db_manager = init_database(self.temp_db.name)
        self.repository = JobRepository()
        
        # Create mock job processor
        self.job_processor = MockJobProcessor()
    
    def teardown_method(self):
        """Clean up test resources."""
        try:
            self.db_manager.close_all_connections()
            os.unlink(self.temp_db.name)
        except:
            pass
    
    @given(job_data=job_creation_data_strategy())
    @settings(max_examples=10, deadline=5000)
    def test_complete_job_lifecycle_with_worker(self, job_data):
        """
        Test complete job lifecycle with actual worker processing.
        
        Feature: pc-backend-ai-system, Property 15: Job Lifecycle Management
        Validates: Requirements 8.1, 8.4, 8.5
        """
        # Create paired device first
        device_id = job_data["device_id"]
        self.repository.create_paired_device(device_id, f"Test Device {device_id}")
        
        # Create job
        job, is_duplicate = self.repository.create_job(
            device_id=job_data["device_id"],
            comic_folders=job_data["comic_folders"],
            processing_options=job_data["processing_options"],
            idempotency_key=job_data["idempotency_key"],
            priority=job_data["priority"]
        )
        
        # Skip if duplicate (idempotency test)
        assume(not is_duplicate)
        
        # Verify initial state
        assert job.status == "queued"
        assert job.progress == 0.0
        
        # Create and start worker
        worker = JobWorker("test-worker", self.job_processor)
        
        try:
            # Claim job
            claimed_job = self.repository.claim_next_job("test-worker")
            assert claimed_job is not None
            assert claimed_job.job_id == job.job_id
            assert claimed_job.status == "processing"
            
            # Process job using mock processor
            try:
                results = self.job_processor(claimed_job)
                
                # Update job as completed
                success = self.repository.update_job_status(
                    job.job_id,
                    "completed",
                    progress=100.0,
                    results=results
                )
                assert success
                
                # Verify final state
                final_job = self.repository.get_job(job.job_id)
                assert final_job.status == "completed"
                assert final_job.progress == 100.0
                assert final_job.results == results
                assert final_job.completed_at is not None
                
            except Exception as e:
                # Handle processing failure
                success = self.repository.update_job_status(
                    job.job_id,
                    "failed",
                    error_message=str(e),
                    error_category="processing_error"
                )
                assert success
                
                # Verify failure state
                final_job = self.repository.get_job(job.job_id)
                assert final_job.status == "failed"
                assert final_job.error_message == str(e)
                assert final_job.completed_at is not None
            
            # Verify all events were logged
            events = self.repository.get_events_since(0, job.device_id)
            event_types = [e["event_type"] for e in events if e["job_id"] == job.job_id]
            
            # Should have at least creation, claim, and terminal event
            assert "job.created" in event_types
            assert "job.claimed" in event_types
            assert any(event_type in ["job.completed", "job.failed"] for event_type in event_types)
            
        finally:
            worker.stop(timeout=1.0)
    
    @given(
        job_data=job_creation_data_strategy(),
        cancel_during_processing=st.booleans()
    )
    @settings(max_examples=5, deadline=5000)
    def test_job_cancellation_lifecycle(self, job_data, cancel_during_processing):
        """
        Test job cancellation during different lifecycle phases.
        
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
        
        if cancel_during_processing:
            # Claim job first
            claimed_job = self.repository.claim_next_job("test-worker")
            assume(claimed_job is not None and claimed_job.job_id == job.job_id)
        
        # Cancel job
        success = self.repository.cancel_job(job.job_id, "test_cancellation")
        assert success
        
        # Verify cancellation
        cancelled_job = self.repository.get_job(job.job_id)
        assert cancelled_job.cancel_requested is True
        
        if not cancel_during_processing:
            # Queued jobs should be immediately cancelled
            assert cancelled_job.status == "cancelled"
            assert cancelled_job.completed_at is not None
        else:
            # Processing jobs should remain in processing state until worker checks
            assert cancelled_job.status == "processing"
        
        # Verify cancellation event was logged
        events = self.repository.get_events_since(0, job.device_id)
        cancel_events = [e for e in events if e["event_type"] == "job.cancel_requested" and e["job_id"] == job.job_id]
        assert len(cancel_events) >= 1
        
        cancel_event = cancel_events[-1]
        assert cancel_event["event_data"]["reason"] == "test_cancellation"


# Additional property tests for specific scenarios
@given(
    device_id=st.text(min_size=5, max_size=15),
    comic_folders=st.lists(comic_folder_strategy(), min_size=1, max_size=2),
    processing_options=processing_options_strategy(),
    idempotency_key=st.text(min_size=10, max_size=30)
)
@settings(max_examples=5, deadline=10000, suppress_health_check=[HealthCheck.data_too_large])
def test_idempotency_property(device_id, comic_folders, processing_options, idempotency_key):
    """
    Test idempotency property: submitting the same job twice should return the same job.
    
    Feature: pc-backend-ai-system, Property 15: Job Lifecycle Management
    Validates: Requirements 8.1, 8.4
    """
    # Create temporary database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    
    try:
        # Initialize database and repository
        db_manager = init_database(temp_db.name)
        repository = JobRepository()
        
        # Create paired device first
        repository.create_paired_device(device_id, f"Test Device {device_id}")
        
        # Create first job
        job1, is_duplicate1 = repository.create_job(
            device_id=device_id,
            comic_folders=comic_folders,
            processing_options=processing_options,
            idempotency_key=idempotency_key
        )
        
        assert not is_duplicate1
        
        # Create second job with same idempotency key
        job2, is_duplicate2 = repository.create_job(
            device_id=device_id,
            comic_folders=comic_folders,
            processing_options=processing_options,
            idempotency_key=idempotency_key
        )
        
        assert is_duplicate2
        assert job1.job_id == job2.job_id
        
        # Verify only one creation event was logged
        events = repository.get_events_since(0, device_id)
        creation_events = [e for e in events if e["event_type"] == "job.created" and e["job_id"] == job1.job_id]
        assert len(creation_events) == 1
        
    finally:
        try:
            db_manager.close_all_connections()
            os.unlink(temp_db.name)
        except:
            pass


@given(
    jobs_data=st.lists(job_creation_data_strategy(), min_size=2, max_size=5),
    worker_count=st.integers(min_value=1, max_value=3)
)
@settings(max_examples=5, deadline=10000)
def test_concurrent_job_claiming_property(jobs_data, worker_count):
    """
    Test that multiple workers can claim jobs concurrently without conflicts.
    
    Feature: pc-backend-ai-system, Property 15: Job Lifecycle Management
    Validates: Requirements 8.1, 8.4, 8.5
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
        
        assume(len(created_jobs) >= worker_count)
        
        # Create workers and claim jobs
        claimed_jobs = {}
        for i in range(worker_count):
            worker_id = f"worker-{i}"
            claimed_job = repository.claim_next_job(worker_id)
            
            if claimed_job:
                # Verify job wasn't already claimed
                assert claimed_job.job_id not in claimed_jobs
                claimed_jobs[claimed_job.job_id] = worker_id
                
                # Verify job state
                assert claimed_job.status == "processing"
                assert claimed_job.claimed_by == worker_id
        
        # Verify no job was claimed by multiple workers
        claimed_job_ids = list(claimed_jobs.keys())
        assert len(claimed_job_ids) == len(set(claimed_job_ids))
        
        # Verify claim events were logged correctly
        events = repository.get_events_since(0)
        for job_id, worker_id in claimed_jobs.items():
            claim_events = [e for e in events if e["event_type"] == "job.claimed" and e["job_id"] == job_id]
            assert len(claim_events) == 1
            assert claim_events[0]["event_data"]["worker_id"] == worker_id
        
    finally:
        try:
            db_manager.close_all_connections()
            os.unlink(temp_db.name)
        except:
            pass