"""Fallback strategy for AI backend selection."""

import logging
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Dict, Any

from .detection import HardwareCapabilities, BackendSupport, GPUVendor

logger = logging.getLogger(__name__)


class BackendType(Enum):
    """AI backend types in order of preference."""
    CUDA = "cuda"
    VULKAN = "vulkan" 
    METAL = "metal"
    CPU = "cpu"


@dataclass
class BackendConfig:
    """Configuration for a specific backend."""
    backend_type: BackendType
    device_id: Optional[int] = None
    quantization: str = "Q4_K_M"
    max_context: int = 2048
    vision_enabled: bool = False
    batch_size: int = 1
    threads: Optional[int] = None


class FallbackStrategy:
    """Manages backend fallback strategy based on hardware capabilities."""
    
    def __init__(self, capabilities: HardwareCapabilities):
        self.capabilities = capabilities
        self.logger = logging.getLogger(__name__)
        self._fallback_chain: List[BackendConfig] = []
        self._current_backend: Optional[BackendConfig] = None
        
    def create_fallback_chain(self) -> List[BackendConfig]:
        """Create ordered fallback chain based on hardware capabilities."""
        chain = []
        
        # Primary: CUDA (NVIDIA GPUs)
        if BackendSupport.CUDA in self.capabilities.supported_backends:
            cuda_config = self._create_cuda_config()
            if cuda_config:
                chain.append(cuda_config)
                
        # Secondary: Vulkan (if available)
        if BackendSupport.VULKAN in self.capabilities.supported_backends:
            vulkan_config = self._create_vulkan_config()
            if vulkan_config:
                chain.append(vulkan_config)
                
        # Secondary: Metal (macOS)
        if BackendSupport.METAL in self.capabilities.supported_backends:
            metal_config = self._create_metal_config()
            if metal_config:
                chain.append(metal_config)
                
        # Tertiary: CPU-only mode
        cpu_config = self._create_cpu_config()
        chain.append(cpu_config)
        
        self._fallback_chain = chain
        self.logger.info(f"Created fallback chain with {len(chain)} backends")
        
        return chain
    
    def _create_cuda_config(self) -> Optional[BackendConfig]:
        """Create CUDA backend configuration."""
        nvidia_gpus = [gpu for gpu in self.capabilities.gpus if gpu.vendor == GPUVendor.NVIDIA]
        
        if not nvidia_gpus:
            return None
            
        # Select GPU with most free VRAM
        best_gpu = max(nvidia_gpus, key=lambda g: g.memory_free)
        
        # VRAM-based decision table
        vram_mb = best_gpu.memory_free
        
        if vram_mb >= 16384:  # ≥ 16GB: LLaVA/CLIP stable operation
            config = BackendConfig(
                backend_type=BackendType.CUDA,
                device_id=best_gpu.id,
                quantization="Q8_0",
                max_context=4096,
                vision_enabled=True,
                batch_size=4,
            )
        elif vram_mb >= 8192:  # 8-12GB: LLaVA small + moderate context
            config = BackendConfig(
                backend_type=BackendType.CUDA,
                device_id=best_gpu.id,
                quantization="Q5_K_M",
                max_context=2048,
                vision_enabled=True,
                batch_size=2,
            )
        elif vram_mb >= 6144:  # 6GB+: Limited vision support
            config = BackendConfig(
                backend_type=BackendType.CUDA,
                device_id=best_gpu.id,
                quantization="Q4_K_M",
                max_context=1024,
                vision_enabled=True,
                batch_size=1,
            )
        elif vram_mb >= 3584:  # 3.5GB+: Text-only models (Q4) - lowered threshold for edge cases
            config = BackendConfig(
                backend_type=BackendType.CUDA,
                device_id=best_gpu.id,
                quantization="Q4_K_M",
                max_context=2048,
                vision_enabled=False,
                batch_size=1,
            )
        else:  # < 3.5GB: Not suitable for CUDA
            self.logger.warning(f"GPU has insufficient VRAM ({vram_mb}MB) for CUDA backend")
            return None
            
        self.logger.info(f"CUDA config: {best_gpu.name} ({vram_mb}MB) - {config.quantization}, vision={config.vision_enabled}")
        return config
    
    def _create_vulkan_config(self) -> Optional[BackendConfig]:
        """Create Vulkan backend configuration."""
        # Vulkan support is more experimental, use conservative settings
        config = BackendConfig(
            backend_type=BackendType.VULKAN,
            quantization="Q4_K_M",
            max_context=1024,
            vision_enabled=False,  # Disable vision for Vulkan initially
            batch_size=1,
        )
        
        self.logger.info("Vulkan config: Conservative settings, vision disabled")
        return config
    
    def _create_metal_config(self) -> Optional[BackendConfig]:
        """Create Metal backend configuration (macOS)."""
        # Metal support for Apple Silicon
        config = BackendConfig(
            backend_type=BackendType.METAL,
            quantization="Q4_K_M",
            max_context=2048,
            vision_enabled=True,  # Apple Silicon generally has good unified memory
            batch_size=1,
        )
        
        self.logger.info("Metal config: Apple Silicon optimized")
        return config
    
    def _create_cpu_config(self) -> BackendConfig:
        """Create CPU-only backend configuration."""
        # Use available CPU threads, but cap for stability
        max_threads = min(self.capabilities.cpu_threads, 8)
        
        config = BackendConfig(
            backend_type=BackendType.CPU,
            quantization="Q4_K_M",
            max_context=1024,
            vision_enabled=False,  # CPU vision processing too slow
            batch_size=1,
            threads=max_threads,
        )
        
        self.logger.info(f"CPU config: {max_threads} threads, vision disabled")
        return config
    
    def get_primary_backend(self) -> BackendConfig:
        """Get the primary (recommended) backend configuration."""
        if not self._fallback_chain:
            self.create_fallback_chain()
            
        return self._fallback_chain[0] if self._fallback_chain else self._create_cpu_config()
    
    def get_fallback_chain(self) -> List[BackendConfig]:
        """Get the complete fallback chain."""
        if not self._fallback_chain:
            self.create_fallback_chain()
            
        return self._fallback_chain.copy()
    
    def select_backend_for_task(self, require_vision: bool = False, min_context: int = 1024) -> Optional[BackendConfig]:
        """Select appropriate backend for a specific task."""
        chain = self.get_fallback_chain()
        
        for config in chain:
            # Check vision requirement
            if require_vision and not config.vision_enabled:
                continue
                
            # Check context requirement
            if config.max_context < min_context:
                continue
                
            self.logger.info(f"Selected {config.backend_type.value} backend for task (vision={require_vision}, context={min_context})")
            return config
            
        # If no backend meets requirements, return the best available
        if chain:
            self.logger.warning(f"No backend meets requirements, using primary: {chain[0].backend_type.value}")
            return chain[0]
            
        return None
    
    def validate_backend_availability(self, config: BackendConfig) -> bool:
        """Validate that a backend configuration is actually available."""
        try:
            if config.backend_type == BackendType.CUDA:
                import torch
                if not torch.cuda.is_available():
                    return False
                    
                if config.device_id is not None:
                    if config.device_id >= torch.cuda.device_count():
                        return False
                        
                    # Check if device has sufficient memory
                    device_props = torch.cuda.get_device_properties(config.device_id)
                    total_memory = device_props.total_memory / (1024 * 1024)  # MB
                    
                    # Rough estimate: need at least 2GB for basic operation
                    if total_memory < 2048:
                        return False
                        
            elif config.backend_type == BackendType.VULKAN:
                # Basic Vulkan availability check would go here
                # For now, assume available if in supported backends
                pass
                
            elif config.backend_type == BackendType.METAL:
                # Basic Metal availability check would go here
                # For now, assume available on macOS
                pass
                
            # CPU is always available
            return True
            
        except Exception as e:
            self.logger.warning(f"Backend validation failed for {config.backend_type.value}: {e}")
            return False
    
    def get_backend_info(self, config: BackendConfig) -> Dict[str, Any]:
        """Get detailed information about a backend configuration."""
        info = {
            "backend_type": config.backend_type.value,
            "quantization": config.quantization,
            "max_context": config.max_context,
            "vision_enabled": config.vision_enabled,
            "batch_size": config.batch_size,
            "available": self.validate_backend_availability(config),
        }
        
        if config.device_id is not None:
            info["device_id"] = config.device_id
            
            # Add GPU-specific info if available
            gpu_info = next((gpu for gpu in self.capabilities.gpus if gpu.id == config.device_id), None)
            if gpu_info:
                info.update({
                    "device_name": gpu_info.name,
                    "memory_total": gpu_info.memory_total,
                    "memory_free": gpu_info.memory_free,
                    "vendor": gpu_info.vendor.value,
                })
                
        if config.threads is not None:
            info["threads"] = config.threads
            
        return info


# Global hardware manager instance
_hardware_manager: Optional[FallbackStrategy] = None


def get_hardware_manager() -> Optional[FallbackStrategy]:
    """Get global hardware manager instance."""
    global _hardware_manager
    if _hardware_manager is None:
        try:
            from .detection import detect_hardware_capabilities
            capabilities = detect_hardware_capabilities()
            _hardware_manager = FallbackStrategy(capabilities)
        except Exception as e:
            logger.error(f"Failed to initialize hardware manager: {e}")
            return None
    return _hardware_manager


def initialize_hardware_manager() -> bool:
    """Initialize the global hardware manager."""
    global _hardware_manager
    try:
        from .detection import detect_hardware_capabilities
        capabilities = detect_hardware_capabilities()
        _hardware_manager = FallbackStrategy(capabilities)
        return True
    except Exception as e:
        logger.error(f"Failed to initialize hardware manager: {e}")
        return False