"""Memory monitoring and management module."""

import logging
import psutil
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
import threading
import time

logger = logging.getLogger(__name__)


@dataclass
class MemoryInfo:
    """System memory information."""
    total_mb: int
    available_mb: int
    used_mb: int
    used_percent: float
    free_mb: int


class MemoryMonitor:
    """Monitors system and GPU memory usage."""
    
    def __init__(self, update_interval: float = 5.0):
        self.logger = logging.getLogger(__name__)
        self.update_interval = update_interval
        
        # Memory tracking
        self._last_memory_info: Optional[MemoryInfo] = None
        self._last_update_time = 0.0
        self._memory_lock = threading.Lock()
        
        # GPU memory cache
        self._gpu_memory_cache: Dict[int, Dict[str, Any]] = {}
        self._gpu_cache_time: Dict[int, float] = {}
        
    def get_memory_info(self, force_update: bool = False) -> MemoryInfo:
        """Get current system memory information."""
        current_time = time.time()
        
        with self._memory_lock:
            # Use cached info if recent enough
            if (not force_update and 
                self._last_memory_info is not None and
                current_time - self._last_update_time < self.update_interval):
                return self._last_memory_info
                
            try:
                # Get system memory info
                memory = psutil.virtual_memory()
                
                memory_info = MemoryInfo(
                    total_mb=int(memory.total / (1024 * 1024)),
                    available_mb=int(memory.available / (1024 * 1024)),
                    used_mb=int(memory.used / (1024 * 1024)),
                    used_percent=memory.percent,
                    free_mb=int(memory.free / (1024 * 1024)),
                )
                
                self._last_memory_info = memory_info
                self._last_update_time = current_time
                
                return memory_info
                
            except Exception as e:
                self.logger.error(f"Failed to get memory info: {e}")
                
                # Return default info if failed
                return MemoryInfo(
                    total_mb=0,
                    available_mb=0,
                    used_mb=0,
                    used_percent=0.0,
                    free_mb=0,
                )
                
    def get_gpu_memory_info(self, device_id: Optional[int] = None, force_update: bool = False) -> Optional[Dict[str, Any]]:
        """Get GPU memory information."""
        if device_id is None:
            device_id = 0
            
        current_time = time.time()
        
        # Use cached info if recent enough
        if (not force_update and 
            device_id in self._gpu_memory_cache and
            device_id in self._gpu_cache_time and
            current_time - self._gpu_cache_time[device_id] < self.update_interval):
            return self._gpu_memory_cache[device_id]
            
        try:
            # Try PyTorch CUDA first
            gpu_info = self._get_torch_gpu_memory(device_id)
            if gpu_info:
                self._gpu_memory_cache[device_id] = gpu_info
                self._gpu_cache_time[device_id] = current_time
                return gpu_info
                
            # Try GPUtil as fallback
            gpu_info = self._get_gputil_memory(device_id)
            if gpu_info:
                self._gpu_memory_cache[device_id] = gpu_info
                self._gpu_cache_time[device_id] = current_time
                return gpu_info
                
            return None
            
        except Exception as e:
            self.logger.warning(f"Failed to get GPU memory info for device {device_id}: {e}")
            return None
            
    def _get_torch_gpu_memory(self, device_id: int) -> Optional[Dict[str, Any]]:
        """Get GPU memory info using PyTorch."""
        try:
            import torch
            
            if not torch.cuda.is_available():
                return None
                
            if device_id >= torch.cuda.device_count():
                return None
                
            # Get memory info
            memory_allocated = torch.cuda.memory_allocated(device_id)
            memory_reserved = torch.cuda.memory_reserved(device_id)
            
            # Get device properties for total memory
            props = torch.cuda.get_device_properties(device_id)
            memory_total = props.total_memory
            
            memory_free = memory_total - memory_reserved
            
            return {
                "device_id": device_id,
                "device_name": props.name,
                "memory_total": memory_total,
                "memory_allocated": memory_allocated,
                "memory_reserved": memory_reserved,
                "memory_free": memory_free,
                "memory_total_mb": memory_total // (1024 * 1024),
                "memory_allocated_mb": memory_allocated // (1024 * 1024),
                "memory_reserved_mb": memory_reserved // (1024 * 1024),
                "memory_free_mb": memory_free // (1024 * 1024),
                "memory_used_percent": (memory_reserved / memory_total) * 100,
                "source": "torch",
            }
            
        except ImportError:
            return None
        except Exception as e:
            self.logger.debug(f"PyTorch GPU memory check failed: {e}")
            return None
            
    def _get_gputil_memory(self, device_id: int) -> Optional[Dict[str, Any]]:
        """Get GPU memory info using GPUtil."""
        try:
            import GPUtil
            
            gpus = GPUtil.getGPUs()
            if device_id >= len(gpus):
                return None
                
            gpu = gpus[device_id]
            
            return {
                "device_id": device_id,
                "device_name": gpu.name,
                "memory_total": int(gpu.memoryTotal * 1024 * 1024),  # Convert MB to bytes
                "memory_used": int(gpu.memoryUsed * 1024 * 1024),
                "memory_free": int(gpu.memoryFree * 1024 * 1024),
                "memory_total_mb": int(gpu.memoryTotal),
                "memory_used_mb": int(gpu.memoryUsed),
                "memory_free_mb": int(gpu.memoryFree),
                "memory_used_percent": (gpu.memoryUsed / gpu.memoryTotal) * 100,
                "utilization_percent": gpu.load * 100,
                "temperature": gpu.temperature,
                "source": "gputil",
            }
            
        except ImportError:
            return None
        except Exception as e:
            self.logger.debug(f"GPUtil memory check failed: {e}")
            return None
            
    def check_memory_availability(self, required_mb: int, device_id: Optional[int] = None) -> Dict[str, Any]:
        """Check if sufficient memory is available."""
        result = {
            "sufficient": False,
            "required_mb": required_mb,
            "system_available_mb": 0,
            "gpu_available_mb": 0,
            "recommendation": "unknown",
        }
        
        try:
            # Check system memory
            system_memory = self.get_memory_info()
            result["system_available_mb"] = system_memory.available_mb
            
            # Check GPU memory if device specified
            if device_id is not None:
                gpu_memory = self.get_gpu_memory_info(device_id)
                if gpu_memory:
                    result["gpu_available_mb"] = gpu_memory.get("memory_free_mb", 0)
                    
                    # For GPU inference, check GPU memory
                    if gpu_memory.get("memory_free_mb", 0) >= required_mb:
                        result["sufficient"] = True
                        result["recommendation"] = "gpu"
                    elif system_memory.available_mb >= required_mb:
                        result["sufficient"] = True
                        result["recommendation"] = "cpu_fallback"
                    else:
                        result["recommendation"] = "insufficient_memory"
                else:
                    # No GPU info, check system memory
                    if system_memory.available_mb >= required_mb:
                        result["sufficient"] = True
                        result["recommendation"] = "cpu"
                    else:
                        result["recommendation"] = "insufficient_memory"
            else:
                # No GPU specified, check system memory
                if system_memory.available_mb >= required_mb:
                    result["sufficient"] = True
                    result["recommendation"] = "cpu"
                else:
                    result["recommendation"] = "insufficient_memory"
                    
            return result
            
        except Exception as e:
            self.logger.error(f"Memory availability check failed: {e}")
            result["error"] = str(e)
            return result
            
    def get_memory_pressure(self) -> Dict[str, Any]:
        """Get current memory pressure indicators."""
        try:
            system_memory = self.get_memory_info()
            
            # Calculate memory pressure levels
            if system_memory.used_percent < 60:
                pressure_level = "low"
            elif system_memory.used_percent < 80:
                pressure_level = "medium"
            elif system_memory.used_percent < 90:
                pressure_level = "high"
            else:
                pressure_level = "critical"
                
            return {
                "system_pressure_level": pressure_level,
                "system_used_percent": system_memory.used_percent,
                "system_available_mb": system_memory.available_mb,
                "recommendations": self._get_pressure_recommendations(pressure_level),
            }
            
        except Exception as e:
            self.logger.error(f"Memory pressure check failed: {e}")
            return {
                "system_pressure_level": "unknown",
                "error": str(e),
            }
            
    def _get_pressure_recommendations(self, pressure_level: str) -> List[str]:
        """Get recommendations based on memory pressure."""
        recommendations = []
        
        if pressure_level == "high":
            recommendations.extend([
                "Consider using smaller model quantization",
                "Reduce context length if possible",
                "Close unnecessary applications",
            ])
        elif pressure_level == "critical":
            recommendations.extend([
                "Use CPU-only mode to reduce memory usage",
                "Use Q4_K_M quantization for minimal memory footprint",
                "Reduce batch size to 1",
                "Close other applications immediately",
            ])
            
        return recommendations
        
    def cleanup_gpu_memory(self, device_id: Optional[int] = None) -> bool:
        """Attempt to clean up GPU memory."""
        try:
            import torch
            
            if not torch.cuda.is_available():
                return False
                
            if device_id is not None:
                if device_id >= torch.cuda.device_count():
                    return False
                    
                with torch.cuda.device(device_id):
                    torch.cuda.empty_cache()
                    torch.cuda.synchronize()
            else:
                torch.cuda.empty_cache()
                torch.cuda.synchronize()
                
            # Clear cache
            if device_id is not None:
                self._gpu_memory_cache.pop(device_id, None)
                self._gpu_cache_time.pop(device_id, None)
            else:
                self._gpu_memory_cache.clear()
                self._gpu_cache_time.clear()
                
            self.logger.info(f"GPU memory cleanup completed for device {device_id}")
            return True
            
        except ImportError:
            self.logger.debug("PyTorch not available for GPU memory cleanup")
            return False
        except Exception as e:
            self.logger.warning(f"GPU memory cleanup failed: {e}")
            return False
            
    def get_detailed_memory_report(self) -> Dict[str, Any]:
        """Get a detailed memory report for debugging."""
        report = {
            "timestamp": time.time(),
            "system_memory": {},
            "gpu_memory": {},
        }
        
        try:
            # System memory
            system_memory = self.get_memory_info(force_update=True)
            report["system_memory"] = {
                "total_mb": system_memory.total_mb,
                "available_mb": system_memory.available_mb,
                "used_mb": system_memory.used_mb,
                "used_percent": system_memory.used_percent,
                "free_mb": system_memory.free_mb,
            }
            
            # Add swap information
            try:
                swap = psutil.swap_memory()
                report["system_memory"]["swap"] = {
                    "total_mb": int(swap.total / (1024 * 1024)),
                    "used_mb": int(swap.used / (1024 * 1024)),
                    "free_mb": int(swap.free / (1024 * 1024)),
                    "used_percent": swap.percent,
                }
            except Exception:
                pass
                
            # GPU memory for all available devices
            try:
                import torch
                if torch.cuda.is_available():
                    for device_id in range(torch.cuda.device_count()):
                        gpu_info = self.get_gpu_memory_info(device_id, force_update=True)
                        if gpu_info:
                            report["gpu_memory"][f"device_{device_id}"] = gpu_info
            except ImportError:
                pass
                
            # Try GPUtil as fallback
            if not report["gpu_memory"]:
                try:
                    import GPUtil
                    gpus = GPUtil.getGPUs()
                    for i, gpu in enumerate(gpus):
                        report["gpu_memory"][f"device_{i}"] = {
                            "device_name": gpu.name,
                            "memory_total_mb": int(gpu.memoryTotal),
                            "memory_used_mb": int(gpu.memoryUsed),
                            "memory_free_mb": int(gpu.memoryFree),
                            "utilization_percent": gpu.load * 100,
                            "temperature": gpu.temperature,
                            "source": "gputil",
                        }
                except ImportError:
                    pass
                    
            return report
            
        except Exception as e:
            self.logger.error(f"Failed to generate memory report: {e}")
            report["error"] = str(e)
            return report