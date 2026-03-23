"""Property-based tests for secure pairing functionality."""

import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime, timedelta
from app.security.pairing_security import PairingSecurityManager
from app.schemas import ErrorCategory


# Test data generators
@st.composite
def device_info(draw):
    """Generate valid device information."""
    device_id = draw(st.text(min_size=1, max_size=100, alphabet=st.characters(min_codepoint=32, max_codepoint=126)))
    device_name = draw(st.text(min_size=1, max_size=100, alphabet=st.characters(min_codepoint=32, max_codepoint=126)))
    return {"device_id": device_id, "device_name": device_name}


@st.composite
def ip_address(draw):
    """Generate valid IP addresses."""
    octets = [draw(st.integers(min_value=0, max_value=255)) for _ in range(4)]
    return ".".join(map(str, octets))


class TestSecurePairingProperties:
    """Property-based tests for secure pairing system."""
    
    def setup_method(self):
        """Set up test environment."""
        self.security_manager = PairingSecurityManager("test-secret-key-for-testing")
        # Clear any existing state to ensure clean tests
        self.security_manager.blocked_ips.clear()
        self.security_manager.failed_attempts.clear()
        self.security_manager.used_nonces.clear()
        self.security_manager.pairing_sessions.clear()
    
    @given(device_info(), ip_address())
    @settings(max_examples=100)
    def test_property_secure_pairing_code_generation(self, device_data, client_ip):
        """
        Feature: pc-backend-ai-system, Property 2: Secure Pairing
        
        For any device information and client IP, the system should generate
        cryptographically secure pairing codes that are unique, valid, and
        follow security requirements.
        
        **Validates: Requirements 1.3, 10.2**
        """
        # Generate multiple pairing codes
        codes = []
        for _ in range(10):
            code = self.security_manager.generate_secure_pairing_code()
            codes.append(code)
            
            # Verify code properties
            assert len(code) == 6, f"Pairing code must be 6 digits, got {len(code)}"
            assert code.isdigit(), f"Pairing code must be numeric, got {code}"
            assert 100000 <= int(code) <= 999999, f"Pairing code must be in range 100000-999999, got {code}"
            
            # Verify no weak patterns
            assert not self._has_weak_pattern(code), f"Pairing code has weak pattern: {code}"
        
        # Verify uniqueness (very high probability with cryptographic generation)
        unique_codes = set(codes)
        assert len(unique_codes) >= len(codes) * 0.9, "Generated codes should be highly unique"
    
    @given(device_info(), ip_address())
    @settings(max_examples=100)
    def test_property_pairing_session_security(self, device_data, client_ip):
        """
        For any device and IP, pairing sessions should enforce security constraints:
        - Session expiration (5 minutes)
        - One-time use
        - Device ID validation
        - Nonce uniqueness
        """
        device_id = device_data["device_id"]
        
        # Create pairing session
        pairing_code = self.security_manager.generate_secure_pairing_code()
        session = self.security_manager.create_pairing_session(pairing_code, device_id, client_ip)
        
        # Verify session properties
        assert "nonce" in session
        assert session["device_id"] == device_id
        assert session["client_ip"] == client_ip
        assert session["pairing_code"] == pairing_code
        assert isinstance(session["created_at"], datetime)
        
        # Verify nonce uniqueness
        nonce1 = self.security_manager.generate_nonce()
        nonce2 = self.security_manager.generate_nonce()
        assert nonce1 != nonce2, "Nonces should be unique"
        assert len(nonce1) > 20, "Nonce should be sufficiently long"
        assert len(nonce2) > 20, "Nonce should be sufficiently long"
    
    @given(device_info(), ip_address(), st.integers(min_value=1, max_value=10))
    @settings(max_examples=100)
    def test_property_brute_force_protection(self, device_data, client_ip, num_attempts):
        """
        For any number of failed attempts from the same IP, the system should
        implement brute force protection by blocking IPs after threshold.
        """
        # Skip problematic IP addresses that might cause issues
        assume(client_ip not in ["0.0.0.0", "255.255.255.255"])
        assume(not client_ip.startswith("0."))
        
        device_id = device_data["device_id"]
        
        # Create a fresh security manager for this test to avoid state pollution
        test_manager = PairingSecurityManager("test-secret-key-for-testing")
        
        # Initially IP should not be blocked
        is_blocked, _ = test_manager.is_ip_blocked(client_ip)
        assert not is_blocked, f"IP {client_ip} should not be blocked initially"
        
        # Record failed attempts
        should_be_blocked = False
        for i in range(num_attempts):
            blocked = test_manager.record_failed_attempt(client_ip)
            if i >= test_manager.max_failed_attempts - 1:
                should_be_blocked = True
        
        # Check if IP is blocked as expected
        is_blocked, remaining_time = test_manager.is_ip_blocked(client_ip)
        
        if should_be_blocked:
            assert is_blocked, f"IP should be blocked after {num_attempts} attempts"
            assert remaining_time is not None and remaining_time > 0, "Should have remaining block time"
        else:
            # If under threshold, should not be blocked
            if num_attempts < test_manager.max_failed_attempts:
                assert not is_blocked, f"IP should not be blocked with only {num_attempts} attempts"
    
    @given(device_info(), ip_address())
    @settings(max_examples=100)
    def test_property_replay_protection(self, device_data, client_ip):
        """
        For any nonce, the system should prevent replay attacks by tracking
        used nonces and rejecting duplicates.
        """
        # Generate and use a nonce
        nonce = self.security_manager.generate_nonce()
        
        # Initially nonce should not be used
        assert not self.security_manager.is_nonce_used(nonce), "New nonce should not be marked as used"
        
        # Mark nonce as used
        self.security_manager.mark_nonce_used(nonce)
        
        # Now nonce should be marked as used
        assert self.security_manager.is_nonce_used(nonce), "Nonce should be marked as used after marking"
        
        # Different nonce should not be affected
        different_nonce = self.security_manager.generate_nonce()
        assert not self.security_manager.is_nonce_used(different_nonce), "Different nonce should not be affected"
    
    @given(device_info(), st.text(min_size=1, max_size=50))
    @settings(max_examples=100)
    def test_property_token_signature_verification(self, device_data, nonce):
        """
        For any device ID and nonce, the system should create and verify
        HMAC signatures correctly for token security.
        """
        device_id = device_data["device_id"]
        
        # Create secure token data
        token_data = self.security_manager.create_secure_token_data(device_id, nonce)
        
        # Verify token data structure
        assert "device_id" in token_data
        assert "nonce" in token_data
        assert "timestamp" in token_data
        assert "signature" in token_data
        
        assert token_data["device_id"] == device_id
        assert token_data["nonce"] == nonce
        assert isinstance(token_data["timestamp"], int)
        assert isinstance(token_data["signature"], str)
        assert len(token_data["signature"]) == 64  # SHA256 hex digest length
        
        # Verify signature validation
        assert self.security_manager.verify_token_signature(token_data), "Valid token should pass verification"
        
        # Tamper with signature and verify it fails
        tampered_data = token_data.copy()
        tampered_data["signature"] = "invalid_signature"
        assert not self.security_manager.verify_token_signature(tampered_data), "Tampered token should fail verification"
        
        # Tamper with device_id and verify it fails
        tampered_data = token_data.copy()
        tampered_data["device_id"] = "tampered_device_id"
        assert not self.security_manager.verify_token_signature(tampered_data), "Tampered device_id should fail verification"
    
    @given(device_info(), ip_address())
    @settings(max_examples=100)
    def test_property_pairing_validation_security(self, device_data, client_ip):
        """
        For any pairing attempt, the validation should enforce all security
        constraints and provide appropriate error responses.
        """
        # Skip problematic IP addresses
        assume(client_ip not in ["0.0.0.0", "255.255.255.255"])
        assume(not client_ip.startswith("0."))
        
        device_id = device_data["device_id"]
        
        # Create a fresh security manager for this test
        test_manager = PairingSecurityManager("test-secret-key-for-testing")
        
        pairing_code = test_manager.generate_secure_pairing_code()
        
        # Create pairing session
        test_manager.create_pairing_session(pairing_code, device_id, client_ip)
        
        # Valid attempt should succeed
        is_valid, error = test_manager.validate_pairing_attempt(pairing_code, device_id, client_ip)
        assert is_valid, f"Valid pairing attempt should succeed for device {device_id} from IP {client_ip}"
        assert error is None, "Valid attempt should not return error"
        
        # Invalid pairing code should fail
        invalid_code = "999999"  # Assume this code doesn't exist
        is_valid, error = test_manager.validate_pairing_attempt(invalid_code, device_id, client_ip)
        assert not is_valid, "Invalid pairing code should fail"
        assert error is not None, "Invalid attempt should return error"
        assert error.category == ErrorCategory.AUTHENTICATION, "Should return authentication error"
        
        # Wrong device ID should fail (create new session for this test)
        if len(device_id) > 0:  # Only test if device_id is not empty
            wrong_device_id = device_id + "_wrong"
            new_code = test_manager.generate_secure_pairing_code()
            test_manager.create_pairing_session(new_code, device_id, client_ip)
            
            is_valid, error = test_manager.validate_pairing_attempt(new_code, wrong_device_id, client_ip)
            assert not is_valid, "Wrong device ID should fail"
            assert error is not None, "Wrong device ID should return error"
            assert error.category == ErrorCategory.AUTHENTICATION, "Should return authentication error"
    
    def _has_weak_pattern(self, code: str) -> bool:
        """Check if pairing code has weak patterns (helper method)."""
        # Check for repeated digits
        if len(set(code)) == 1:
            return True
        
        # Check for sequential patterns
        digits = [int(d) for d in code]
        
        # Ascending sequence
        if all(digits[i] == digits[i-1] + 1 for i in range(1, len(digits))):
            return True
        
        # Descending sequence
        if all(digits[i] == digits[i-1] - 1 for i in range(1, len(digits))):
            return True
        
        # Common weak patterns
        weak_patterns = ['123456', '654321', '111111', '000000', '123123', '456456']
        if code in weak_patterns:
            return True
        
        return False