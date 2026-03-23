"""GPU and hardware detection module."""

import logging
import platform
import subprocess
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Dict, Any

import psutil

logger = logging.getLogger(__name__)


class GPUVendor(Enum):
    """GPU vendor types."""
    NVIDIA = "nvidia"
    AMD = "amd"
    INTEL = "intel"
    UNKNOWN = "unknown"


class BackendSupport(Enum):
    """Supported AI backends."""
    CUDA = "cuda"
    VULKAN = "vulkan"
    METAL = "metal"
    CPU = "cpu"


@dataclass
class GPUInfo:
    """GPU information structure."""
    id: int
    name: str
    vendor: GPUVendor
    memory_total: int  # MB
    memory_free: int   # MB
    memory_used: int   # MB
    utilization: float  # Percentage
    temperature: Optional[float] = None
    driver_version: Optional[str] = None
    cuda_version: Optional[str] = None
    compute_capability: Optional[str] = None


@dataclass
class HardwareCapabilities:
    """System hardware capabilities."""
    gpus: List[GPUInfo]
    cpu_cores: int
    cpu_threads: int
    ram_total: int  # MB
    ram_available: int  # MB
    platform: str
    supported_backends: List[BackendSupport]
    recommended_backend: BackendSupport
    max_vram_available: int  # MB
    can_run_vision_models: bool
    recommended_quantization: str


class HardwareDetector:
    """Hardware detection and capability assessment."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self._gpu_cache: Optional[List[GPUInfo]] = None
        self._gpu_cache_time: Optional[float] = None
        self._cache_duration = 60.0  # Cache for 60 seconds
        
    def detect_gpus(self, force_refresh: bool = False) -> List[GPUInfo]:
        """Detect available GPUs with detailed information."""
        import time
        
        current_time = time.time()
        
        # Check if cache is valid
        if (self._gpu_cache is not None and 
            self._gpu_cache_time is not None and 
            not force_refresh and
            current_time - self._gpu_cache_time < self._cache_duration):
            return self._gpu_cache
            
        gpus = []
        
        # Try NVIDIA GPUs first
        nvidia_gpus = self._detect_nvidia_gpus()
        gpus.extend(nvidia_gpus)
        
        # Try AMD GPUs
        amd_gpus = self._detect_amd_gpus()
        gpus.extend(amd_gpus)
        
        # Try Intel GPUs
        intel_gpus = self._detect_intel_gpus()
        gpus.extend(intel_gpus)
        
        self._gpu_cache = gpus
        self._gpu_cache_time = current_time
        self.logger.info(f"Detected {len(gpus)} GPU(s)")
        
        return gpus
    
    def _detect_nvidia_gpus(self) -> List[GPUInfo]:
        """Detect NVIDIA GPUs using multiple methods."""
        gpus = []
        
        # Try GPUtil first (most reliable for NVIDIA)
        try:
            import GPUtil
            nvidia_gpus = GPUtil.getGPUs()
            
            for i, gpu in enumerate(nvidia_gpus):
                gpu_info = GPUInfo(
                    id=i,
                    name=gpu.name,
                    vendor=GPUVendor.NVIDIA,
                    memory_total=int(gpu.memoryTotal),
                    memory_free=int(gpu.memoryFree),
                    memory_used=int(gpu.memoryUsed),
                    utilization=gpu.load * 100,
                    temperature=gpu.temperature,
                    driver_version=gpu.driver,
                )
                
                # Try to get CUDA version and compute capability
                cuda_info = self._get_cuda_info(i)
                if cuda_info:
                    gpu_info.cuda_version = cuda_info.get("cuda_version")
                    gpu_info.compute_capability = cuda_info.get("compute_capability")
                
                gpus.append(gpu_info)
                self.logger.info(f"Found NVIDIA GPU: {gpu.name} ({gpu.memoryTotal}MB)")
                
        except ImportError:
            self.logger.warning("GPUtil not available, trying nvidia-ml-py")
        except Exception as e:
            self.logger.warning(f"GPUtil detection failed: {e}")
        
        # Fallback to nvidia-smi if GPUtil failed
        if not gpus:
            gpus.extend(self._detect_nvidia_smi())
            
        return gpus
    
    def _detect_nvidia_smi(self) -> List[GPUInfo]:
        """Detect NVIDIA GPUs using nvidia-smi command."""
        gpus = []
        
        try:
            # Query GPU information using nvidia-smi
            cmd = [
                "nvidia-smi",
                "--query-gpu=index,name,memory.total,memory.free,memory.used,utilization.gpu,temperature.gpu,driver_version",
                "--format=csv,noheader,nounits"
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                
                for line in lines:
                    if line.strip():
                        parts = [p.strip() for p in line.split(',')]
                        if len(parts) >= 8:
                            try:
                                gpu_info = GPUInfo(
                                    id=int(parts[0]),
                                    name=parts[1],
                                    vendor=GPUVendor.NVIDIA,
                                    memory_total=int(parts[2]),
                                    memory_free=int(parts[3]),
                                    memory_used=int(parts[4]),
                                    utilization=float(parts[5]),
                                    temperature=float(parts[6]) if parts[6] != '[Not Supported]' else None,
                                    driver_version=parts[7],
                                )
                                
                                gpus.append(gpu_info)
                                self.logger.info(f"Found NVIDIA GPU via nvidia-smi: {parts[1]} ({parts[2]}MB)")
                                
                            except (ValueError, IndexError) as e:
                                self.logger.warning(f"Failed to parse nvidia-smi output: {e}")
                                
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError) as e:
            self.logger.debug(f"nvidia-smi not available or failed: {e}")
            
        return gpus
    
    def _get_cuda_info(self, gpu_id: int) -> Optional[Dict[str, str]]:
        """Get CUDA version and compute capability for a GPU."""
        try:
            import torch
            if torch.cuda.is_available() and gpu_id < torch.cuda.device_count():
                device = torch.cuda.device(gpu_id)
                with torch.cuda.device(device):
                    capability = torch.cuda.get_device_capability(gpu_id)
                    return {
                        "cuda_version": torch.version.cuda,
                        "compute_capability": f"{capability[0]}.{capability[1]}"
                    }
        except Exception as e:
            self.logger.debug(f"Failed to get CUDA info for GPU {gpu_id}: {e}")
            
        return None
    
    def _detect_amd_gpus(self) -> List[GPUInfo]:
        """Detect AMD GPUs (basic detection)."""
        gpus = []
        
        # AMD GPU detection is more complex and platform-dependent
        # For now, we'll do basic detection via system info
        try:
            if platform.system() == "Linux":
                # Try to read from /sys/class/drm
                import glob
                import os
                
                card_paths = glob.glob("/sys/class/drm/card*/device/vendor")
                for i, vendor_path in enumerate(card_paths):
                    try:
                        with open(vendor_path, 'r') as f:
                            vendor_id = f.read().strip()
                            
                        if vendor_id == "0x1002":  # AMD vendor ID
                            # Try to get device name
                            device_path = vendor_path.replace("vendor", "device")
                            with open(device_path, 'r') as f:
                                device_id = f.read().strip()
                            
                            gpu_info = GPUInfo(
                                id=len(gpus),
                                name=f"AMD GPU (Device {device_id})",
                                vendor=GPUVendor.AMD,
                                memory_total=0,  # Unknown
                                memory_free=0,   # Unknown
                                memory_used=0,   # Unknown
                                utilization=0.0, # Unknown
                            )
                            
                            gpus.append(gpu_info)
                            self.logger.info(f"Found AMD GPU: {gpu_info.name}")
                            
                    except Exception as e:
                        self.logger.debug(f"Failed to read AMD GPU info: {e}")
                        
        except Exception as e:
            self.logger.debug(f"AMD GPU detection failed: {e}")
            
        return gpus
    
    def _detect_intel_gpus(self) -> List[GPUInfo]:
        """Detect Intel GPUs (basic detection)."""
        gpus = []
        
        # Intel GPU detection - very basic for now
        try:
            if platform.system() == "Windows":
                # On Windows, Intel GPUs might be detectable via WMI
                pass
            elif platform.system() == "Linux":
                # On Linux, check for Intel graphics
                import glob
                
                card_paths = glob.glob("/sys/class/drm/card*/device/vendor")
                for vendor_path in card_paths:
                    try:
                        with open(vendor_path, 'r') as f:
                            vendor_id = f.read().strip()
                            
                        if vendor_id == "0x8086":  # Intel vendor ID
                            gpu_info = GPUInfo(
                                id=len(gpus),
                                name="Intel Integrated Graphics",
                                vendor=GPUVendor.INTEL,
                                memory_total=0,  # Shared with system RAM
                                memory_free=0,
                                memory_used=0,
                                utilization=0.0,
                            )
                            
                            gpus.append(gpu_info)
                            self.logger.info(f"Found Intel GPU: {gpu_info.name}")
                            
                    except Exception as e:
                        self.logger.debug(f"Failed to read Intel GPU info: {e}")
                        
        except Exception as e:
            self.logger.debug(f"Intel GPU detection failed: {e}")
            
        return gpus
    
    def get_system_info(self) -> Dict[str, Any]:
        """Get general system information."""
        try:
            memory = psutil.virtual_memory()
            
            return {
                "platform": platform.system(),
                "platform_version": platform.version(),
                "architecture": platform.architecture()[0],
                "processor": platform.processor(),
                "cpu_cores": psutil.cpu_count(logical=False),
                "cpu_threads": psutil.cpu_count(logical=True),
                "ram_total": int(memory.total / (1024 * 1024)),  # MB
                "ram_available": int(memory.available / (1024 * 1024)),  # MB
                "ram_percent": memory.percent,
            }
        except Exception as e:
            self.logger.error(f"Failed to get system info: {e}")
            return {}
    
    def assess_capabilities(self) -> HardwareCapabilities:
        """Assess overall hardware capabilities and make recommendations."""
        gpus = self.detect_gpus()
        system_info = self.get_system_info()
        
        # Determine supported backends
        supported_backends = [BackendSupport.CPU]  # CPU always supported
        
        # Check for CUDA support
        cuda_available = False
        max_vram = 0
        
        for gpu in gpus:
            if gpu.vendor == GPUVendor.NVIDIA and gpu.memory_total > 0:
                max_vram = max(max_vram, gpu.memory_free)
                try:
                    import torch
                    if torch.cuda.is_available():
                        supported_backends.append(BackendSupport.CUDA)
                        cuda_available = True
                        break
                except ImportError:
                    pass
        
        # Check for Vulkan support (basic check)
        if platform.system() in ["Windows", "Linux"]:
            supported_backends.append(BackendSupport.VULKAN)
        
        # Check for Metal support (macOS)
        if platform.system() == "Darwin":
            supported_backends.append(BackendSupport.METAL)
        
        # Determine recommended backend
        if cuda_available and max_vram >= 2048:  # At least 2GB VRAM
            recommended_backend = BackendSupport.CUDA
        elif BackendSupport.VULKAN in supported_backends:
            recommended_backend = BackendSupport.VULKAN
        elif BackendSupport.METAL in supported_backends:
            recommended_backend = BackendSupport.METAL
        else:
            recommended_backend = BackendSupport.CPU
        
        # Determine if vision models can run and recommended quantization
        can_run_vision = False
        recommended_quantization = "Q4_K_M"  # Most conservative
        
        if max_vram >= 16384:  # 16GB+
            can_run_vision = True
            recommended_quantization = "Q8_0"  # High quality
        elif max_vram >= 8192:  # 8-12GB
            can_run_vision = True
            recommended_quantization = "Q5_K_M"  # Moderate quality
        elif max_vram >= 6144:  # 6GB+
            can_run_vision = True
            recommended_quantization = "Q4_K_M"  # Lower quality but functional
        elif max_vram >= 4096:  # 4GB+
            can_run_vision = False  # Text-only
            recommended_quantization = "Q4_K_M"
        else:
            can_run_vision = False
            recommended_quantization = "Q4_K_M"
        
        return HardwareCapabilities(
            gpus=gpus,
            cpu_cores=system_info.get("cpu_cores", 1),
            cpu_threads=system_info.get("cpu_threads", 1),
            ram_total=system_info.get("ram_total", 0),
            ram_available=system_info.get("ram_available", 0),
            platform=system_info.get("platform", "Unknown"),
            supported_backends=supported_backends,
            recommended_backend=recommended_backend,
            max_vram_available=max_vram,
            can_run_vision_models=can_run_vision,
            recommended_quantization=recommended_quantization,
        )


# Global detector instance
_detector: Optional[HardwareDetector] = None


def get_hardware_detector() -> HardwareDetector:
    """Get global hardware detector instance."""
    global _detector
    if _detector is None:
        _detector = HardwareDetector()
    return _detector


def detect_hardware_capabilities() -> HardwareCapabilities:
    """Detect hardware capabilities using the global detector."""
    detector = get_hardware_detector()
    return detector.assess_capabilities()