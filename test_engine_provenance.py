#!/usr/bin/env python3
"""
Simple test script to verify Engine Provenance implementation.
"""

import sys
import os
import json

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_instance_id():
    """Test the instance ID generation and persistence."""
    print("Testing instance ID generation...")
    
    from core.instance_id import get_or_create_instance_id, reset_instance_id
    from pathlib import Path
    
    # Test with a temporary file
    test_file = Path("temp/test_instance_id.txt")
    
    # Reset to ensure clean state
    instance_id1 = reset_instance_id(test_file)
    print(f"Generated instance ID: {instance_id1}")
    
    # Get the same ID again (should be persistent)
    instance_id2 = get_or_create_instance_id(test_file)
    print(f"Retrieved instance ID: {instance_id2}")
    
    assert instance_id1 == instance_id2, "Instance ID should be persistent"
    print("✓ Instance ID persistence test passed")
    
    # Clean up
    if test_file.exists():
        test_file.unlink()

def test_provenance_schema():
    """Test the provenance schema validation."""
    print("\nTesting provenance schema...")
    
    from schemas.engine_provenance import EngineProvenance, CapabilitiesWithProvenance
    
    # Test valid provenance
    provenance_data = {
        "engine": "remote_pc",
        "backend_id": "550e8400-e29b-41d4-a716-446655440000",
        "model_id": "llava-7b-q4",
        "transport": "http",
        "hardware": "CUDA",
        "gpu_name": "NVIDIA RTX 3050",
        "vram_mb": 8192,
        "build_mode": "prod"
    }
    
    provenance = EngineProvenance(**provenance_data)
    print(f"Created provenance: {provenance.engine}/{provenance.model_id}/{provenance.hardware}")
    
    # Test mock provenance
    mock_provenance_data = {
        "engine": "mock",
        "backend_id": "mock-backend-id",
        "model_id": None,
        "transport": "http",
        "hardware": "CPU"
    }
    
    mock_provenance = EngineProvenance(**mock_provenance_data)
    print(f"Created mock provenance: {mock_provenance.engine}/{mock_provenance.model_id}/{mock_provenance.hardware}")
    
    # Test capabilities with provenance
    capabilities_data = {
        "cuda_available": True,
        "gpu_name": "NVIDIA RTX 3050",
        "vram_total_mb": 8192,
        "vram_available_mb": 6144,
        "cpu_cores": 8,
        "ram_total_gb": 16.0,
        "supported_models": ["llava-7b-q4", "llava-13b-q4"],
        "max_concurrent_jobs": 2,
        "mock": False,
        "engine_provenance": provenance_data
    }
    
    capabilities = CapabilitiesWithProvenance(**capabilities_data)
    print(f"Created capabilities with provenance: mock={capabilities.mock}")
    
    print("✓ Provenance schema validation test passed")

def test_provenance_service():
    """Test the provenance service."""
    print("\nTesting provenance service...")
    
    from services.provenance_service import build_engine_provenance, is_mock_mode
    
    # Test real AI provenance
    provenance = build_engine_provenance(
        transport="http",
        model_id="llava-7b-q4",
        is_mock=False
    )
    
    print(f"Built provenance: {provenance.engine}/{provenance.model_id}/{provenance.hardware}")
    assert provenance.engine == "remote_pc", "Should be remote_pc for real AI"
    assert provenance.transport == "http", "Transport should match"
    assert provenance.backend_id is not None, "Backend ID should be generated"
    
    # Test mock provenance
    mock_provenance = build_engine_provenance(
        transport="ws",
        model_id=None,
        is_mock=True
    )
    
    print(f"Built mock provenance: {mock_provenance.engine}/{mock_provenance.model_id}/{mock_provenance.hardware}")
    assert mock_provenance.engine == "mock", "Should be mock for testing"
    assert mock_provenance.transport == "ws", "Transport should match"
    
    # Test mock detection
    mock_detected = is_mock_mode()
    print(f"Mock mode detected: {mock_detected}")
    
    print("✓ Provenance service test passed")

def test_json_serialization():
    """Test JSON serialization of provenance data."""
    print("\nTesting JSON serialization...")
    
    from services.provenance_service import build_engine_provenance
    
    provenance = build_engine_provenance(
        transport="http",
        model_id="llava-7b-q4",
        is_mock=False
    )
    
    # Test model_dump (Pydantic v2 method)
    provenance_dict = provenance.model_dump()
    print(f"Serialized provenance: {json.dumps(provenance_dict, indent=2)}")
    
    # Verify all required fields are present
    required_fields = ["engine", "backend_id", "transport", "hardware"]
    for field in required_fields:
        assert field in provenance_dict, f"Required field {field} missing"
    
    print("✓ JSON serialization test passed")

def main():
    """Run all tests."""
    print("=== Engine Provenance Implementation Test ===\n")
    
    try:
        test_instance_id()
        test_provenance_schema()
        test_provenance_service()
        test_json_serialization()
        
        print("\n=== All tests passed! ===")
        print("Engine Provenance implementation is working correctly.")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()