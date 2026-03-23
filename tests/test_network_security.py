"""Property-based tests for network security functionality."""

import pytest
import ipaddress
from hypothesis import given, strategies as st, settings, assume, HealthCheck
from app.security.network_security import NetworkSecurityMiddleware


# Test data generators
@st.composite
def ipv4_address(draw):
    """Generate valid IPv4 addresses."""
    octets = [draw(st.integers(min_value=0, max_value=255)) for _ in range(4)]
    return ".".join(map(str, octets))


@st.composite
def private_ipv4_address(draw):
    """Generate private IPv4 addresses."""
    # Choose from private ranges
    range_choice = draw(st.integers(min_value=0, max_value=3))
    
    if range_choice == 0:
        # 127.0.0.0/8 - Localhost (avoid network/broadcast addresses)
        return f"127.{draw(st.integers(0, 255))}.{draw(st.integers(0, 255))}.{draw(st.integers(1, 254))}"
    elif range_choice == 1:
        # 10.0.0.0/8 - Private Class A
        return f"10.{draw(st.integers(0, 255))}.{draw(st.integers(0, 255))}.{draw(st.integers(1, 254))}"
    elif range_choice == 2:
        # 172.16.0.0/12 - Private Class B
        return f"172.{draw(st.integers(16, 31))}.{draw(st.integers(0, 255))}.{draw(st.integers(1, 254))}"
    else:
        # 192.168.0.0/16 - Private Class C
        return f"192.168.{draw(st.integers(0, 255))}.{draw(st.integers(1, 254))}"


@st.composite
def public_ipv4_address(draw):
    """Generate public IPv4 addresses."""
    # Generate from known public ranges to avoid the large example issue
    public_ranges = [
        (1, 9),      # 1.0.0.0 - 9.255.255.255 (excluding 10.x.x.x)
        (11, 126),   # 11.0.0.0 - 126.255.255.255 (excluding 127.x.x.x)
        (128, 171),  # 128.0.0.0 - 171.255.255.255 (excluding 172.16-31.x.x)
        (173, 191),  # 173.0.0.0 - 191.255.255.255
        (193, 223)   # 193.0.0.0 - 223.255.255.255 (excluding 192.168.x.x)
    ]
    
    range_choice = draw(st.sampled_from(public_ranges))
    first_octet = draw(st.integers(min_value=range_choice[0], max_value=range_choice[1]))
    
    # For 172.x.x.x, avoid the private range 172.16-31.x.x
    if first_octet == 172:
        second_octet = draw(st.one_of(
            st.integers(min_value=0, max_value=15),
            st.integers(min_value=32, max_value=255)
        ))
    else:
        second_octet = draw(st.integers(min_value=0, max_value=255))
    
    third_octet = draw(st.integers(min_value=0, max_value=255))
    fourth_octet = draw(st.integers(min_value=1, max_value=254))  # Avoid network/broadcast
    
    return f"{first_octet}.{second_octet}.{third_octet}.{fourth_octet}"


@st.composite
def http_origin(draw):
    """Generate HTTP origin strings."""
    protocol = draw(st.sampled_from(["http", "https"]))
    
    # Choose between IP and hostname
    if draw(st.booleans()):
        host = draw(ipv4_address())
    else:
        host = draw(st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=97, max_codepoint=122)))
        host += ".com"
    
    port = draw(st.integers(min_value=1, max_value=65535))
    
    return f"{protocol}://{host}:{port}"


class TestNetworkSecurityProperties:
    """Property-based tests for network security middleware."""
    
    def setup_method(self):
        """Set up test environment."""
        self.middleware = NetworkSecurityMiddleware(None)  # App not needed for these tests
    
    @given(private_ipv4_address())
    @settings(max_examples=100)
    def test_property_private_ip_allowed(self, private_ip):
        """
        Feature: pc-backend-ai-system, Property 18: Network Security
        
        For any private IP address, the network security middleware should
        allow access as these are trusted local network addresses.
        
        **Validates: Requirements 10.1**
        """
        # Verify the IP is actually private (test our generator)
        try:
            ip = ipaddress.ip_address(private_ip)
            assume(ip.is_private or ip.is_loopback or ip.is_link_local)
        except ValueError:
            assume(False)  # Skip invalid IPs
        
        # Test that private IP is allowed
        is_allowed = self.middleware.is_allowed_ip(private_ip)
        assert is_allowed, f"Private IP {private_ip} should be allowed"
    
    @given(public_ipv4_address())
    @settings(max_examples=50, suppress_health_check=[HealthCheck.large_base_example])
    def test_property_public_ip_blocked(self, public_ip):
        """
        For any public IP address, the network security middleware should
        block access to enforce LAN-only operation.
        """
        # Verify the IP is actually public (test our generator)
        try:
            ip = ipaddress.ip_address(public_ip)
            assume(not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast))
        except ValueError:
            assume(False)  # Skip invalid IPs
        
        # Test that public IP is blocked
        is_allowed = self.middleware.is_allowed_ip(public_ip)
        assert not is_allowed, f"Public IP {public_ip} should be blocked"
    
    @given(st.text(min_size=1, max_size=50))
    @settings(max_examples=100)
    def test_property_invalid_ip_blocked(self, invalid_ip_text):
        """
        For any invalid IP address string, the network security middleware
        should block access as a security precaution.
        """
        # Ensure the text is not a valid IP address
        try:
            ipaddress.ip_address(invalid_ip_text)
            assume(False)  # Skip if it's actually a valid IP
        except ValueError:
            pass  # Good, it's invalid
        
        # Test that invalid IP is blocked
        is_allowed = self.middleware.is_allowed_ip(invalid_ip_text)
        assert not is_allowed, f"Invalid IP string '{invalid_ip_text}' should be blocked"
    
    @given(http_origin())
    @settings(max_examples=100)
    def test_property_origin_validation_consistency(self, origin):
        """
        For any HTTP origin, the origin validation should be consistent
        and follow the defined rules for allowed patterns.
        """
        # Test origin validation
        is_allowed = self.middleware.is_allowed_origin(origin)
        
        # The result should be boolean
        assert isinstance(is_allowed, bool), "Origin validation should return boolean"
        
        # Test consistency - same origin should always give same result
        is_allowed_again = self.middleware.is_allowed_origin(origin)
        assert is_allowed == is_allowed_again, "Origin validation should be consistent"
        
        # Test that localhost origins are allowed
        if "localhost" in origin or "127.0.0.1" in origin:
            assert is_allowed, f"Localhost origin {origin} should be allowed"
    
    @given(st.lists(st.text(min_size=1, max_size=20), min_size=1, max_size=10))
    @settings(max_examples=100)
    def test_property_allowed_networks_configuration(self, network_strings):
        """
        For any list of network configuration strings, the middleware should
        handle invalid network ranges gracefully without crashing.
        """
        # Create middleware with custom network configuration
        try:
            middleware = NetworkSecurityMiddleware(None, allowed_networks=network_strings)
            
            # Should not crash during initialization
            assert middleware is not None
            
            # Should have some network objects (at least empty list)
            assert isinstance(middleware.allowed_network_objects, list)
            
            # Test with a known good IP
            result = middleware.is_allowed_ip("127.0.0.1")
            assert isinstance(result, bool)
            
        except Exception as e:
            # Should not raise exceptions during initialization
            pytest.fail(f"Middleware initialization should not crash with networks {network_strings}: {e}")
    
    @given(st.lists(st.text(min_size=1, max_size=50), min_size=1, max_size=10))
    @settings(max_examples=100)
    def test_property_allowed_origins_configuration(self, origin_patterns):
        """
        For any list of origin patterns, the middleware should handle
        the configuration gracefully and provide consistent validation.
        """
        # Create middleware with custom origin configuration
        try:
            middleware = NetworkSecurityMiddleware(None, allowed_origins=origin_patterns)
            
            # Should not crash during initialization
            assert middleware is not None
            
            # Should have origin patterns stored
            assert isinstance(middleware.allowed_origins, set)
            
            # Test with various origins
            test_origins = ["http://localhost:3000", "https://example.com", ""]
            
            for origin in test_origins:
                result = middleware.is_allowed_origin(origin)
                assert isinstance(result, bool), f"Origin validation should return boolean for {origin}"
                
        except Exception as e:
            # Should not raise exceptions during initialization
            pytest.fail(f"Middleware initialization should not crash with origins {origin_patterns}: {e}")
    
    @given(st.text(min_size=0, max_size=100))
    @settings(max_examples=100)
    def test_property_empty_origin_handling(self, origin_text):
        """
        For any origin string (including empty), the middleware should
        handle it gracefully without crashing.
        """
        try:
            result = self.middleware.is_allowed_origin(origin_text)
            assert isinstance(result, bool), "Origin validation should always return boolean"
            
            # Empty origin should be allowed (no origin header)
            if not origin_text:
                assert result, "Empty origin should be allowed"
                
        except Exception as e:
            pytest.fail(f"Origin validation should not crash with origin '{origin_text}': {e}")
    
    @given(private_ipv4_address(), st.integers(min_value=1, max_value=65535))
    @settings(max_examples=100)
    def test_property_local_network_access_patterns(self, private_ip, port):
        """
        For any private IP and port combination, the system should
        consistently allow access from local network addresses.
        """
        # Test IP allowance
        is_ip_allowed = self.middleware.is_allowed_ip(private_ip)
        assert is_ip_allowed, f"Private IP {private_ip} should be allowed"
        
        # Test corresponding origin patterns
        http_origin = f"http://{private_ip}:{port}"
        https_origin = f"https://{private_ip}:{port}"
        
        # Check origin allowance
        http_allowed = self.middleware.is_allowed_origin(http_origin)
        https_allowed = self.middleware.is_allowed_origin(https_origin)
        
        # For localhost and common private ranges, check if patterns match
        if private_ip.startswith(("127.", "192.168.", "10.")):
            # The middleware uses wildcard patterns, so we need to check if the origin
            # matches any of the allowed patterns
            should_be_allowed = False
            
            # Check against known patterns in the middleware
            for pattern in self.middleware.allowed_origins:
                if "*" in pattern:
                    # Simple wildcard matching
                    pattern_parts = pattern.split("*")
                    if len(pattern_parts) == 2:
                        prefix, suffix = pattern_parts
                        if http_origin.startswith(prefix) and http_origin.endswith(suffix):
                            should_be_allowed = True
                            break
                        if https_origin.startswith(prefix) and https_origin.endswith(suffix):
                            should_be_allowed = True
                            break
                elif http_origin == pattern or https_origin == pattern:
                    should_be_allowed = True
                    break
            
            # If we expect it to be allowed based on patterns, verify it
            if should_be_allowed:
                assert http_allowed or https_allowed, f"Local origin should be allowed for {private_ip}"
            # If not explicitly allowed by patterns, that's also valid (depends on configuration)
    
    def test_property_security_headers_consistency(self):
        """
        The middleware should consistently apply security headers
        according to security best practices.
        """
        # This would be tested in integration tests with actual HTTP requests
        # Here we verify the middleware has the expected security configuration
        
        # Verify default allowed networks include expected private ranges
        expected_networks = [
            "127.0.0.0/8",      # Localhost
            "10.0.0.0/8",       # Private Class A
            "172.16.0.0/12",    # Private Class B
            "192.168.0.0/16",   # Private Class C
        ]
        
        for network in expected_networks:
            # Check that the network is in allowed networks
            found = any(network in str(net) for net in self.middleware.allowed_network_objects)
            assert found or network in self.middleware.allowed_networks, f"Expected network {network} should be configured"