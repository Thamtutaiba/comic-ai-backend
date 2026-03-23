"""CUDA backend initialization with comprehensive error handling."""

import logging
import os
import subprocess
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CUDAStatus:
    """CUDA availability and status information."""
    available: bool
    version: Optional[str] = None
    device_count: int = 0
    driver_version: Optional[str] = None
    runtime_version: Optional[str] = None
    error_message: Optional[str] = None
    devices: list = None


class CUDAInitializer:
    """Handles CUDA backend initialization with comprehensive error handling."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self._cuda_status: Optional[CUDAStatus] = None
        
    def initialize_cuda(self) -> CUDAStatus:
        """Initialize CUDA backend with comprehensive error handling."""
        if self._cuda_status is not None:
            return self._cuda_status
            
        self.logger.info("Initializing CUDA backend...")
        
        # Step 1: Check if CUDA is available at system level
        system_cuda = self._check_system_cuda()
        if not system_cuda.available:
            self._cuda_status = system_cuda
            return system_cuda
            
        # Step 2: Check PyTorch CUDA support
        torch_cuda = self._check_torch_cuda()
        if not torch_cuda.available:
            self._cuda_status = torch_cuda
            return torch_cuda
            
        # Step 3: Initialize CUDA context and validate devices
        device_status = self._initialize_cuda_context()
        
        # Combine information
        self._cuda_status = CUDAStatus(
            available=device_status.available,
            version=torch_cuda.version or system_cuda.version,
            device_count=device_status.device_count,
            driver_version=system_cuda.driver_version,
            runtime_version=torch_cuda.runtime_version,
            error_message=device_status.error_message,
            devices=device_status.devices,
        )
        
        if self._cuda_status.available:
            self.logger.info(f"CUDA initialized successfully: {self._cuda_status.device_count} device(s)")
        else:
            self.logger.error(f"CUDA initialization failed: {self._cuda_status.error_message}")
            
        return self._cuda_status
    
    def _check_system_cuda(self) -> CUDAStatus:
        """Check CUDA availability at system level."""
        try:
            # Check nvidia-smi
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                driver_version = result.stdout.strip().split('\n')[0]
                
                # Check CUDA version
                cuda_version = None
                try:
                    nvcc_result = subprocess.run(
                        ["nvcc", "--version"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    
                    if nvcc_result.returncode == 0:
                        # Parse CUDA version from nvcc output
                        for line in nvcc_result.stdout.split('\n'):
                            if 'release' in line.lower():
                                parts = line.split()
                                for i, part in enumerate(parts):
                                    if part.lower() == 'release':
                                        if i + 1 < len(parts):
                                            cuda_version = parts[i + 1].rstrip(',')
                                            break
                                break
                                
                except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError):
                    self.logger.debug("nvcc not found, CUDA version unknown")
                
                return CUDAStatus(
                    available=True,
                    version=cuda_version,
                    driver_version=driver_version,
                )
            else:
                return CUDAStatus(
                    available=False,
                    error_message="nvidia-smi command failed - NVIDIA drivers not installed or not working"
                )
                
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            return CUDAStatus(
                available=False,
                error_message="nvidia-smi command failed or timed out"
            )
        except FileNotFoundError:
            return CUDAStatus(
                available=False,
                error_message="nvidia-smi not found - NVIDIA drivers not installed"
            )
        except Exception as e:
            return CUDAStatus(
                available=False,
                error_message=f"System CUDA check failed: {str(e)}"
            )
    
    def _check_torch_cuda(self) -> CUDAStatus:
        """Check PyTorch CUDA support."""
        try:
            import torch
            
            if not torch.cuda.is_available():
                return CUDAStatus(
                    available=False,
                    error_message="PyTorch was not compiled with CUDA support"
                )
            
            device_count = torch.cuda.device_count()
            if device_count == 0:
                return CUDAStatus(
                    available=False,
                    error_message="No CUDA devices found by PyTorch"
                )
            
            return CUDAStatus(
                available=True,
                version=torch.version.cuda,
                device_count=device_count,
                runtime_version=torch.version.cuda,
            )
            
        except ImportError:
            return CUDAStatus(
                available=False,
                error_message="PyTorch not installed"
            )
        except Exception as e:
            return CUDAStatus(
                available=False,
                error_message=f"PyTorch CUDA check failed: {str(e)}"
            )
    
    def _initialize_cuda_context(self) -> CUDAStatus:
        """Initialize CUDA context and validate devices."""
        try:
            import torch
            
            devices = []
            device_count = torch.cuda.device_count()
            
            for i in range(device_count):
                try:
                    # Try to create a tensor on the device to validate it works
                    with torch.cuda.device(i):
                        # Get device properties
                        props = torch.cuda.get_device_properties(i)
                        
                        # Test basic operations
                        test_tensor = torch.zeros(10, device=f'cuda:{i}')
                        test_result = test_tensor.sum().item()
                        
                        # Get memory info
                        memory_allocated = torch.cuda.memory_allocated(i)
                        memory_reserved = torch.cuda.memory_reserved(i)
                        
                        device_info = {
                            "id": i,
                            "name": props.name,
                            "compute_capability": f"{props.major}.{props.minor}",
                            "total_memory": props.total_memory,
                            "memory_allocated": memory_allocated,
                            "memory_reserved": memory_reserved,
                            "multiprocessor_count": props.multi_processor_count,
                            "working": True,
                        }
                        
                        devices.append(device_info)
                        self.logger.info(f"CUDA device {i} ({props.name}) initialized successfully")
                        
                except Exception as e:
                    self.logger.warning(f"CUDA device {i} failed initialization: {e}")
                    devices.append({
                        "id": i,
                        "name": f"Device {i}",
                        "working": False,
                        "error": str(e),
                    })
            
            working_devices = [d for d in devices if d.get("working", False)]
            
            if not working_devices:
                return CUDAStatus(
                    available=False,
                    device_count=device_count,
                    devices=devices,
                    error_message="No CUDA devices are working properly"
                )
            
            return CUDAStatus(
                available=True,
                device_count=len(working_devices),
                devices=devices,
            )
            
        except Exception as e:
            return CUDAStatus(
                available=False,
                error_message=f"CUDA context initialization failed: {str(e)}"
            )
    
    def get_cuda_status(self) -> Optional[CUDAStatus]:
        """Get current CUDA status (cached)."""
        return self._cuda_status
    
    def refresh_cuda_status(self) -> CUDAStatus:
        """Refresh CUDA status (re-initialize)."""
        self._cuda_status = None
        return self.initialize_cuda()
    
    def validate_cuda_device(self, device_id: int) -> Tuple[bool, Optional[str]]:
        """Validate that a specific CUDA device is working."""
        status = self.get_cuda_status()
        if not status or not status.available:
            return False, "CUDA not available"
            
        if not status.devices:
            return False, "No device information available"
            
        device_info = next((d for d in status.devices if d["id"] == device_id), None)
        if not device_info:
            return False, f"Device {device_id} not found"
            
        if not device_info.get("working", False):
            error = device_info.get("error", "Unknown error")
            return False, f"Device {device_id} not working: {error}"
            
        return True, None
    
    def get_recommended_device(self) -> Optional[int]:
        """Get the recommended CUDA device (most free memory)."""
        status = self.get_cuda_status()
        if not status or not status.available or not status.devices:
            return None
            
        working_devices = [d for d in status.devices if d.get("working", False)]
        if not working_devices:
            return None
            
        # Select device with most total memory (simple heuristic)
        best_device = max(working_devices, key=lambda d: d.get("total_memory", 0))
        return best_device["id"]
    
    def cleanup_cuda(self) -> None:
        """Cleanup CUDA resources."""
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.synchronize()
                self.logger.info("CUDA cleanup completed")
        except Exception as e:
            self.logger.warning(f"CUDA cleanup failed: {e}")
            
    def get_memory_info(self, device_id: Optional[int] = None) -> Dict[str, Any]:
        """Get memory information for a CUDA device."""
        try:
            import torch
            
            if device_id is None:
                device_id = torch.cuda.current_device()
                
            if not torch.cuda.is_available() or device_id >= torch.cuda.device_count():
                return {"error": "Device not available"}
                
            memory_allocated = torch.cuda.memory_allocated(device_id)
            memory_reserved = torch.cuda.memory_reserved(device_id)
            memory_total = torch.cuda.get_device_properties(device_id).total_memory
            
            return {
                "device_id": device_id,
                "memory_allocated": memory_allocated,
                "memory_reserved": memory_reserved,
                "memory_total": memory_total,
                "memory_free": memory_total - memory_reserved,
                "memory_allocated_mb": memory_allocated // (1024 * 1024),
                "memory_reserved_mb": memory_reserved // (1024 * 1024),
                "memory_total_mb": memory_total // (1024 * 1024),
                "memory_free_mb": (memory_total - memory_reserved) // (1024 * 1024),
            }
            
        except Exception as e:
            return {"error": f"Failed to get memory info: {str(e)}"}