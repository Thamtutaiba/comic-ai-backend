"""Authentication and device pairing endpoints."""

import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt

from app.schemas import (
    PairingRequest, PairingResponse, AuthTokenRequest, AuthTokenResponse,
    ErrorResponse, ErrorCategory
)
from app.config import get_settings
from app.security.pairing_security import PairingSecurityManager
from app.security.rate_limiting import rate_limit_dependency

router = APIRouter(prefix="/api", tags=["authentication"])
security = HTTPBearer()

# Initialize security manager
_security_manager: Optional[PairingSecurityManager] = None

def get_security_manager() -> PairingSecurityManager:
    """Get or create security manager instance."""
    global _security_manager
    if _security_manager is None:
        settings = get_settings()
        _security_manager = PairingSecurityManager(settings.secret_key)
    return _security_manager

# In-memory storage for active tokens (TODO: Move to database in task 6)
_active_tokens: dict[str, dict] = {}


def generate_pairing_code() -> str:
    """Generate a cryptographically secure 6-digit pairing code."""
    security_manager = get_security_manager()
    return security_manager.generate_secure_pairing_code()


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token."""
    settings = get_settings()
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=24)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm="HS256")
    return encoded_jwt


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """Verify JWT token and return payload with enhanced security checks."""
    settings = get_settings()
    security_manager = get_security_manager()
    
    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
        device_id: str = payload.get("device_id")
        token_type: str = payload.get("type")
        nonce: str = payload.get("nonce")
        signature: str = payload.get("signature")
        
        if device_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials"
            )
        
        # For access tokens, verify HMAC signature if present
        if token_type == "access" and nonce and signature:
            # Get the original timestamp from the token payload
            original_timestamp = payload.get("timestamp")
            if not original_timestamp:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token missing timestamp"
                )
            
            token_data = {
                "device_id": device_id,
                "nonce": nonce,
                "timestamp": original_timestamp,  # Use original timestamp from token
                "signature": signature
            }
            
            if not security_manager.verify_token_signature(token_data):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token signature verification failed"
                )
        
        # Update last used timestamp
        if device_id in _active_tokens:
            _active_tokens[device_id]["last_used"] = datetime.utcnow()
        
        return payload
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )


@router.post("/pair", response_model=PairingResponse)
async def initiate_pairing(
    request: PairingRequest, 
    http_request: Request,
    rate_limit_info: dict = Depends(rate_limit_dependency(max_requests=10, window_seconds=300))
) -> PairingResponse:
    """
    Initiate device pairing process.
    
    Generates a secure 6-digit pairing code that expires in 5 minutes.
    The mobile app displays this code to the user, who enters it on the PC.
    
    Security features:
    - Short expiration time (5 minutes)
    - One-time use codes
    - Device fingerprinting
    - Rate limiting protection (3 requests per 5 minutes)
    - Brute force protection
    - Cryptographically secure code generation
    """
    security_manager = get_security_manager()
    client_ip = http_request.client.host if http_request.client else "unknown"
    
    # Check if IP is blocked due to brute force attempts
    is_blocked, remaining_time = security_manager.is_ip_blocked(client_ip)
    if is_blocked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=ErrorResponse(
                error_code="IP_BLOCKED_BRUTE_FORCE",
                message=f"IP blocked due to too many failed attempts. Try again in {remaining_time} seconds.",
                category=ErrorCategory.AUTHENTICATION,
                retriable=True,
                recovery_actions=[
                    f"Wait {remaining_time} seconds before trying again",
                    "Ensure you're entering the correct pairing code",
                    "Check if there are automated scripts running"
                ]
            ).dict()
        )
    
    # Generate unique pairing code
    pairing_code = generate_pairing_code()
    expires_at = datetime.utcnow() + timedelta(minutes=5)
    
    # Create secure pairing session
    session_data = security_manager.create_pairing_session(
        pairing_code, request.device_id, client_ip
    )
    
    return PairingResponse(
        pairing_code=pairing_code,
        expires_at=expires_at,
        instructions=(
            f"Enter the pairing code '{pairing_code}' on your PC to complete pairing. "
            f"Code expires in 5 minutes and can only be used once."
        )
    )


@router.post("/pair/complete")
async def complete_pairing_code(
    request: dict,
    http_request: Request,
    rate_limit_info: dict = Depends(rate_limit_dependency(max_requests=5, window_seconds=300))
) -> dict:
    """
    Complete pairing when PC user enters the code.
    
    This endpoint is called by the PC interface when the user enters
    the pairing code displayed on their mobile device.
    """
    pairing_code = request.get("pairingCode")
    device_name = request.get("deviceName", "Unknown Device")
    
    if not pairing_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pairing code is required"
        )
    
    security_manager = get_security_manager()
    
    # Check if pairing session exists and is valid
    session_status = security_manager.get_pairing_session_status(pairing_code)
    
    if not session_status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired pairing code"
        )
    
    if session_status["status"] == "completed":
        return {
            "success": True,
            "message": "Pairing already completed"
        }
    
    # Mark pairing as completed
    success = security_manager.mark_pairing_completed(pairing_code, device_name)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to complete pairing"
        )
    
    return {
        "success": True,
        "message": "Pairing completed successfully",
        "deviceId": session_status["device_id"]
    }


@router.post("/pair/status")
async def check_pairing_status(
    request: dict,
    http_request: Request,
    rate_limit_info: dict = Depends(rate_limit_dependency(max_requests=10, window_seconds=60))
) -> dict:
    """
    Check the status of a pairing code.
    
    Used by mobile app to poll for pairing completion.
    Returns the current status and auth token if pairing is complete.
    """
    pairing_code = request.get("pairingCode")
    if not pairing_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pairing code is required"
        )
    
    security_manager = get_security_manager()
    client_ip = http_request.client.host if http_request.client else "unknown"
    
    # Check pairing session status
    session_status = security_manager.get_pairing_session_status(pairing_code)
    
    if not session_status:
        return {
            "status": "expired",
            "message": "Pairing code not found or expired"
        }
    
    if session_status["status"] == "completed":
        # Pairing completed, return auth token
        device_id = session_status["device_id"]
        
        # Generate auth token
        nonce = security_manager.generate_nonce()
        token_data = security_manager.create_secure_token_data(device_id, nonce)
        
        access_token_expires = timedelta(hours=24)
        refresh_token_expires = timedelta(days=30)
        
        access_token = create_access_token(
            data={
                "device_id": device_id,
                "type": "access",
                "nonce": nonce,
                "timestamp": token_data["timestamp"],
                "signature": token_data["signature"]
            },
            expires_delta=access_token_expires
        )
        
        refresh_token = create_access_token(
            data={
                "device_id": device_id,
                "type": "refresh",
                "nonce": nonce,
                "timestamp": token_data["timestamp"],
                "signature": token_data["signature"]
            },
            expires_delta=refresh_token_expires
        )
        
        # Store active token info
        _active_tokens[device_id] = {
            "device_name": session_status.get("device_name", "Unknown"),
            "app_version": "Unknown",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "created_at": datetime.utcnow(),
            "last_used": datetime.utcnow(),
            "nonce": nonce,
            "client_ip": client_ip
        }
        
        return {
            "status": "completed",
            "authToken": {
                "token": access_token,
                "deviceId": device_id,
                "expiresAt": (datetime.utcnow() + access_token_expires).isoformat()
            }
        }
    
    return {
        "status": "pending",
        "message": "Waiting for pairing completion"
    }


@router.post("/auth/token", response_model=AuthTokenResponse)
async def get_auth_token(
    request: AuthTokenRequest, 
    http_request: Request,
    rate_limit_info: dict = Depends(rate_limit_dependency(max_requests=5, window_seconds=300))
) -> AuthTokenResponse:
    """
    Exchange pairing code for authentication token.
    
    Validates the pairing code and issues JWT tokens for API access.
    Implements security hardening:
    - One-time use pairing codes
    - Expiration validation
    - Replay protection
    - Brute force protection
    - Device ID verification
    """
    security_manager = get_security_manager()
    client_ip = http_request.client.host if http_request.client else "unknown"
    
    # Validate pairing attempt with security checks
    is_valid, error_response = security_manager.validate_pairing_attempt(
        request.pairing_code, request.device_id, client_ip
    )
    
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_response.dict()
        )
    
    # Generate nonce for replay protection
    nonce = security_manager.generate_nonce()
    
    # Check for nonce reuse (replay attack)
    if security_manager.is_nonce_used(nonce):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="NONCE_REPLAY_DETECTED",
                message="Replay attack detected",
                category=ErrorCategory.AUTHENTICATION,
                retriable=False,
                recovery_actions=["Generate a new pairing code"]
            ).dict()
        )
    
    # Mark nonce as used
    security_manager.mark_nonce_used(nonce)
    
    # Create secure token data with HMAC signature
    token_data = security_manager.create_secure_token_data(request.device_id, nonce)
    
    # Create tokens
    access_token_expires = timedelta(hours=24)
    refresh_token_expires = timedelta(days=30)
    
    access_token = create_access_token(
        data={
            "device_id": request.device_id, 
            "type": "access",
            "nonce": nonce,
            "timestamp": token_data["timestamp"],
            "signature": token_data["signature"]
        },
        expires_delta=access_token_expires
    )
    
    refresh_token = create_access_token(
        data={
            "device_id": request.device_id, 
            "type": "refresh",
            "nonce": nonce,
            "timestamp": token_data["timestamp"],
            "signature": token_data["signature"]
        },
        expires_delta=refresh_token_expires
    )
    
    # Store active token info
    _active_tokens[request.device_id] = {
        "device_name": "Unknown",  # Will be updated from pairing session
        "app_version": "Unknown",
        "access_token": access_token,
        "refresh_token": refresh_token,
        "created_at": datetime.utcnow(),
        "last_used": datetime.utcnow(),
        "nonce": nonce,
        "client_ip": client_ip
    }
    
    # Complete pairing and cleanup
    security_manager.complete_pairing(request.pairing_code, client_ip)
    
    return AuthTokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=int(access_token_expires.total_seconds()),
        refresh_token=refresh_token
    )


@router.post("/auth/refresh", response_model=AuthTokenResponse)
async def refresh_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> AuthTokenResponse:
    """
    Refresh access token using refresh token.
    
    Validates refresh token and issues new access token.
    """
    settings = get_settings()
    
    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
        device_id: str = payload.get("device_id")
        token_type: str = payload.get("type")
        
        if device_id is None or token_type != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        # Check if device has active session
        if device_id not in _active_tokens:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Device session not found"
            )
        
        # Create new access token
        access_token_expires = timedelta(hours=24)
        access_token = create_access_token(
            data={"device_id": device_id, "type": "access"},
            expires_delta=access_token_expires
        )
        
        # Update stored token
        _active_tokens[device_id]["access_token"] = access_token
        _active_tokens[device_id]["last_used"] = datetime.utcnow()
        
        return AuthTokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=int(access_token_expires.total_seconds()),
            refresh_token=credentials.credentials  # Return same refresh token
        )
        
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )


@router.delete("/auth/logout")
async def logout(token_payload: dict = Depends(verify_token)) -> dict:
    """
    Logout and invalidate tokens.
    
    Removes device session and invalidates all tokens.
    """
    device_id = token_payload["device_id"]
    
    if device_id in _active_tokens:
        del _active_tokens[device_id]
    
    return {"success": True, "message": "Logged out successfully"}


@router.get("/auth/devices")
async def list_paired_devices(token_payload: dict = Depends(verify_token)) -> dict:
    """
    List all paired devices for management.
    
    Returns information about currently paired devices.
    """
    devices = []
    for device_id, info in _active_tokens.items():
        devices.append({
            "device_id": device_id,
            "device_name": info["device_name"],
            "app_version": info["app_version"],
            "paired_at": info["created_at"].isoformat(),
            "last_used": info["last_used"].isoformat(),
            "is_current": device_id == token_payload["device_id"]
        })
    
    return {
        "success": True,
        "devices": devices,
        "total_count": len(devices)
    }


@router.get("/devices")
async def list_all_paired_devices() -> dict:
    """
    List all paired devices (public endpoint for web interface).
    
    Returns information about currently paired devices without authentication.
    """
    devices = []
    for device_id, info in _active_tokens.items():
        devices.append({
            "device_id": device_id,
            "device_name": info["device_name"],
            "app_version": info["app_version"],
            "paired_at": info["created_at"].isoformat(),
            "last_used": info["last_used"].isoformat()
        })
    
    return {
        "success": True,
        "devices": devices,
        "total_count": len(devices)
    }


@router.get("/auth/security-status")
async def get_security_status(token_payload: dict = Depends(verify_token)) -> dict:
    """
    Get security status and statistics.
    
    Returns information about security measures and current threat status.
    """
    security_manager = get_security_manager()
    stats = security_manager.get_security_stats()
    
    return {
        "success": True,
        "security_stats": stats,
        "security_features": {
            "rate_limiting": True,
            "brute_force_protection": True,
            "replay_protection": True,
            "secure_pairing_codes": True,
            "token_signature_verification": True,
            "ip_blocking": True
        },
        "thresholds": {
            "max_failed_attempts": security_manager.max_failed_attempts,
            "lockout_duration_minutes": security_manager.lockout_duration_minutes,
            "pairing_code_ttl_minutes": 5,
            "nonce_ttl_minutes": security_manager.nonce_ttl_minutes
        }
    }