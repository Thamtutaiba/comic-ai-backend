"""Enhanced pairing security with brute force protection and replay prevention."""

import hashlib
import hmac
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from app.schemas import ErrorResponse, ErrorCategory


class PairingSecurityManager:
    """Enhanced security manager for device pairing."""
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key.encode()
        
        # Brute force protection
        self.failed_attempts: Dict[str, list] = defaultdict(list)
        self.blocked_ips: Dict[str, datetime] = {}
        
        # Replay protection
        self.used_nonces: Dict[str, datetime] = {}
        self.pairing_sessions: Dict[str, dict] = {}
        
        # Security thresholds
        self.max_failed_attempts = 5
        self.lockout_duration_minutes = 15
        self.nonce_ttl_minutes = 10
        self.cleanup_interval_minutes = 30
        self.last_cleanup = datetime.utcnow()
    
    def cleanup_expired_data(self):
        """Clean up expired security data."""
        now = datetime.utcnow()
        
        # Only cleanup periodically to avoid performance impact
        if (now - self.last_cleanup).total_seconds() < self.cleanup_interval_minutes * 60:
            return
        
        self.last_cleanup = now
        
        # Clean up expired blocked IPs
        expired_blocks = [
            ip for ip, block_time in self.blocked_ips.items()
            if (now - block_time).total_seconds() > self.lockout_duration_minutes * 60
        ]
        for ip in expired_blocks:
            del self.blocked_ips[ip]
        
        # Clean up old failed attempts (keep last 24 hours)
        cutoff_time = now - timedelta(hours=24)
        for ip in list(self.failed_attempts.keys()):
            self.failed_attempts[ip] = [
                attempt_time for attempt_time in self.failed_attempts[ip]
                if attempt_time > cutoff_time
            ]
            if not self.failed_attempts[ip]:
                del self.failed_attempts[ip]
        
        # Clean up expired nonces
        expired_nonces = [
            nonce for nonce, created_time in self.used_nonces.items()
            if (now - created_time).total_seconds() > self.nonce_ttl_minutes * 60
        ]
        for nonce in expired_nonces:
            del self.used_nonces[nonce]
    
    def is_ip_blocked(self, client_ip: str) -> Tuple[bool, Optional[int]]:
        """Check if IP is blocked due to brute force attempts."""
        self.cleanup_expired_data()
        
        if client_ip in self.blocked_ips:
            block_time = self.blocked_ips[client_ip]
            elapsed = (datetime.utcnow() - block_time).total_seconds()
            remaining = self.lockout_duration_minutes * 60 - elapsed
            
            if remaining > 0:
                return True, int(remaining)
            else:
                # Block expired, remove it
                del self.blocked_ips[client_ip]
        
        return False, None
    
    def record_failed_attempt(self, client_ip: str) -> bool:
        """Record failed pairing attempt and check if IP should be blocked."""
        now = datetime.utcnow()
        
        # Add failed attempt
        self.failed_attempts[client_ip].append(now)
        
        # Count recent attempts (last hour)
        recent_cutoff = now - timedelta(hours=1)
        recent_attempts = [
            attempt_time for attempt_time in self.failed_attempts[client_ip]
            if attempt_time > recent_cutoff
        ]
        
        # Block IP if too many recent attempts
        if len(recent_attempts) >= self.max_failed_attempts:
            self.blocked_ips[client_ip] = now
            return True
        
        return False
    
    def clear_failed_attempts(self, client_ip: str):
        """Clear failed attempts for IP (on successful pairing)."""
        if client_ip in self.failed_attempts:
            del self.failed_attempts[client_ip]
    
    def generate_secure_pairing_code(self) -> str:
        """Generate cryptographically secure 6-digit pairing code."""
        # Use cryptographically secure random number generator
        # Ensure uniform distribution across 6-digit space
        while True:
            # Generate random bytes and convert to integer
            random_bytes = secrets.token_bytes(4)
            random_int = int.from_bytes(random_bytes, byteorder='big')
            
            # Map to 6-digit range (100000-999999)
            code = 100000 + (random_int % 900000)
            
            # Ensure code doesn't have obvious patterns
            code_str = str(code)
            if not self._has_weak_pattern(code_str):
                return code_str
    
    def _has_weak_pattern(self, code: str) -> bool:
        """Check if pairing code has weak patterns that are easy to guess."""
        # Check for repeated digits (e.g., 111111, 222222)
        if len(set(code)) == 1:
            return True
        
        # Check for sequential patterns (e.g., 123456, 654321)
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
    
    def generate_nonce(self) -> str:
        """Generate cryptographic nonce for replay protection."""
        return secrets.token_urlsafe(32)
    
    def create_pairing_session(self, pairing_code: str, device_id: str, client_ip: str) -> dict:
        """Create secure pairing session with replay protection."""
        nonce = self.generate_nonce()
        session_data = {
            "pairing_code": pairing_code,
            "device_id": device_id,
            "client_ip": client_ip,
            "nonce": nonce,
            "status": "pending",
            "created_at": datetime.utcnow(),
            "attempts": 0
        }
        
        self.pairing_sessions[pairing_code] = session_data
        return session_data
    
    def validate_pairing_attempt(self, pairing_code: str, device_id: str, client_ip: str) -> Tuple[bool, Optional[ErrorResponse]]:
        """Validate pairing attempt with security checks."""
        self.cleanup_expired_data()
        
        # Check if IP is blocked
        is_blocked, remaining_time = self.is_ip_blocked(client_ip)
        if is_blocked:
            return False, ErrorResponse(
                error_code="IP_BLOCKED_BRUTE_FORCE",
                message=f"IP blocked due to too many failed attempts. Try again in {remaining_time} seconds.",
                category=ErrorCategory.AUTHENTICATION,
                retriable=True,
                recovery_actions=[
                    f"Wait {remaining_time} seconds before trying again",
                    "Ensure you're entering the correct pairing code",
                    "Check if there are automated scripts running"
                ]
            )
        
        # Check if pairing session exists
        if pairing_code not in self.pairing_sessions:
            self.record_failed_attempt(client_ip)
            return False, ErrorResponse(
                error_code="INVALID_PAIRING_CODE",
                message="Invalid or expired pairing code",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Generate a new pairing code"]
            )
        
        session = self.pairing_sessions[pairing_code]
        
        # Check if session expired (5 minutes)
        if (datetime.utcnow() - session["created_at"]).total_seconds() > 300:
            del self.pairing_sessions[pairing_code]
            self.record_failed_attempt(client_ip)
            return False, ErrorResponse(
                error_code="PAIRING_SESSION_EXPIRED",
                message="Pairing session has expired",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Generate a new pairing code"]
            )
        
        # Verify device ID matches
        if session["device_id"] != device_id:
            session["attempts"] += 1
            if session["attempts"] >= 3:
                del self.pairing_sessions[pairing_code]
            self.record_failed_attempt(client_ip)
            return False, ErrorResponse(
                error_code="DEVICE_ID_MISMATCH",
                message="Device ID does not match pairing request",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Generate a new pairing code", "Check device ID"]
            )
        
        # Verify client IP matches (basic check, can be bypassed by proxies)
        if session["client_ip"] != client_ip:
            # Log suspicious activity but don't block (IP might change due to NAT/proxy)
            pass
        
        return True, None
    
    def mark_pairing_completed(self, pairing_code: str, device_name: str = "Unknown") -> bool:
        """Mark a pairing session as completed."""
        if pairing_code not in self.pairing_sessions:
            return False
        
        session = self.pairing_sessions[pairing_code]
        
        # Check if session expired
        if (datetime.utcnow() - session["created_at"]).total_seconds() > 300:
            del self.pairing_sessions[pairing_code]
            return False
        
        # Mark as completed
        session["status"] = "completed"
        session["device_name"] = device_name
        session["completed_at"] = datetime.utcnow()
        
        return True
    
    def get_pairing_session_status(self, pairing_code: str) -> Optional[dict]:
        """Get the status of a pairing session."""
        self.cleanup_expired_data()
        
        if pairing_code not in self.pairing_sessions:
            return None
        
        session = self.pairing_sessions[pairing_code]
        
        # Check if session expired (5 minutes)
        if (datetime.utcnow() - session["created_at"]).total_seconds() > 300:
            del self.pairing_sessions[pairing_code]
            return None
        
        # Return current status
        return {
            "status": session.get("status", "pending"),  # Can be "pending", "completed", or "expired"
            "device_id": session["device_id"],
            "device_name": session.get("device_name", "Unknown"),
            "created_at": session["created_at"],
            "attempts": session["attempts"]
        }
    
    def complete_pairing(self, pairing_code: str, client_ip: str):
        """Complete pairing and cleanup session."""
        if pairing_code in self.pairing_sessions:
            del self.pairing_sessions[pairing_code]
        
        # Clear failed attempts for this IP on successful pairing
        self.clear_failed_attempts(client_ip)
    
    def is_nonce_used(self, nonce: str) -> bool:
        """Check if nonce has been used (replay protection)."""
        self.cleanup_expired_data()
        return nonce in self.used_nonces
    
    def mark_nonce_used(self, nonce: str):
        """Mark nonce as used."""
        self.used_nonces[nonce] = datetime.utcnow()
    
    def create_secure_token_data(self, device_id: str, nonce: str) -> dict:
        """Create secure token data with HMAC signature."""
        timestamp = int(time.time())
        
        # Create message to sign
        message = f"{device_id}:{nonce}:{timestamp}"
        
        # Create HMAC signature
        signature = hmac.new(
            self.secret_key,
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return {
            "device_id": device_id,
            "nonce": nonce,
            "timestamp": timestamp,
            "signature": signature
        }
    
    def verify_token_signature(self, token_data: dict) -> bool:
        """Verify token HMAC signature."""
        try:
            device_id = token_data["device_id"]
            nonce = token_data["nonce"]
            timestamp = token_data["timestamp"]
            provided_signature = token_data["signature"]
            
            # Recreate message
            message = f"{device_id}:{nonce}:{timestamp}"
            
            # Calculate expected signature
            expected_signature = hmac.new(
                self.secret_key,
                message.encode(),
                hashlib.sha256
            ).hexdigest()
            
            # Use constant-time comparison to prevent timing attacks
            return hmac.compare_digest(provided_signature, expected_signature)
        
        except (KeyError, TypeError):
            return False
    
    def get_security_stats(self) -> dict:
        """Get security statistics for monitoring."""
        self.cleanup_expired_data()
        
        return {
            "blocked_ips": len(self.blocked_ips),
            "active_pairing_sessions": len(self.pairing_sessions),
            "failed_attempts_tracked": len(self.failed_attempts),
            "used_nonces": len(self.used_nonces),
            "total_failed_attempts": sum(len(attempts) for attempts in self.failed_attempts.values())
        }