"""Hardware detection and management module."""

from .detection import HardwareDetector, GPUInfo, HardwareCapabilities
from .fallback import BackendType, FallbackStrategy

__all__ = [
    "HardwareDetector",
    "GPUInfo", 
    "HardwareCapabilities",
    "BackendType",
    "FallbackStrategy",
]