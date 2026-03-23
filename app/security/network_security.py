"""Network security middleware and utilities."""

import ipaddress
from typing import List, Optional, Set
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from app.schemas import ErrorResponse, ErrorCategory


class NetworkSecurityMiddleware(BaseHTTPMiddleware):
    """Network security middleware for LAN-only access and CORS protection."""
    
    def __init__(self, app, allowed_networks: Optional[List[str]] = None, 
                 allowed_origins: Optional[List[str]] = None):
        super().__init__(app)
        
        # Default to common private network ranges
        self.allowed_networks = allowed_networks or [
            "127.0.0.0/8",      # Localhost
            "10.0.0.0/8",       # Private Class A
            "172.16.0.0/12",    # Private Class B
            "192.168.0.0/16",   # Private Class C
            "169.254.0.0/16",   # Link-local
            "::1/128",          # IPv6 localhost
            "fc00::/7",         # IPv6 unique local
            "fe80::/10"         # IPv6 link-local
        ]
        
        # Parse network ranges
        self.allowed_network_objects = []
        for network in self.allowed_networks:
            try:
                self.allowed_network_objects.append(ipaddress.ip_network(network, strict=False))
            except ValueError:
                print(f"Warning: Invalid network range: {network}")
        
        # Allowed origins for CORS (mobile app domains)
        self.allowed_origins = set(allowed_origins or [
            "http://localhost:*",
            "http://127.0.0.1:*",
            "http://192.168.*",
            "http://10.*",
            "http://172.16.*",
            "http://172.17.*",
            "http://172.18.*",
            "http://172.19.*",
            "http://172.20.*",
            "http://172.21.*",
            "http://172.22.*",
            "http://172.23.*",
            "http://172.24.*",
            "http://172.25.*",
            "http://172.26.*",
            "http://172.27.*",
            "http://172.28.*",
            "http://172.29.*",
            "http://172.30.*",
            "http://172.31.*"
        ])
    
    def is_allowed_ip(self, ip_str: str) -> bool:
        """Check if IP address is in allowed networks."""
        try:
            ip = ipaddress.ip_address(ip_str)
            
            # Check against allowed networks
            for network in self.allowed_network_objects:
                if ip in network:
                    return True
            
            return False
        except ValueError:
            # Invalid IP address
            return False
    
    def is_allowed_origin(self, origin: str) -> bool:
        """Check if origin is allowed for CORS."""
        if not origin:
            return True  # No origin header is allowed
        
        # Check exact matches first
        if origin in self.allowed_origins:
            return True
        
        # Check wildcard patterns
        for allowed_pattern in self.allowed_origins:
            if "*" in allowed_pattern:
                # Simple wildcard matching
                pattern_parts = allowed_pattern.split("*")
                if len(pattern_parts) == 2:
                    prefix, suffix = pattern_parts
                    if origin.startswith(prefix) and origin.endswith(suffix):
                        return True
        
        return False
    
    async def dispatch(self, request: Request, call_next):
        """Apply network security checks."""
        # Skip security checks for WebSocket connections (handled separately)
        if request.headers.get("upgrade") == "websocket":
            return await call_next(request)
        
        # Get client IP
        client_ip = self.get_client_ip(request)
        
        # Check if IP is allowed (LAN-only access)
        if not self.is_allowed_ip(client_ip):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content=ErrorResponse(
                    error_code="EXTERNAL_ACCESS_DENIED",
                    message="Access denied. This service is only available on the local network.",
                    category=ErrorCategory.NETWORK,
                    retriable=False,
                    recovery_actions=[
                        "Ensure you're connected to the same local network as the PC backend",
                        "Check your network configuration",
                        "Verify the PC backend is running on the local network"
                    ]
                ).model_dump()
            )
        
        # Check CORS origin
        origin = request.headers.get("origin")
        if origin and not self.is_allowed_origin(origin):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content=ErrorResponse(
                    error_code="ORIGIN_NOT_ALLOWED",
                    message="Origin not allowed by CORS policy",
                    category=ErrorCategory.NETWORK,
                    retriable=False,
                    recovery_actions=[
                        "Ensure you're accessing from an allowed origin",
                        "Check CORS configuration"
                    ]
                ).model_dump()
            )
        
        # Process request
        response = await call_next(request)
        
        # Add security headers
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # Add CORS headers if origin is allowed
        if origin and self.is_allowed_origin(origin):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Requested-With"
        
        return response
    
    def get_client_ip(self, request: Request) -> str:
        """Get client IP address, considering proxy headers."""
        # Check X-Forwarded-For header (for reverse proxies)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Take the first IP in the chain
            return forwarded_for.split(",")[0].strip()
        
        # Check X-Real-IP header (for nginx)
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()
        
        # Fall back to direct connection IP
        client_ip = request.client.host if request.client else "unknown"
        
        # Handle test client case (testserver host)
        if client_ip == "testserver":
            return "127.0.0.1"  # Treat test client as localhost
            
        return client_ip


def create_cors_middleware(allowed_origins: Optional[List[str]] = None):
    """Create CORS middleware with secure defaults."""
    origins = allowed_origins or [
        "http://localhost:*",
        "http://127.0.0.1:*",
        "http://192.168.*",
        "http://10.*"
    ]
    
    return CORSMiddleware(
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
        expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"]
    )