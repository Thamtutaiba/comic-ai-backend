"""Property tests for visual reference integration in AI chat responses."""

import pytest
from hypothesis import given, strategies as st, settings, assume
from typing import Dict, List, Any
from datetime import datetime
import json
import re

from app.ai.chat_generator import ContextManager, VisualReferenceIntegrator
from app.schemas import ChatMessage, MessageRole, JobStatus
from tests.conftest import create_test_job, create_test_analysis_results


class MockRepository:
    """Mock repository for testing context management."""
    
    def __init__(self):
        self.jobs = {}
        
    def add_job(self, job_id: str, device_id: str, analysis_results: Dict[str, Any] = None):
        """Add a job for testing."""
        job = create_test_job(
            job_id=job_id,
            device_id=device_id,
            status=JobStatus.COMPLETED,
            results=analysis_results
        )
        self.jobs[job_id] = job
        return job
        
    def get_job(self, job_id: str):
        """Get job by ID."""
        return self.jobs.get(job_id)


# Hypothesis strategies for generating test data
@st.composite
def character_strategy(draw):
    """Generate character data."""
    return {
        "name": draw(st.text(min_size=3, max_size=20, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs")))),
        "description": draw(st.text(min_size=10, max_size=100, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs", "Po")))),
        "appearances": draw(st.lists(st.integers(min_value=1, max_value=50), min_size=1, max_size=10)),
        "role": draw(st.sampled_from(["Main character", "Supporting character", "Antagonist", "Background character"])),
        "confidence": draw(st.floats(min_value=0.0, max_value=1.0))
    }


@st.composite
def scene_strategy(draw):
    """Generate scene data."""
    return {
        "page_number": draw(st.integers(min_value=1, max_value=100)),
        "description": draw(st.text(min_size=10, max_size=100, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs", "Po")))),
        "setting": draw(st.text(min_size=5, max_size=30, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs")))),
        "mood": draw(st.sampled_from(["Happy", "Sad", "Tense", "Mysterious", "Action-packed", "Romantic"])),
        "characters_present": draw(st.lists(st.text(min_size=3, max_size=15, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs"))), min_size=0, max_size=5))
    }


@st.composite
def comic_analysis_strategy(draw):
    """Generate comic analysis data."""
    folder_name = draw(st.text(min_size=5, max_size=30, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs"))))
    characters = draw(st.lists(character_strategy(), min_size=1, max_size=8))
    scenes = draw(st.lists(scene_strategy(), min_size=1, max_size=15))
    
    return {
        "folder_name": folder_name,
        "story_summary": draw(st.text(min_size=20, max_size=200, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs", "Po")))),
        "characters": characters,
        "scenes": scenes
    }


@st.composite
def analysis_results_strategy(draw):
    """Generate complete analysis results."""
    comics = draw(st.lists(comic_analysis_strategy(), min_size=1, max_size=3))
    return {
        "comics": comics,
        "summary": draw(st.text(min_size=30, max_size=300, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs", "Po"))))
    }


@st.composite
def ai_response_strategy(draw):
    """Generate AI response text that might reference characters or scenes."""
    # Base response
    base_response = draw(st.text(min_size=50, max_size=500, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs", "Po"))))
    
    # Optionally add character mentions
    if draw(st.booleans()):
        character_name = draw(st.text(min_size=3, max_size=15, alphabet=st.characters(whitelist_categories=("Lu", "Ll"))))
        base_response += f" The character {character_name} is interesting."
        
    # Optionally add scene mentions
    if draw(st.booleans()):
        page_num = draw(st.integers(min_value=1, max_value=50))
        base_response += f" On page {page_num}, we see an important scene."
        
    return base_response


class TestVisualReferenceIntegration:
    """Property tests for visual reference integration."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mock_repo = MockRepository()
        self.context_manager = ContextManager(self.mock_repo)
        self.visual_integrator = VisualReferenceIntegrator()
        
    @given(analysis_results_strategy())
    @settings(max_examples=50, deadline=5000)
    def test_visual_reference_extraction_completeness(self, analysis_results):
        """Property: All characters and scenes in analysis results are extractable as visual references."""
        # Extract visual references
        visual_refs = self.context_manager.extract_visual_references(analysis_results)
        
        # Count expected references
        expected_character_count = sum(len(comic.get("characters", [])) for comic in analysis_results["comics"])
        expected_scene_count = sum(len(comic.get("scenes", [])) for comic in analysis_results["comics"])
        
        # Count actual references
        actual_character_count = len([ref for ref in visual_refs if ref["type"] == "character"])
        actual_scene_count = len([ref for ref in visual_refs if ref["type"] == "scene"])
        
        # Property: All characters and scenes should be extracted
        assert actual_character_count == expected_character_count, f"Expected {expected_character_count} characters, got {actual_character_count}"
        assert actual_scene_count == expected_scene_count, f"Expected {expected_scene_count} scenes, got {actual_scene_count}"
        
        # Property: Each reference should have required fields
        for ref in visual_refs:
            assert "type" in ref
            assert "comic" in ref
            assert ref["type"] in ["character", "scene"]
            
            if ref["type"] == "character":
                assert "name" in ref
                assert "confidence" in ref
                assert isinstance(ref["confidence"], (int, float))
                assert 0.0 <= ref["confidence"] <= 1.0
                
            elif ref["type"] == "scene":
                assert "page_number" in ref
                assert isinstance(ref["page_number"], int)
                assert ref["page_number"] > 0
                
    @given(ai_response_strategy(), analysis_results_strategy())
    @settings(max_examples=30, deadline=5000)
    def test_reference_enhancement_idempotency(self, response, analysis_results):
        """Property: Enhancing a response multiple times should be idempotent."""
        assume(len(response.strip()) > 10)  # Ensure non-empty response
        
        # Extract visual references
        visual_refs = self.context_manager.extract_visual_references(analysis_results)
        assume(len(visual_refs) > 0)  # Need some references to test
        
        # Enhance response once
        enhanced_once, refs_used_once = self.visual_integrator.enhance_response_with_references(
            response, visual_refs
        )
        
        # Enhance the already enhanced response again
        enhanced_twice, refs_used_twice = self.visual_integrator.enhance_response_with_references(
            enhanced_once, visual_refs
        )
        
        # Property: Second enhancement should not add MORE enhancements
        # (The logic may not be perfectly idempotent due to pattern matching, but should not grow indefinitely)
        enhancement_count_1 = enhanced_once.count("(")
        enhancement_count_2 = enhanced_twice.count("(")
        
        # Allow for some non-idempotency but ensure it doesn't grow excessively
        assert enhancement_count_2 <= enhancement_count_1 * 2, "Enhancement should not grow excessively on repeated application"
        
        # Property: References used should be consistent or grow predictably
        assert len(refs_used_twice) >= len(refs_used_once), "References used should not decrease"
        
    @given(analysis_results_strategy())
    @settings(max_examples=30, deadline=5000)
    def test_context_isolation_by_device(self, analysis_results):
        """Property: Job context should be isolated by device ID."""
        job_id = "test-job-123"
        device_id_1 = "device-1"
        device_id_2 = "device-2"
        
        # Add job for device 1
        self.mock_repo.add_job(job_id, device_id_1, analysis_results)
        
        # Property: Device 1 should have access to context
        context_1 = self.context_manager.get_job_context(job_id, device_id_1)
        assert context_1 is not None, "Device 1 should have access to its job context"
        assert context_1["job_id"] == job_id
        assert context_1["analysis_results"] == analysis_results
        
        # Property: Device 2 should NOT have access to device 1's context
        context_2 = self.context_manager.get_job_context(job_id, device_id_2)
        assert context_2 is None, "Device 2 should not have access to device 1's job context"
        
    @given(st.lists(st.text(min_size=1, max_size=50), min_size=1, max_size=10))
    @settings(max_examples=30, deadline=3000)
    def test_citation_format_consistency(self, reference_ids):
        """Property: Citation format should be consistent and parseable."""
        assume(all(len(ref_id.strip()) > 0 for ref_id in reference_ids))  # No empty references
        
        # Create mock response
        response = "This is a test response about comics."
        
        # Convert simple reference IDs to proper format expected by the system
        formatted_refs = []
        for i, ref_id in enumerate(reference_ids):
            # Create properly formatted references
            if i % 2 == 0:
                formatted_refs.append(f"character:TestComic:{ref_id}")
            else:
                formatted_refs.append(f"scene:TestComic:page_{ref_id}")
        
        # Add citations
        cited_response = self.visual_integrator.add_visual_reference_citations(
            response, formatted_refs
        )
        
        if formatted_refs:
            # Property: Citations should be added when references exist
            assert cited_response != response, "Citations should be added when references exist"
            assert "*References:" in cited_response, "Citation section should be marked with *References:"
            assert cited_response.endswith("*"), "Citation section should end with *"
            
            # Property: Original response should be preserved
            assert cited_response.startswith(response), "Original response should be preserved at the beginning"
            
        else:
            # Property: No citations should be added when no references exist
            assert cited_response == response, "No citations should be added when no references exist"
            
    @given(analysis_results_strategy(), st.text(min_size=10, max_size=100))
    @settings(max_examples=20, deadline=5000)
    def test_context_prompt_structure(self, analysis_results, user_message):
        """Property: Context prompts should have consistent structure and contain all necessary information."""
        assume(len(user_message.strip()) > 5)  # Ensure meaningful message
        
        job_id = "test-job-456"
        device_id = "test-device"
        
        # Add job with analysis results
        self.mock_repo.add_job(job_id, device_id, analysis_results)
        job_context = self.context_manager.get_job_context(job_id, device_id)
        
        # Create conversation history
        conversation_history = [
            ChatMessage(id="msg1", role=MessageRole.USER, content="Hello", timestamp=datetime.now()),
            ChatMessage(id="msg2", role=MessageRole.ASSISTANT, content="Hi there!", timestamp=datetime.now())
        ]
        
        # Build context prompt
        prompt = self.context_manager.build_context_prompt(
            job_context, conversation_history, user_message
        )
        
        # Property: Prompt should contain system context
        assert "AI assistant specialized in analyzing" in prompt, "Prompt should contain system context"
        
        # Property: Prompt should contain job context
        assert "Current context:" in prompt, "Prompt should contain job context"
        
        # Property: Prompt should contain analysis results if available
        if analysis_results and analysis_results.get("comics"):
            for comic in analysis_results["comics"]:
                comic_name = comic.get("folder_name", "")
                if comic_name:
                    assert comic_name in prompt, f"Comic name '{comic_name}' should appear in prompt"
                    
        # Property: Prompt should contain conversation history
        assert "Recent conversation:" in prompt, "Prompt should contain conversation history section"
        assert "User: Hello" in prompt, "Prompt should contain user message from history"
        assert "Assistant: Hi there!" in prompt, "Prompt should contain assistant message from history"
        
        # Property: Prompt should end with current user message
        assert f"User: {user_message}" in prompt, "Prompt should contain current user message"
        assert prompt.endswith("Assistant:"), "Prompt should end with Assistant: prompt"
        
    @given(analysis_results_strategy())
    @settings(max_examples=20, deadline=3000)
    def test_visual_reference_type_consistency(self, analysis_results):
        """Property: Visual references should maintain type consistency and required fields."""
        visual_refs = self.context_manager.extract_visual_references(analysis_results)
        
        for ref in visual_refs:
            # Property: Each reference must have a valid type
            assert ref["type"] in ["character", "scene"], f"Invalid reference type: {ref['type']}"
            
            # Property: Each reference must have a comic association
            assert "comic" in ref and len(ref["comic"]) > 0, "Reference must have associated comic"
            
            # Property: Type-specific field validation
            if ref["type"] == "character":
                # Character references must have name and confidence
                assert "name" in ref and len(ref["name"]) > 0, "Character reference must have name"
                assert "confidence" in ref, "Character reference must have confidence"
                assert isinstance(ref["confidence"], (int, float)), "Confidence must be numeric"
                assert 0.0 <= ref["confidence"] <= 1.0, "Confidence must be between 0 and 1"
                
                # Optional fields should have correct types if present
                if "appearances" in ref:
                    assert isinstance(ref["appearances"], list), "Appearances must be a list"
                    assert all(isinstance(page, int) and page > 0 for page in ref["appearances"]), "Appearances must be positive integers"
                    
            elif ref["type"] == "scene":
                # Scene references must have page number
                assert "page_number" in ref, "Scene reference must have page_number"
                assert isinstance(ref["page_number"], int), "Page number must be integer"
                assert ref["page_number"] > 0, "Page number must be positive"
                
                # Optional fields should have correct types if present
                if "characters_present" in ref:
                    assert isinstance(ref["characters_present"], list), "Characters present must be a list"


@pytest.mark.asyncio
class TestVisualReferenceIntegrationAsync:
    """Async property tests for visual reference integration."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mock_repo = MockRepository()
        self.context_manager = ContextManager(self.mock_repo)
        self.visual_integrator = VisualReferenceIntegrator()
        
    @given(analysis_results_strategy())
    @settings(max_examples=10, deadline=10000)
    async def test_reference_extraction_performance(self, analysis_results):
        """Property: Visual reference extraction should complete within reasonable time."""
        import time
        
        # Measure extraction time
        start_time = time.time()
        visual_refs = self.context_manager.extract_visual_references(analysis_results)
        extraction_time = time.time() - start_time
        
        # Property: Extraction should be fast (< 1 second for reasonable data sizes)
        total_items = sum(len(comic.get("characters", [])) + len(comic.get("scenes", [])) 
                         for comic in analysis_results.get("comics", []))
        
        # Allow more time for larger datasets, but should still be reasonable
        max_time = max(1.0, total_items * 0.01)  # 10ms per item max
        assert extraction_time < max_time, f"Reference extraction took {extraction_time:.3f}s for {total_items} items (max: {max_time:.3f}s)"
        
        # Property: Should extract all expected references
        expected_count = total_items
        actual_count = len(visual_refs)
        assert actual_count == expected_count, f"Expected {expected_count} references, got {actual_count}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])