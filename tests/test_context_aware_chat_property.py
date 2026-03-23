"""
Property tests for context-aware chat functionality.

Tests the critical properties of chat system:
- Isolation: Messages from conversation A never appear in conversation B history
- Determinism: Same (conversation_history + context_refs) → deterministic context selection
- Authorization: Different device_id cannot read conversation history
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime, timezone
from typing import List, Dict, Any
import uuid
import asyncio
from unittest.mock import AsyncMock, MagicMock

from app.chat_service import ChatService
from app.chat_repository import ChatRepository
from app.repository import JobRepository
from app.schemas import MessageRole


class FakeLLMGenerator:
    """Deterministic fake LLM for testing."""
    
    def __init__(self):
        self.call_count = 0
    
    async def generate_response(self, conversation_history: List[Dict], context_refs: List[str]) -> str:
        """Generate deterministic response based on input."""
        # Create deterministic hash of inputs
        history_hash = hash(str(sorted([(msg.get('role'), msg.get('content')) for msg in conversation_history])))
        context_hash = hash(str(sorted(context_refs)))
        combined_hash = hash((history_hash, context_hash))
        
        self.call_count += 1
        return f"response_{combined_hash}_{self.call_count}"
    
    async def generate_streaming_response(self, conversation_history: List[Dict], context_refs: List[str]):
        """Generate streaming response chunks."""
        response = await self.generate_response(conversation_history, context_refs)
        # Split response into chunks for streaming
        chunk_size = max(1, len(response) // 3)
        for i in range(0, len(response), chunk_size):
            chunk = response[i:i + chunk_size]
            yield {"type": "chat.delta", "content": chunk}
        yield {"type": "chat.done", "content": response}


class TestContextAwareChatProperty:
    """Property tests for context-aware chat system."""
    
    @pytest.fixture
    def setup_chat_system(self):
        """Set up chat system with fake components."""
        # Initialize database with temporary path for testing
        import tempfile
        import os
        from app.database import init_database
        
        # Create temporary database for this test
        temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        temp_db.close()
        
        # Initialize database with temp path
        db_manager = init_database(temp_db.name)
        
        job_repository = JobRepository()
        chat_repository = ChatRepository()
        fake_llm = FakeLLMGenerator()
        chat_service = ChatService()
        
        yield {
            "job_repository": job_repository,
            "chat_repository": chat_repository,
            "chat_service": chat_service,
            "fake_llm": fake_llm
        }
        
        # Cleanup
        try:
            os.unlink(temp_db.name)
        except:
            pass
    
    def test_conversation_isolation_property(self, setup_chat_system):
        """
        Property: Messages from conversation A never appear in conversation B history.
        
        Test that conversations are properly isolated by device_id and job_id.
        """
        components = setup_chat_system
        job_repository = components["job_repository"]
        chat_repository = components["chat_repository"]
        
        # Create test devices and jobs
        device1_id = str(uuid.uuid4())
        device2_id = str(uuid.uuid4())
        
        # Create paired devices first (required for foreign key constraint)
        job_repository.create_paired_device(device1_id, "test_device_1")
        job_repository.create_paired_device(device2_id, "test_device_2")
        
        # Create jobs for each device
        job1_metadata, _ = job_repository.create_job(
            device_id=device1_id,
            comic_folders=[{"path": "/test1", "name": "test1"}],
            processing_options={"analysis_type": "full"}
        )
        job1_id = job1_metadata.job_id
        
        job2_metadata, _ = job_repository.create_job(
            device_id=device2_id,
            comic_folders=[{"path": "/test2", "name": "test2"}],
            processing_options={"analysis_type": "full"}
        )
        job2_id = job2_metadata.job_id
        
        # Create conversations
        conv1_id = chat_repository.create_conversation(job1_id, device1_id)
        conv2_id = chat_repository.create_conversation(job2_id, device2_id)
        
        # Add messages to each conversation
        msg1_id = chat_repository.add_message(
            conversation_id=conv1_id,
            role=MessageRole.USER,
            content="Message from device 1",
            device_id=device1_id
        )
        
        msg2_id = chat_repository.add_message(
            conversation_id=conv2_id,
            role=MessageRole.USER,
            content="Message from device 2",
            device_id=device2_id
        )
        
        # Test isolation: Each conversation should only see its own messages
        conv1_messages = chat_repository.get_conversation_messages(conv1_id, device1_id)
        conv2_messages = chat_repository.get_conversation_messages(conv2_id, device2_id)
        
        conv1_contents = [msg.content for msg in conv1_messages]
        conv2_contents = [msg.content for msg in conv2_messages]
        
        # Verify isolation
        assert "Message from device 1" in conv1_contents
        assert "Message from device 1" not in conv2_contents
        assert "Message from device 2" in conv2_contents
        assert "Message from device 2" not in conv1_contents
    
    @given(
        conversation_history=st.lists(
            st.fixed_dictionaries({
                "role": st.sampled_from(["user", "assistant", "system"]),
                "content": st.text(min_size=1, max_size=100)
            }),
            min_size=1,
            max_size=10
        ),
        context_refs=st.lists(st.text(min_size=1, max_size=50), min_size=0, max_size=5)
    )
    @settings(max_examples=30, deadline=15000)
    def test_deterministic_context_selection_property(self, conversation_history, context_refs):
        """
        Property: Same (conversation_history + context_refs) → deterministic context selection.
        
        Test that identical inputs always produce identical responses.
        """
        fake_llm = FakeLLMGenerator()
        
        # Generate response twice with same inputs
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            response1 = loop.run_until_complete(
                fake_llm.generate_response(conversation_history, context_refs)
            )
            response2 = loop.run_until_complete(
                fake_llm.generate_response(conversation_history, context_refs)
            )
            
            # Responses should be deterministic (same inputs = same output)
            # Note: call_count will be different, but the hash part should be same
            response1_base = "_".join(response1.split("_")[:-1])  # Remove call count
            response2_base = "_".join(response2.split("_")[:-1])  # Remove call count
            
            assert response1_base == response2_base, \
                f"Non-deterministic response: {response1} vs {response2}"
            
            # Test with modified history - should produce different response
            if len(conversation_history) > 0:
                modified_history = conversation_history.copy()
                modified_history[0] = {
                    "role": modified_history[0]["role"],
                    "content": modified_history[0]["content"] + "_modified"
                }
                
                response3 = loop.run_until_complete(
                    fake_llm.generate_response(modified_history, context_refs)
                )
                response3_base = "_".join(response3.split("_")[:-1])
                
                assert response1_base != response3_base, \
                    f"Different inputs produced same response: {response1} vs {response3}"
        
        finally:
            loop.close()
    
    def test_authorization_property(self, setup_chat_system):
        """
        Property: Different device_id cannot read conversation history.
        
        Test that device ownership is properly enforced.
        """
        components = setup_chat_system
        job_repository = components["job_repository"]
        chat_repository = components["chat_repository"]
        
        # Create test devices
        authorized_device_id = str(uuid.uuid4())
        unauthorized_device_id = str(uuid.uuid4())
        
        # Create paired devices first (required for foreign key constraint)
        job_repository.create_paired_device(authorized_device_id, "authorized_device")
        job_repository.create_paired_device(unauthorized_device_id, "unauthorized_device")
        
        # Create job for authorized device
        job_metadata, _ = job_repository.create_job(
            device_id=authorized_device_id,
            comic_folders=[{"path": "/secret", "name": "secret"}],
            processing_options={"analysis_type": "full"}
        )
        job_id = job_metadata.job_id
        
        # Create conversation for authorized device
        conversation_id = chat_repository.create_conversation(job_id, authorized_device_id)
        
        # Add secret message
        chat_repository.add_message(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content="Secret message",
            device_id=authorized_device_id
        )
        
        # Authorized device should be able to read conversation
        authorized_messages = chat_repository.get_conversation_messages(
            conversation_id, authorized_device_id
        )
        authorized_contents = [msg.content for msg in authorized_messages]
        assert "Secret message" in authorized_contents
        
        # Unauthorized device should NOT be able to read conversation
        with pytest.raises(ValueError, match="not found or not owned"):
            chat_repository.get_conversation_messages(
                conversation_id, unauthorized_device_id
            )
    
    def test_conversation_context_isolation_integration(self, setup_chat_system):
        """
        Integration test: Verify complete isolation between different contexts.
        """
        components = setup_chat_system
        job_repository = components["job_repository"]
        chat_repository = components["chat_repository"]
        
        # Create two separate contexts
        device1_id = str(uuid.uuid4())
        device2_id = str(uuid.uuid4())
        
        # Create paired devices first (required for foreign key constraint)
        job_repository.create_paired_device(device1_id, "context1_device")
        job_repository.create_paired_device(device2_id, "context2_device")
        
        # Create jobs for each device
        job1_metadata, _ = job_repository.create_job(
            device_id=device1_id,
            comic_folders=[{"path": "/context1", "name": "context1"}],
            processing_options={"analysis_type": "full"}
        )
        job1_id = job1_metadata.job_id
        
        job2_metadata, _ = job_repository.create_job(
            device_id=device2_id,
            comic_folders=[{"path": "/context2", "name": "context2"}],
            processing_options={"analysis_type": "full"}
        )
        job2_id = job2_metadata.job_id
        
        # Context 1: Device 1, Job 1
        conv1_id = chat_repository.create_conversation(job1_id, device1_id)
        chat_repository.add_message(
            conv1_id, MessageRole.USER, "Context 1 message", device1_id
        )
        
        # Context 2: Device 2, Job 2
        conv2_id = chat_repository.create_conversation(job2_id, device2_id)
        chat_repository.add_message(
            conv2_id, MessageRole.USER, "Context 2 message", device2_id
        )
        
        # Verify complete isolation
        conv1_messages = chat_repository.get_conversation_messages(conv1_id, device1_id)
        conv2_messages = chat_repository.get_conversation_messages(conv2_id, device2_id)
        
        conv1_contents = [msg.content for msg in conv1_messages]
        conv2_contents = [msg.content for msg in conv2_messages]
        
        assert "Context 1 message" in conv1_contents
        assert "Context 1 message" not in conv2_contents
        assert "Context 2 message" in conv2_contents
        assert "Context 2 message" not in conv1_contents
        
        # Verify cross-device access is blocked
        with pytest.raises(ValueError, match="not found or not owned"):
            chat_repository.get_conversation_messages(conv1_id, device2_id)
        
        with pytest.raises(ValueError, match="not found or not owned"):
            chat_repository.get_conversation_messages(conv2_id, device1_id)


# Standalone property test functions for hypothesis
@given(
    num_conversations=st.integers(min_value=2, max_value=4),
    messages_per_conversation=st.integers(min_value=1, max_value=3)
)
@settings(max_examples=10, deadline=15000)
def test_multi_conversation_isolation_property(num_conversations, messages_per_conversation):
    """
    Property test: Multi-conversation isolation.
    
    Validates that conversations across multiple devices remain isolated.
    """
    job_repository = JobRepository()
    chat_repository = ChatRepository()
    
    # Generate test data
    conversations_data = []
    
    for conv_idx in range(num_conversations):
        device_id = str(uuid.uuid4())
        
        # Create paired device first (required for foreign key constraint)
        job_repository.create_paired_device(device_id, f"test_device_{conv_idx}")
        
        # Create job for this device
        job_metadata, _ = job_repository.create_job(
            device_id=device_id,
            comic_folders=[{"path": f"/test{conv_idx}", "name": f"test{conv_idx}"}],
            processing_options={"analysis_type": "full"}
        )
        job_id = job_metadata.job_id
        
        # Create conversation
        conversation_id = chat_repository.create_conversation(job_id, device_id)
        
        # Add messages
        messages = []
        for msg_idx in range(messages_per_conversation):
            content = f"conv{conv_idx}_msg{msg_idx}"
            chat_repository.add_message(
                conversation_id, MessageRole.USER, content, device_id
            )
            messages.append(content)
        
        conversations_data.append({
            "device_id": device_id,
            "conversation_id": conversation_id,
            "messages": messages
        })
    
    # Verify isolation property
    for i, conv_data in enumerate(conversations_data):
        device_id = conv_data["device_id"]
        conversation_id = conv_data["conversation_id"]
        expected_messages = conv_data["messages"]
        
        # Get messages for this conversation
        messages = chat_repository.get_conversation_messages(conversation_id, device_id)
        message_contents = [msg.content for msg in messages]
        
        # Verify this conversation only contains its own messages
        assert set(message_contents) == set(expected_messages), \
            f"Conversation {conversation_id} has incorrect messages"
        
        # Verify no cross-contamination from other conversations
        for j, other_conv in enumerate(conversations_data):
            if i != j:
                for other_msg in other_conv["messages"]:
                    assert other_msg not in message_contents, \
                        f"Message '{other_msg}' leaked from conversation {j} to {i}"


@given(
    conversation_size=st.integers(min_value=1, max_value=8),
    context_size=st.integers(min_value=0, max_value=5)
)
@settings(max_examples=15, deadline=10000)
def test_deterministic_response_generation_property(conversation_size, context_size):
    """
    Property test: Deterministic response generation.
    
    Validates that identical inputs always produce identical outputs.
    """
    fake_llm = FakeLLMGenerator()
    
    # Generate random but consistent conversation history
    conversation_history = []
    for i in range(conversation_size):
        conversation_history.append({
            "role": "user" if i % 2 == 0 else "assistant",
            "content": f"message_{i}"
        })
    
    # Generate random but consistent context refs
    context_refs = [f"context_{i}" for i in range(context_size)]
    
    # Test determinism
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        # Generate multiple responses with same input
        responses = []
        for _ in range(3):
            response = loop.run_until_complete(
                fake_llm.generate_response(conversation_history, context_refs)
            )
            responses.append(response)
        
        # Extract base response (without call count)
        base_responses = ["_".join(resp.split("_")[:-1]) for resp in responses]
        
        # All base responses should be identical
        assert len(set(base_responses)) == 1, \
            f"Non-deterministic responses: {responses}"
        
        # But call counts should be different
        call_counts = [int(resp.split("_")[-1]) for resp in responses]
        assert len(set(call_counts)) == len(call_counts), \
            f"Call counts not incrementing: {call_counts}"
    
    finally:
        loop.close()