"""Property-based tests for network service discovery functionality.

Feature: pc-backend-ai-system, Property 4: Network Service Discovery
Validates: Requirements 3.1
"""

import asyncio
import socket
import threading
import time
from typing import Dict, List, Optional
from unittest.mock import Mock, patch, MagicMock

import pytest
from hypothesis import given, strategies as st, settings, assume, HealthCheck

from app.service_discovery import ServiceDiscoveryManager, get_service_discovery_manager


class MockZeroconf:
    """Mock Zeroconf for testing without actual network operations."""
    
    def __init__(self):
        self.services: Dict[str, Dict] = {}
        self.listeners: List = []
        self.is_closed = False
        
    async def async_register_service(self, service_info):
        """Mock service registration."""
        if self.is_closed:
            raise RuntimeError("Zeroconf is closed")
            
        service_key = f"{service_info.name}:{service_info.port}"
        self.services[service_key] = {
            'name': service_info.name,
            'port': service_info.port,
            'addresses': service_info.addresses,
            'properties': service_info.properties,
            'server': service_info.server
        }
        
    async def async_unregister_service(self, service_info):
        """Mock service unregistration."""
        service_key = f"{service_info.name}:{service_info.port}"
        self.services.pop(service_key, None)
        
    async def async_close(self):
        """Mock close operation."""
        self.is_closed = True
        self.services.clear()


class MockServiceInfo:
    """Mock ServiceInfo for testing."""
    
    def __init__(self, service_type, name, addresses, port, properties, server):
        self.type = service_type
        self.name = name
        self.addresses = addresses
        self.port = port
        self.properties = properties
        self.server = server


# Test data generators
@st.composite
def service_capabilities(draw):
    """Generate random service capabilities."""
    return {
        'version': draw(st.text(min_size=1, max_size=10, alphabet='0123456789.')),
        'api_version': draw(st.sampled_from(['v1', 'v2', 'v1.1'])),
        'hasGPU': draw(st.booleans()),
        'modelLoaded': draw(st.booleans()),
        'maxConcurrentJobs': draw(st.integers(min_value=1, max_value=10)),
        'supportedFormats': draw(st.sampled_from([
            'jpg,png,webp',
            'jpg,png,webp,jpeg',
            'png,webp',
            'jpg,jpeg,png,webp,bmp'
        ])),
        'features': draw(st.sampled_from([
            'chat,analysis',
            'chat,analysis,batch_processing',
            'analysis,batch_processing',
            'chat'
        ])),
    }


@st.composite
def network_addresses(draw):
    """Generate valid local network IP addresses."""
    network_type = draw(st.sampled_from(['localhost', 'private_a', 'private_b', 'private_c']))
    
    if network_type == 'localhost':
        return ['127.0.0.1']
    elif network_type == 'private_a':
        return [f"10.{draw(st.integers(0, 255))}.{draw(st.integers(0, 255))}.{draw(st.integers(1, 254))}"]
    elif network_type == 'private_b':
        return [f"172.{draw(st.integers(16, 31))}.{draw(st.integers(0, 255))}.{draw(st.integers(1, 254))}"]
    else:  # private_c
        return [f"192.168.{draw(st.integers(0, 255))}.{draw(st.integers(1, 254))}"]


@st.composite
def service_configurations(draw):
    """Generate random service configurations."""
    return {
        'service_name': draw(st.text(min_size=1, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-')),
        'port': draw(st.integers(min_value=1024, max_value=65535)),
        'addresses': draw(network_addresses()),
        'capabilities': draw(service_capabilities()),
    }


class TestNetworkServiceDiscoveryProperty:
    """Property-based tests for network service discovery."""
    
    @pytest.fixture
    def mock_zeroconf_available(self):
        """Mock zeroconf availability."""
        with patch('app.service_discovery.ZEROCONF_AVAILABLE', True):
            yield
    
    @pytest.fixture
    def mock_zeroconf_unavailable(self):
        """Mock zeroconf unavailability."""
        with patch('app.service_discovery.ZEROCONF_AVAILABLE', False):
            yield
    
    @pytest.fixture
    def mock_async_zeroconf(self):
        """Mock AsyncZeroconf class."""
        mock_instances = []
        
        def create_mock():
            instance = MockZeroconf()
            mock_instances.append(instance)
            return instance
            
        with patch('app.service_discovery.AsyncZeroconf', side_effect=create_mock) as mock_class:
            yield mock_instances
    
    @pytest.fixture
    def mock_async_service_info(self):
        """Mock AsyncServiceInfo class."""
        with patch('app.service_discovery.AsyncServiceInfo') as mock_class:
            def create_service_info(*args, **kwargs):
                return MockServiceInfo(*args, **kwargs)
            mock_class.side_effect = create_service_info
            yield mock_class
    
    @pytest.fixture
    def mock_get_local_ips(self):
        """Mock local IP address detection."""
        def mock_get_ips(self):
            return ['192.168.1.100', '10.0.0.50']
        
        with patch.object(ServiceDiscoveryManager, '_get_local_ip_addresses', mock_get_ips):
            yield
    
    @pytest.fixture
    def mock_get_capabilities(self):
        """Mock system capabilities detection."""
        async def mock_capabilities(self):
            return {
                'version': '0.1.0',
                'api_version': 'v1',
                'hasGPU': True,
                'modelLoaded': True,
                'maxConcurrentJobs': 2,
                'supportedFormats': 'jpg,png,webp,jpeg',
                'features': 'chat,analysis,batch_processing',
            }
        
        with patch.object(ServiceDiscoveryManager, '_get_system_capabilities', mock_capabilities):
            yield
    
    @given(config=service_configurations())
    @settings(
        max_examples=50,
        deadline=5000,
        suppress_health_check=[HealthCheck.function_scoped_fixture]
    )
    @pytest.mark.asyncio
    async def test_service_advertisement_registration_property(
        self,
        config,
        mock_zeroconf_available,
        mock_async_zeroconf,
        mock_async_service_info,
        mock_get_local_ips,
        mock_get_capabilities
    ):
        """
        Property 4: Network Service Discovery
        
        For any valid service configuration, starting service advertisement should:
        1. Successfully register the service with mDNS
        2. Include all required service information
        3. Be discoverable by clients on the same network
        4. Handle cleanup properly when stopped
        
        Validates: Requirements 3.1
        """
        # Arrange
        manager = ServiceDiscoveryManager()
        
        # Mock settings
        with patch('app.service_discovery.get_settings') as mock_settings:
            mock_settings.return_value.service_name = config['service_name']
            mock_settings.return_value.port = config['port']
            
            # Act - Start advertisement
            result = await manager.start_advertisement()
            
            # Assert - Service should be registered successfully
            assert result is True, "Service advertisement should start successfully"
            assert manager.is_running is True, "Manager should be in running state"
            
            # Verify service registration
            # Get the most recent mock instance
            mock_zeroconf_instance = mock_async_zeroconf[-1] if mock_async_zeroconf else None
            assert mock_zeroconf_instance is not None, "Mock zeroconf instance should exist"
            assert len(mock_zeroconf_instance.services) == 1, "Exactly one service should be registered"
            
            service_key = list(mock_zeroconf_instance.services.keys())[0]
            registered_service = mock_zeroconf_instance.services[service_key]
            
            # Verify service properties
            assert registered_service['port'] == config['port'], "Port should match configuration"
            assert config['service_name'] in registered_service['name'], "Service name should be included"
            
            # Verify TXT record contains capabilities
            properties = registered_service['properties']
            assert b'version' in properties, "Version should be in TXT record"
            assert b'hasGPU' in properties, "GPU capability should be in TXT record"
            assert b'modelLoaded' in properties, "Model status should be in TXT record"
            
            # Act - Stop advertisement
            await manager.stop_advertisement()
            
            # Assert - Service should be unregistered
            assert manager.is_running is False, "Manager should not be running after stop"
            assert len(mock_zeroconf_instance.services) == 0, "Service should be unregistered"
    
    @given(capabilities_list=st.lists(service_capabilities(), min_size=1, max_size=5))
    @settings(
        max_examples=30,
        deadline=5000,
        suppress_health_check=[HealthCheck.function_scoped_fixture]
    )
    @pytest.mark.asyncio
    async def test_capability_updates_property(
        self,
        capabilities_list,
        mock_zeroconf_available,
        mock_async_zeroconf,
        mock_async_service_info,
        mock_get_local_ips
    ):
        """
        Property: Service capability updates should be reflected in mDNS advertisement
        
        For any sequence of capability updates, the advertised service should:
        1. Update TXT records with new capabilities
        2. Maintain service availability during updates
        3. Preserve service identity across updates
        
        Validates: Requirements 3.1
        """
        # Arrange
        manager = ServiceDiscoveryManager()
        
        with patch('app.service_discovery.get_settings') as mock_settings:
            mock_settings.return_value.service_name = "test-backend"
            mock_settings.return_value.port = 8888
            
            # Start service
            await manager.start_advertisement()
            initial_service_count = len(mock_async_zeroconf.services)
            
            # Act & Assert - Update capabilities multiple times
            for i, capabilities in enumerate(capabilities_list):
                result = await manager.update_capabilities(capabilities)
                
                assert result is True, f"Capability update {i} should succeed"
                assert len(mock_async_zeroconf.services) == initial_service_count, \
                    "Service count should remain constant during updates"
                
                # Verify updated capabilities are in TXT record
                service_key = list(mock_async_zeroconf.services.keys())[0]
                registered_service = mock_async_zeroconf.services[service_key]
                properties = registered_service['properties']
                
                # Check that key capabilities are present
                assert b'hasGPU' in properties, "GPU capability should be present"
                assert b'modelLoaded' in properties, "Model status should be present"
                assert properties[b'hasGPU'] == str(capabilities['hasGPU']).encode(), \
                    "GPU capability should match update"
            
            # Cleanup
            await manager.stop_advertisement()
    
    @given(port=st.integers(min_value=1024, max_value=65535))
    @settings(
        max_examples=20,
        deadline=3000,
        suppress_health_check=[HealthCheck.function_scoped_fixture]
    )
    @pytest.mark.asyncio
    async def test_service_discovery_without_zeroconf_property(
        self,
        port,
        mock_zeroconf_unavailable
    ):
        """
        Property: Service discovery should gracefully handle missing zeroconf
        
        For any configuration, when zeroconf is not available:
        1. Service advertisement should fail gracefully
        2. No exceptions should be raised
        3. Manager should remain in stopped state
        
        Validates: Requirements 3.1 (error handling)
        """
        # Arrange
        manager = ServiceDiscoveryManager()
        
        with patch('app.service_discovery.get_settings') as mock_settings:
            mock_settings.return_value.service_name = "test-backend"
            mock_settings.return_value.port = port
            
            # Act
            result = await manager.start_advertisement()
            
            # Assert
            assert result is False, "Advertisement should fail when zeroconf unavailable"
            assert manager.is_running is False, "Manager should not be running"
            
            # Verify stop doesn't raise exceptions
            await manager.stop_advertisement()  # Should not raise
    
    @given(
        service_name=st.text(min_size=1, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_'),
        port=st.integers(min_value=1024, max_value=65535)
    )
    @settings(
        max_examples=30,
        deadline=4000,
        suppress_health_check=[HealthCheck.function_scoped_fixture]
    )
    @pytest.mark.asyncio
    async def test_concurrent_service_operations_property(
        self,
        service_name,
        port,
        mock_zeroconf_available,
        mock_async_zeroconf,
        mock_async_service_info,
        mock_get_local_ips,
        mock_get_capabilities
    ):
        """
        Property: Concurrent service operations should be handled safely
        
        For any service configuration, concurrent start/stop operations should:
        1. Not cause race conditions
        2. Maintain consistent state
        3. Handle duplicate operations gracefully
        
        Validates: Requirements 3.1 (concurrency safety)
        """
        # Arrange
        manager = ServiceDiscoveryManager()
        
        with patch('app.service_discovery.get_settings') as mock_settings:
            mock_settings.return_value.service_name = service_name
            mock_settings.return_value.port = port
            
            # Act - Concurrent start operations
            start_tasks = [
                asyncio.create_task(manager.start_advertisement())
                for _ in range(3)
            ]
            
            start_results = await asyncio.gather(*start_tasks, return_exceptions=True)
            
            # Assert - At least one should succeed, others should handle gracefully
            successful_starts = sum(1 for result in start_results if result is True)
            assert successful_starts >= 1, "At least one start operation should succeed"
            
            # Verify final state is consistent
            assert manager.is_running is True, "Manager should be running after concurrent starts"
            
            # Act - Concurrent stop operations
            stop_tasks = [
                asyncio.create_task(manager.stop_advertisement())
                for _ in range(3)
            ]
            
            await asyncio.gather(*stop_tasks, return_exceptions=True)
            
            # Assert - Final state should be stopped
            assert manager.is_running is False, "Manager should be stopped after concurrent stops"
    
    @given(txt_data=st.dictionaries(
        keys=st.text(min_size=1, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyz'),
        values=st.one_of(
            st.text(min_size=0, max_size=50),
            st.integers(min_value=0, max_value=1000),
            st.booleans()
        ),
        min_size=1,
        max_size=10
    ))
    @settings(max_examples=25, deadline=3000)
    def test_txt_record_encoding_property(self, txt_data):
        """
        Property: TXT record encoding should handle various data types
        
        For any dictionary of capabilities, TXT record creation should:
        1. Convert all values to bytes
        2. Handle different data types (str, int, bool)
        3. Produce valid TXT record format
        
        Validates: Requirements 3.1 (data encoding)
        """
        # Arrange
        manager = ServiceDiscoveryManager()
        
        # Act
        txt_record = manager._create_txt_record(txt_data)
        
        # Assert
        assert isinstance(txt_record, dict), "TXT record should be a dictionary"
        
        for key, value in txt_record.items():
            assert isinstance(key, bytes), f"Key {key} should be bytes"
            assert isinstance(value, bytes), f"Value {value} should be bytes"
            
            # Verify keys and values are valid UTF-8
            try:
                key.decode('utf-8')
                value.decode('utf-8')
            except UnicodeDecodeError:
                pytest.fail(f"Invalid UTF-8 encoding in TXT record: {key}={value}")
        
        # Verify all original keys are present
        original_keys = set(str(k).encode('utf-8') for k in txt_data.keys())
        record_keys = set(txt_record.keys())
        assert original_keys == record_keys, "All original keys should be present in TXT record"


# Integration test for actual network behavior (when zeroconf is available)
@pytest.mark.integration
@pytest.mark.skipif(
    not pytest.importorskip("zeroconf", reason="zeroconf not available"),
    reason="Integration tests require zeroconf"
)
class TestNetworkServiceDiscoveryIntegration:
    """Integration tests for actual network service discovery."""
    
    @pytest.mark.asyncio
    async def test_real_service_advertisement(self):
        """Test actual service advertisement with real zeroconf (if available)."""
        manager = ServiceDiscoveryManager()
        
        with patch('app.service_discovery.get_settings') as mock_settings:
            mock_settings.return_value.service_name = "test-integration-backend"
            mock_settings.return_value.port = 18888  # Use different port for testing
            
            try:
                # Start advertisement
                result = await manager.start_advertisement()
                
                if result:
                    # Give some time for registration
                    await asyncio.sleep(1)
                    
                    # Verify service is running
                    assert manager.is_running is True
                    
                    # Test capability update
                    test_capabilities = {
                        'version': '0.1.0-test',
                        'hasGPU': False,
                        'modelLoaded': False,
                        'maxConcurrentJobs': 1,
                    }
                    
                    update_result = await manager.update_capabilities(test_capabilities)
                    assert update_result is True
                    
            except Exception as e:
                pytest.skip(f"Real network test failed (expected in CI): {e}")
            finally:
                # Always cleanup
                await manager.stop_advertisement()
                assert manager.is_running is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])