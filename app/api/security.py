"""Security management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from app.schemas import BaseResponse, ErrorResponse, ErrorCategory
from app.api.auth import verify_token
from app.security.tls_utils import TLSCertificateManager
from app.security.pairing_security import PairingSecurityManager
from app.config import get_settings

router = APIRouter(prefix="/api/security", tags=["security"])


@router.get("/status")
async def get_security_status(token_payload: dict = Depends(verify_token)) -> dict:
    """
    Get comprehensive security status.
    
    Returns information about all security features and their status.
    """
    settings = get_settings()
    
    # TLS Certificate status
    tls_manager = TLSCertificateManager()
    cert_info = tls_manager.get_certificate_info()
    
    # Pairing security status
    pairing_manager = PairingSecurityManager(settings.secret_key)
    security_stats = pairing_manager.get_security_stats()
    
    return {
        "success": True,
        "security_features": {
            "lan_only_access": settings.trusted_networks_only,
            "rate_limiting": settings.enable_rate_limiting,
            "tls_enabled": settings.enable_tls,
            "secure_pairing": True,
            "brute_force_protection": True,
            "replay_protection": True,
            "cors_protection": True,
            "token_signature_verification": True
        },
        "tls_certificate": cert_info,
        "pairing_security": {
            "stats": security_stats,
            "thresholds": {
                "max_failed_attempts": pairing_manager.max_failed_attempts,
                "lockout_duration_minutes": pairing_manager.lockout_duration_minutes,
                "pairing_code_ttl_minutes": 5,
                "nonce_ttl_minutes": pairing_manager.nonce_ttl_minutes
            }
        },
        "rate_limits": {
            "pairing_requests": f"{settings.pairing_rate_limit} per 5 minutes",
            "api_requests": f"{settings.api_rate_limit} per minute",
            "enabled": settings.enable_rate_limiting
        },
        "network_security": {
            "trusted_networks_only": settings.trusted_networks_only,
            "allowed_networks": [
                "127.0.0.0/8 (Localhost)",
                "10.0.0.0/8 (Private Class A)",
                "172.16.0.0/12 (Private Class B)", 
                "192.168.0.0/16 (Private Class C)",
                "169.254.0.0/16 (Link-local)",
                "::1/128 (IPv6 localhost)",
                "fc00::/7 (IPv6 unique local)",
                "fe80::/10 (IPv6 link-local)"
            ]
        }
    }


@router.post("/tls/generate")
async def generate_tls_certificate(
    token_payload: dict = Depends(verify_token),
    force_regenerate: bool = False
) -> dict:
    """
    Generate or regenerate TLS certificate for secure communication.
    
    Args:
        force_regenerate: Force regeneration even if valid certificate exists
    """
    try:
        tls_manager = TLSCertificateManager()
        cert_file, key_file = tls_manager.ensure_certificate(force_regenerate)
        cert_info = tls_manager.get_certificate_info()
        
        return {
            "success": True,
            "message": "TLS certificate generated successfully",
            "certificate_file": cert_file,
            "key_file": key_file,
            "certificate_info": cert_info,
            "instructions": [
                "Restart the server with TLS enabled to use the new certificate",
                "Configure your mobile app to trust this certificate",
                "The certificate is valid for local network use only"
            ]
        }
    except ImportError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="CRYPTOGRAPHY_NOT_AVAILABLE",
                message="TLS certificate generation requires cryptography library",
                category=ErrorCategory.SYSTEM,
                retriable=False,
                recovery_actions=[
                    "Install cryptography library: pip install cryptography",
                    "Restart the server after installation"
                ],
                details=str(e)
            ).dict()
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="CERTIFICATE_GENERATION_FAILED",
                message="Failed to generate TLS certificate",
                category=ErrorCategory.SYSTEM,
                retriable=True,
                recovery_actions=[
                    "Check file system permissions",
                    "Ensure sufficient disk space",
                    "Try again with force_regenerate=true"
                ],
                details=str(e)
            ).dict()
        )


@router.get("/tls/info")
async def get_tls_certificate_info(token_payload: dict = Depends(verify_token)) -> dict:
    """
    Get information about the current TLS certificate.
    """
    tls_manager = TLSCertificateManager()
    cert_info = tls_manager.get_certificate_info()
    
    return {
        "success": True,
        "certificate_info": cert_info
    }


@router.post("/clear-blocked-ips")
async def clear_blocked_ips(token_payload: dict = Depends(verify_token)) -> dict:
    """
    Clear all blocked IP addresses from brute force protection.
    
    This is useful for testing or if legitimate users get blocked.
    """
    settings = get_settings()
    pairing_manager = PairingSecurityManager(settings.secret_key)
    
    # Clear blocked IPs
    cleared_count = len(pairing_manager.blocked_ips)
    pairing_manager.blocked_ips.clear()
    pairing_manager.failed_attempts.clear()
    
    return {
        "success": True,
        "message": f"Cleared {cleared_count} blocked IP addresses",
        "cleared_ips": cleared_count
    }


@router.get("/recommendations")
async def get_security_recommendations(token_payload: dict = Depends(verify_token)) -> dict:
    """
    Get security recommendations based on current configuration.
    """
    settings = get_settings()
    recommendations = []
    
    # Check secret key
    if settings.secret_key == "your-secret-key-change-in-production":
        recommendations.append({
            "priority": "HIGH",
            "category": "Authentication",
            "issue": "Default secret key is being used",
            "recommendation": "Change the SECRET_KEY environment variable to a secure random value",
            "risk": "JWT tokens can be forged by attackers"
        })
    
    # Check TLS
    if not settings.enable_tls:
        recommendations.append({
            "priority": "MEDIUM",
            "category": "Network Security",
            "issue": "TLS is not enabled",
            "recommendation": "Enable TLS for encrypted communication",
            "risk": "Network traffic can be intercepted and modified"
        })
    
    # Check rate limiting
    if not settings.enable_rate_limiting:
        recommendations.append({
            "priority": "MEDIUM",
            "category": "Rate Limiting",
            "issue": "Rate limiting is disabled",
            "recommendation": "Enable rate limiting to prevent abuse",
            "risk": "System vulnerable to brute force and DoS attacks"
        })
    
    # Check TLS certificate
    tls_manager = TLSCertificateManager()
    if settings.enable_tls and not tls_manager.certificate_valid():
        recommendations.append({
            "priority": "HIGH",
            "category": "TLS",
            "issue": "TLS is enabled but certificate is invalid or missing",
            "recommendation": "Generate a new TLS certificate",
            "risk": "TLS connections will fail"
        })
    
    return {
        "success": True,
        "recommendations": recommendations,
        "total_recommendations": len(recommendations),
        "security_score": max(0, 100 - (len(recommendations) * 20))  # Simple scoring
    }