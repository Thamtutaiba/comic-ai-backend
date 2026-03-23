"""mDNS service discovery and advertisement for PC Backend."""

import asyncio
import socket
import threading
from typing import Dict, Optional

try:
    from zeroconf import ServiceInfo, Zeroconf
    from zeroconf.asyncio import AsyncServiceInfo, AsyncZeroconf
    ZEROCONF_AVAILABLE = True
except ImportError:
    ZEROCONF_AVAILABLE = False

from app.config import get_settings
from app.logging_config import get_logger

logger = get_logger(__name__)


class ServiceDiscoveryManager:
    """Manages mDNS service advertisement for PC Backend discovery."""
    
    def __init__(self):
        self.zeroconf: Optional[AsyncZeroconf] = None
        self.service_info: Optional[AsyncServiceInfo] = None
        self.is_running = False
        self._lock = threading.Lock()
        
    async def start_advertisement(self) -> bool:
        """Start advertising the PC Backend service via mDNS."""
        if not ZEROCONF_AVAILABLE:
            logger.warning("Zeroconf not available - mDNS service advertisement disabled")
            return False
            
        with self._lock:
            if self.is_running:
                logger.warning("Service advertisement already running")
                return True
                
            try:
                settings = get_settings()
                
                # Get local IP addresses
                local_ips = self._get_local_ip_addresses()
                if not local_ips:
                    logger.error("No local IP addresses found for service advertisement")
                    return False
                
                # Get system capabilities
                capabilities = await self._get_system_capabilities()
                
                # Create service info
                service_type = "_pc-ai-backend._tcp.local."
                service_name = f"{settings.service_name}.{service_type}"
                
                # Convert capabilities to TXT record
                txt_record = self._create_txt_record(capabilities)
                
                # Create service info
                self.service_info = AsyncServiceInfo(
                    service_type,
                    service_name,
                    addresses=[socket.inet_aton(ip) for ip in local_ips],
                    port=settings.port,
                    properties=txt_record,
                    server=f"{settings.service_name}.local."
                )
                
                # Start Zeroconf
                self.zeroconf = AsyncZeroconf()
                await self.zeroconf.async_register_service(self.service_info)
                
                self.is_running = True
                logger.info(f"mDNS service advertisement started: {service_name} on port {settings.port}")
                logger.info(f"Advertising on IPs: {local_ips}")
                logger.info(f"Service capabilities: {capabilities}")
                
                return True
                
            except Exception as e:
                logger.error(f"Failed to start service advertisement: {e}")
                await self._cleanup()
                return False
    
    async def stop_advertisement(self) -> None:
        """Stop advertising the PC Backend service."""
        with self._lock:
            if not self.is_running:
                return
                
            await self._cleanup()
            logger.info("mDNS service advertisement stopped")
    
    async def update_capabilities(self, capabilities: Dict[str, any]) -> bool:
        """Update service capabilities in the advertisement."""
        if not self.is_running or not self.service_info:
            logger.warning("Service not running - cannot update capabilities")
            return False
            
        try:
            # Update TXT record
            txt_record = self._create_txt_record(capabilities)
            
            # Unregister old service
            if self.zeroconf and self.service_info:
                await self.zeroconf.async_unregister_service(self.service_info)
            
            # Create new service info with updated properties
            from zeroconf import ServiceInfo
            self.service_info = ServiceInfo(
                self.service_info.type,
                self.service_info.name,
                addresses=self.service_info.addresses,
                port=self.service_info.port,
                properties=txt_record,
                server=self.service_info.server
            )
            
            # Re-register with updated info
            if self.zeroconf:
                await self.zeroconf.async_register_service(self.service_info)
                
            logger.info(f"Service capabilities updated: {capabilities}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update service capabilities: {e}")
            return False
    
    def _get_local_ip_addresses(self) -> list[str]:
        """Get local IP addresses for service advertisement."""
        local_ips = []
        
        try:
            # Get all network interfaces
            import netifaces
            
            for interface in netifaces.interfaces():
                try:
                    addresses = netifaces.ifaddresses(interface)
                    
                    # Get IPv4 addresses
                    if netifaces.AF_INET in addresses:
                        for addr_info in addresses[netifaces.AF_INET]:
                            ip = addr_info.get('addr')
                            if ip and not ip.startswith('127.') and not ip.startswith('169.254.'):
                                local_ips.append(ip)
                                
                except Exception as e:
                    logger.debug(f"Error getting addresses for interface {interface}: {e}")
                    continue
                    
        except ImportError:
            # Fallback method without netifaces
            logger.warning("netifaces not available, using fallback IP detection")
            try:
                # Connect to a remote address to determine local IP
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.connect(("8.8.8.8", 80))
                    local_ip = s.getsockname()[0]
                    if local_ip and not local_ip.startswith('127.'):
                        local_ips.append(local_ip)
            except Exception as e:
                logger.error(f"Failed to determine local IP: {e}")
        
        # Remove duplicates and sort
        local_ips = sorted(list(set(local_ips)))
        
        if not local_ips:
            logger.warning("No suitable local IP addresses found")
            
        return local_ips
    
    async def _get_system_capabilities(self) -> Dict[str, any]:
        """Get current system capabilities for advertisement."""
        capabilities = {
            'version': '0.1.0',
            'api_version': 'v1',
            'hasGPU': False,
            'modelLoaded': False,
            'maxConcurrentJobs': 1,
            'supportedFormats': 'jpg,png,webp,jpeg',
            'features': 'chat,analysis,batch_processing',
        }
        
        try:
            # Try to get AI system status
            from app.ai.job_processor import get_ai_job_processor
            
            ai_processor = get_ai_job_processor()
            if ai_processor and ai_processor.model_manager:
                model_manager = ai_processor.model_manager
                
                # Check GPU availability
                capabilities['hasGPU'] = model_manager.has_gpu_support()
                
                # Check if model is loaded
                capabilities['modelLoaded'] = model_manager.is_model_loaded()
                
                # Get model info if available
                if capabilities['modelLoaded']:
                    model_info = model_manager.get_model_info()
                    if model_info:
                        capabilities['modelName'] = model_info.get('name', 'Unknown')
                        capabilities['modelType'] = model_info.get('type', 'llava')
                        capabilities['quantization'] = model_info.get('quantization', 'unknown')
                
                # Set max concurrent jobs based on GPU memory
                if capabilities['hasGPU']:
                    capabilities['maxConcurrentJobs'] = 2
                else:
                    capabilities['maxConcurrentJobs'] = 1
                    
        except Exception as e:
            logger.debug(f"Could not get AI system capabilities: {e}")
            
        return capabilities
    
    def _create_txt_record(self, capabilities: Dict[str, any]) -> Dict[bytes, bytes]:
        """Create TXT record from capabilities dictionary."""
        txt_record = {}
        
        for key, value in capabilities.items():
            # Convert to string and encode
            key_bytes = str(key).encode('utf-8')
            value_bytes = str(value).encode('utf-8')
            txt_record[key_bytes] = value_bytes
            
        return txt_record
    
    async def _cleanup(self) -> None:
        """Cleanup resources."""
        try:
            if self.zeroconf and self.service_info:
                await self.zeroconf.async_unregister_service(self.service_info)
                
            if self.zeroconf:
                await self.zeroconf.async_close()
                
        except Exception as e:
            logger.error(f"Error during service discovery cleanup: {e}")
        finally:
            self.zeroconf = None
            self.service_info = None
            self.is_running = False


# Global service discovery manager instance
_service_discovery_manager: Optional[ServiceDiscoveryManager] = None


def get_service_discovery_manager() -> ServiceDiscoveryManager:
    """Get the global service discovery manager instance."""
    global _service_discovery_manager
    if _service_discovery_manager is None:
        _service_discovery_manager = ServiceDiscoveryManager()
    return _service_discovery_manager


async def start_service_advertisement() -> bool:
    """Start mDNS service advertisement."""
    manager = get_service_discovery_manager()
    return await manager.start_advertisement()


async def stop_service_advertisement() -> None:
    """Stop mDNS service advertisement."""
    manager = get_service_discovery_manager()
    await manager.stop_advertisement()


async def update_service_capabilities(capabilities: Dict[str, any]) -> bool:
    """Update service capabilities in the advertisement."""
    manager = get_service_discovery_manager()
    return await manager.update_capabilities(capabilities)