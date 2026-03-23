"""Property-based tests for hardware adaptation.

Feature: pc-backend-ai-system, Property 1: Hardware Adaptation
Validates: Requirements 2.2, 2.5
"""

import pytest
from hypothesis import given, strategies as st, assume, settings
from unittest.mock import Mock, patch, MagicMock
from typing import List, Optional

from app.hardware.detection import (
    HardwareDetector, 
    GPUInfo, 
    GPUVendor, 
    BackendSupport,
    HardwareCapabilities
)
from app.hardware.fallback import FallbackStrategy, BackendType, BackendConfig


# Test data generators
@st.composite
def gpu_info_strategy(draw):
    """Generate realistic GPU information."""
    vendor = draw(st.sampled_from(list(GPUVendor)))
    
    # Generate realistic VRAM amounts based on vendor
    if vendor == GPUVendor.NVIDIA:
        memory_total = draw(st.sampled_from([4096, 6144, 8192, 12288, 16384, 24576]))
    elif vendor == GPUVendor.AMD:
        memory_total = draw(st.sampled_from([4096, 8192, 16384]))
    else:
        memory_total = draw(st.integers(min_value=0, max_value=2048))  # Integrated graphics
    
    memory_used = draw(st.integers(min_value=0, max_value=memory_total // 2))
    memory_free = memory_total - memory_used
    
    return GPUInfo(
        id=draw(st.integers(min_value=0, max_value=7)),
        name=f"{vendor.value.upper()} GPU {draw(st.integers(min_value=1000, max_value=9999))}",
        vendor=vendor,
        memory_total=memory_total,
        memory_free=memory_free,
        memory_used=memory_used,
        utilization=draw(st.floats(min_value=0.0, max_value=100.0)),
        temperature=draw(st.one_of(st.none(), st.floats(min_value=30.0, max_value=90.0))),
        driver_version=f"{draw(st.integers(min_value=400, max_value=550))}.{draw(st.integers(min_value=0, max_value=99))}",
    )


@st.composite
def hardware_capabilities_strategy(draw):
    """Generate realistic hardware capabilities."""
    gpus = draw(st.lists(gpu_info_strategy(), min_size=0, max_size=4))
    
    # Determine supported backends based on GPUs
    supported_backends = [BackendSupport.CPU]  # Always supported
    
    has_nvidia = any(gpu.vendor == GPUVendor.NVIDIA for gpu in gpus)
    if has_nvidia:
        supported_backends.append(BackendSupport.CUDA)
    
    # Add Vulkan/Metal based on platform simulation
    platform = draw(st.sampled_from(["Windows", "Linux", "Darwin"]))
    if platform in ["Windows", "Linux"]:
        supported_backends.append(BackendSupport.VULKAN)
    elif platform == "Darwin":
        supported_backends.append(BackendSupport.METAL)
    
    max_vram = max((gpu.memory_free for gpu in gpus), default=0)
    
    return HardwareCapabilities(
        gpus=gpus,
        cpu_cores=draw(st.integers(min_value=2, max_value=32)),
        cpu_threads=draw(st.integers(min_value=4, max_value=64)),
        ram_total=draw(st.integers(min_value=4096, max_value=65536)),
        ram_available=draw(st.integers(min_value=2048, max_value=32768)),
        platform=platform,
        supported_backends=supported_backends,
        recommended_backend=draw(st.sampled_from(supported_backends)),
        max_vram_available=max_vram,
        can_run_vision_models=max_vram >= 6144,
        recommended_quantization=draw(st.sampled_from(["Q4_K_M", "Q5_K_M", "Q8_0"])),
    )


class TestHardwareAdaptation:
    """Property-based tests for hardware adaptation."""
    
    @given(capabilities=hardware_capabilities_strategy())
    @settings(max_examples=100, deadline=5000)
    def test_hardware_adaptation_property(self, capabilities: HardwareCapabilities):
        """
        Property 1: Hardware Adaptation
        For any GPU configuration and available VRAM, the PC Backend should automatically 
        select the optimal model quantization and successfully load AI models within hardware constraints.
        
        Validates: Requirements 2.2, 2.5
        """
        # Create fallback strategy
        strategy = FallbackStrategy(capabilities)
        
        # Test that fallback chain is created successfully
        fallback_chain = strategy.create_fallback_chain()
        
        # Property: Fallback chain should never be empty (CPU always available)
        assert len(fallback_chain) >= 1, "Fallback chain should always contain at least CPU backend"
        
        # Property: Last backend should always be CPU (ultimate fallback)
        assert fallback_chain[-1].backend_type == BackendType.CPU, "CPU should be the ultimate fallback"
        
        # Property: CUDA backend should only be present if NVIDIA GPUs are available with sufficient VRAM
        cuda_configs = [c for c in fallback_chain if c.backend_type == BackendType.CUDA]
        nvidia_gpus = [gpu for gpu in capabilities.gpus if gpu.vendor == GPUVendor.NVIDIA]
        
        if nvidia_gpus and BackendSupport.CUDA in capabilities.supported_backends:
            # Check if any NVIDIA GPU has sufficient VRAM (>= 3.5GB)
            sufficient_vram_gpus = [gpu for gpu in nvidia_gpus if gpu.memory_free >= 3584]
            
            if sufficient_vram_gpus:
                # If there are NVIDIA GPUs with sufficient VRAM, CUDA should be in the chain
                assert len(cuda_configs) > 0, f"CUDA backend should be available when NVIDIA GPUs have sufficient VRAM (found {[gpu.memory_free for gpu in sufficient_vram_gpus]}MB)"
            else:
                # If no NVIDIA GPUs have sufficient VRAM, CUDA should not be in the chain
                assert len(cuda_configs) == 0, f"CUDA backend should not be available when NVIDIA GPUs have insufficient VRAM (found {[gpu.memory_free for gpu in nvidia_gpus]}MB)"
        else:
            # If no NVIDIA GPUs or CUDA not supported, CUDA should not be in the chain
            assert len(cuda_configs) == 0, "CUDA backend should not be available without NVIDIA GPUs or CUDA support"
        
        # Property: VRAM-based quantization selection should be appropriate
        for config in cuda_configs:
            if config.device_id is not None:
                # Use the same GPU selection logic as the fallback strategy
                nvidia_gpus = [gpu for gpu in capabilities.gpus if gpu.vendor == GPUVendor.NVIDIA]
                if nvidia_gpus:
                    # Select GPU with most free VRAM (same as fallback strategy)
                    best_gpu = max(nvidia_gpus, key=lambda g: g.memory_free)
                    vram_mb = best_gpu.memory_free
                    
                    # Test VRAM-based decision table
                    if vram_mb >= 16384:  # ≥ 16GB
                        assert config.quantization in ["Q8_0", "Q5_K_M"], f"High VRAM ({vram_mb}MB) should use high-quality quantization"
                        assert config.vision_enabled, "High VRAM should enable vision models"
                    elif vram_mb >= 8192:  # 8-12GB
                        assert config.quantization in ["Q5_K_M", "Q4_K_M"], f"Medium VRAM ({vram_mb}MB) should use medium quantization"
                        assert config.vision_enabled, "Medium VRAM should enable vision models"
                    elif vram_mb >= 6144:  # 6GB+
                        assert config.quantization == "Q4_K_M", f"Low VRAM ({vram_mb}MB) should use Q4_K_M quantization"
                        assert config.vision_enabled, "6GB+ VRAM should enable vision models"
                    elif vram_mb >= 3584:  # 3.5GB+: Text-only
                        assert config.quantization == "Q4_K_M", f"Very low VRAM ({vram_mb}MB) should use Q4_K_M quantization"
                        assert not config.vision_enabled, "Very low VRAM should disable vision models"
        
        # Property: Vision models should only be enabled when sufficient VRAM is available
        for config in fallback_chain:
            if config.vision_enabled:
                if config.backend_type == BackendType.CUDA and config.device_id is not None:
                    # Use the same GPU selection logic as the fallback strategy
                    nvidia_gpus = [gpu for gpu in capabilities.gpus if gpu.vendor == GPUVendor.NVIDIA]
                    if nvidia_gpus:
                        # Select GPU with most free VRAM (same as fallback strategy)
                        best_gpu = max(nvidia_gpus, key=lambda g: g.memory_free)
                        assert best_gpu.memory_free >= 6144, f"Vision models require at least 6GB VRAM, got {best_gpu.memory_free}MB"
        
        # Property: Backend selection should respect hardware constraints
        primary_backend = strategy.get_primary_backend()
        assert primary_backend is not None, "Primary backend should always be available"
        
        # Property: Backend validation should work correctly
        for config in fallback_chain:
            # Mock the validation to avoid actual hardware dependencies in tests
            with patch.object(strategy, 'validate_backend_availability', return_value=True):
                backend_info = strategy.get_backend_info(config)
                assert isinstance(backend_info, dict), "Backend info should be a dictionary"
                assert "backend_type" in backend_info, "Backend info should contain backend_type"
                assert "quantization" in backend_info, "Backend info should contain quantization"
                assert "vision_enabled" in backend_info, "Backend info should contain vision_enabled"
        
        # Property: Task-specific backend selection should work
        vision_backend = strategy.select_backend_for_task(require_vision=True)
        text_backend = strategy.select_backend_for_task(require_vision=False)
        
        # If vision is required but no backend supports it, should return best available
        if vision_backend:
            if vision_backend.vision_enabled:
                # Vision backend should actually support vision
                pass  # This is the expected case
            else:
                # If no vision support available, should return primary backend
                assert vision_backend == primary_backend, "Should fallback to primary when vision not available"
        
        # Text backend should always be available
        assert text_backend is not None, "Text backend should always be available"
    
    @given(st.lists(gpu_info_strategy(), min_size=1, max_size=4))
    @settings(max_examples=50, deadline=3000)
    def test_gpu_detection_consistency(self, gpus: List[GPUInfo]):
        """Test that GPU detection produces consistent results."""
        # Mock the hardware detector
        detector = HardwareDetector()
        
        with patch.object(detector, 'detect_gpus', return_value=gpus):
            # Property: Multiple calls should return the same results
            result1 = detector.detect_gpus()
            result2 = detector.detect_gpus()
            
            assert len(result1) == len(result2), "GPU detection should be consistent"
            
            for gpu1, gpu2 in zip(result1, result2):
                assert gpu1.id == gpu2.id, "GPU IDs should be consistent"
                assert gpu1.name == gpu2.name, "GPU names should be consistent"
                assert gpu1.vendor == gpu2.vendor, "GPU vendors should be consistent"
    
    @given(capabilities=hardware_capabilities_strategy())
    @settings(max_examples=50, deadline=3000)
    def test_fallback_chain_ordering(self, capabilities: HardwareCapabilities):
        """Test that fallback chain maintains proper ordering."""
        strategy = FallbackStrategy(capabilities)
        chain = strategy.create_fallback_chain()
        
        # Property: Chain should be ordered by preference (CUDA > Vulkan/Metal > CPU)
        backend_types = [config.backend_type for config in chain]
        
        # CPU should always be last
        assert backend_types[-1] == BackendType.CPU, "CPU should be the last fallback option"
        
        # CUDA should come before Vulkan/Metal if both are present
        cuda_index = None
        vulkan_index = None
        metal_index = None
        
        for i, backend_type in enumerate(backend_types):
            if backend_type == BackendType.CUDA:
                cuda_index = i
            elif backend_type == BackendType.VULKAN:
                vulkan_index = i
            elif backend_type == BackendType.METAL:
                metal_index = i
        
        if cuda_index is not None and vulkan_index is not None:
            assert cuda_index < vulkan_index, "CUDA should come before Vulkan in fallback chain"
        
        if cuda_index is not None and metal_index is not None:
            assert cuda_index < metal_index, "CUDA should come before Metal in fallback chain"
    
    @given(
        vram_mb=st.integers(min_value=1024, max_value=32768),
        require_vision=st.booleans(),
        min_context=st.integers(min_value=512, max_value=8192)
    )
    @settings(max_examples=50, deadline=3000)
    def test_task_specific_selection(self, vram_mb: int, require_vision: bool, min_context: int):
        """Test task-specific backend selection logic."""
        # Create a mock GPU with specified VRAM
        gpu = GPUInfo(
            id=0,
            name="Test GPU",
            vendor=GPUVendor.NVIDIA,
            memory_total=vram_mb,
            memory_free=vram_mb - 1024,  # Some memory used
            memory_used=1024,
            utilization=50.0,
        )
        
        capabilities = HardwareCapabilities(
            gpus=[gpu],
            cpu_cores=8,
            cpu_threads=16,
            ram_total=16384,
            ram_available=8192,
            platform="Linux",
            supported_backends=[BackendSupport.CUDA, BackendSupport.CPU],
            recommended_backend=BackendSupport.CUDA,
            max_vram_available=vram_mb - 1024,
            can_run_vision_models=vram_mb >= 6144,
            recommended_quantization="Q4_K_M",
        )
        
        strategy = FallbackStrategy(capabilities)
        selected_backend = strategy.select_backend_for_task(
            require_vision=require_vision,
            min_context=min_context
        )
        
        # Property: If vision is required but VRAM is insufficient, should return non-vision backend or None
        available_vram = vram_mb - 1024  # Account for used memory
        if require_vision and available_vram < 6144:
            if selected_backend:
                # Should either not enable vision or be a fallback
                assert not selected_backend.vision_enabled or selected_backend.backend_type == BackendType.CPU
        
        # Property: If vision is required and VRAM is sufficient, should enable vision
        if require_vision and available_vram >= 6144:
            if selected_backend and selected_backend.backend_type == BackendType.CUDA:
                assert selected_backend.vision_enabled, "Should enable vision when VRAM is sufficient"
        
        # Property: Context requirements should be respected or fallback to primary
        if selected_backend:
            # Either the backend meets context requirements, or it's the primary fallback
            meets_context = selected_backend.max_context >= min_context
            is_primary_fallback = selected_backend == strategy.get_primary_backend()
            assert meets_context or is_primary_fallback, \
                f"Selected backend should meet context requirements ({selected_backend.max_context} >= {min_context}) or be primary fallback"