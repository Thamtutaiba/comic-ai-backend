"""Rate limiting middleware and utilities."""

import time
from collections import defaultdict, deque
from typing import Dict, Tuple, Optional
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.schemas import ErrorResponse, ErrorCategory


class RateLimiter:
    """Token bucket rate limiter with sliding window."""
    
    def __init__(self, max_requests: int, window_seconds: int, burst_size: Optional[int] = None):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.burst_size = burst_size or max_requests
        self.requests: Dict[str, deque] = defaultdict(deque)
        self.tokens: Dict[str, float] = defaultdict(lambda: self.burst_size)
        self.last_refill: Dict[str, float] = defaultdict(time.time)
    
    def is_allowed(self, key: str) -> Tuple[bool, Dict[str, any]]:
        """Check if request is allowed and return rate limit info."""
        now = time.time()
        
        # Token bucket refill
        time_passed = now - self.last_refill[key]
        self.last_refill[key] = now
        
        # Refill tokens at rate of max_requests per window_seconds
        refill_rate = self.max_requests / self.window_seconds
        self.tokens[key] = min(
            self.burst_size,
            self.tokens[key] + (time_passed * refill_rate)
        )
        
        # Sliding window cleanup
        window_start = now - self.window_seconds
        while self.requests[key] and self.requests[key][0] < window_start:
            self.requests[key].popleft()
        
        # Check limits
        current_requests = len(self.requests[key])
        has_tokens = self.tokens[key] >= 1.0
        
        rate_limit_info = {
            "limit": self.max_requests,
            "remaining": max(0, self.max_requests - current_requests),
            "reset": int(now + self.window_seconds),
            "retry_after": None
        }
        
        if has_tokens and current_requests < self.max_requests:
            # Allow request
            self.tokens[key] -= 1.0
            self.requests[key].append(now)
            return True, rate_limit_info
        else:
            # Rate limited
            if not has_tokens:
                # Token bucket exhausted
                rate_limit_info["retry_after"] = int(1.0 / (self.max_requests / self.window_seconds))
            else:
                # Sliding window exhausted
                oldest_request = self.requests[key][0] if self.requests[key] else now
                rate_limit_info["retry_after"] = int(oldest_request + self.window_seconds - now)
            
            return False, rate_limit_info


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with different limits per endpoint."""
    
    def __init__(self, app):
        super().__init__(app)
        
        # Define rate limits per endpoint pattern
        self.limiters = {
            # Pairing endpoints - strict limits to prevent brute force
            "/api/pair/complete": RateLimiter(max_requests=20, window_seconds=300, burst_size=5),  # 20 per 5min (more permissive for testing)
            "/api/pair/status": RateLimiter(max_requests=30, window_seconds=60, burst_size=10),  # 30 per min (polling endpoint)
            "/api/pair": RateLimiter(max_requests=10, window_seconds=300, burst_size=5),  # 10 per 5min (increased for testing)
            "/api/auth/token": RateLimiter(max_requests=10, window_seconds=300, burst_size=3),  # 10 per 5min
            
            # General API endpoints
            "/api/jobs": RateLimiter(max_requests=100, window_seconds=60, burst_size=20),  # 100 per min
            "/api/chat": RateLimiter(max_requests=60, window_seconds=60, burst_size=10),  # 60 per min
            "/api/uploads": RateLimiter(max_requests=50, window_seconds=60, burst_size=10),  # 50 per min
            
            # Health and status - more permissive
            "/api/health": RateLimiter(max_requests=300, window_seconds=60, burst_size=50),  # 300 per min
            "/api/status": RateLimiter(max_requests=120, window_seconds=60, burst_size=20),  # 120 per min
        }
        
        # Global rate limiter as fallback
        self.global_limiter = RateLimiter(max_requests=1000, window_seconds=60, burst_size=100)
    
    def get_client_key(self, request: Request) -> str:
        """Generate client key for rate limiting."""
        # Use X-Forwarded-For if available (for proxy setups)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"
        
        # Include user agent for additional fingerprinting
        user_agent = request.headers.get("User-Agent", "")[:50]  # Truncate to prevent abuse
        
        return f"{client_ip}:{hash(user_agent) % 10000}"
    
    def get_limiter_for_path(self, path: str) -> RateLimiter:
        """Get appropriate rate limiter for request path."""
        for pattern, limiter in self.limiters.items():
            if path.startswith(pattern):
                return limiter
        return self.global_limiter
    
    async def dispatch(self, request: Request, call_next):
        """Apply rate limiting to requests."""
        # Skip rate limiting for WebSocket connections
        if request.headers.get("upgrade") == "websocket":
            return await call_next(request)
        
        client_key = self.get_client_key(request)
        limiter = self.get_limiter_for_path(request.url.path)
        
        allowed, rate_info = limiter.is_allowed(client_key)
        
        if not allowed:
            # Return rate limit error
            error_response = ErrorResponse(
                error_code="RATE_LIMIT_EXCEEDED",
                message=f"Rate limit exceeded. Try again in {rate_info['retry_after']} seconds.",
                category=ErrorCategory.NETWORK,
                retriable=True,
                recovery_actions=[
                    f"Wait {rate_info['retry_after']} seconds before retrying",
                    "Reduce request frequency",
                    "Check for automated scripts or loops"
                ]
            )
            
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content=error_response.dict(),
                headers={
                    "X-RateLimit-Limit": str(rate_info["limit"]),
                    "X-RateLimit-Remaining": str(rate_info["remaining"]),
                    "X-RateLimit-Reset": str(rate_info["reset"]),
                    "Retry-After": str(rate_info["retry_after"])
                }
            )
        
        # Process request and add rate limit headers
        response = await call_next(request)
        
        # Add rate limit headers to successful responses
        response.headers["X-RateLimit-Limit"] = str(rate_info["limit"])
        response.headers["X-RateLimit-Remaining"] = str(rate_info["remaining"])
        response.headers["X-RateLimit-Reset"] = str(rate_info["reset"])
        
        return response


# Dependency for additional rate limiting in specific endpoints
def rate_limit_dependency(max_requests: int = 60, window_seconds: int = 60):
    """Dependency for additional endpoint-specific rate limiting."""
    limiter = RateLimiter(max_requests, window_seconds)
    
    async def check_rate_limit(request: Request):
        client_key = f"{request.client.host if request.client else 'unknown'}:{request.url.path}"
        allowed, rate_info = limiter.is_allowed(client_key)
        
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=ErrorResponse(
                    error_code="ENDPOINT_RATE_LIMIT_EXCEEDED",
                    message=f"Endpoint rate limit exceeded. Try again in {rate_info['retry_after']} seconds.",
                    category=ErrorCategory.NETWORK,
                    retriable=True,
                    recovery_actions=[
                        f"Wait {rate_info['retry_after']} seconds before retrying",
                        "This endpoint has stricter limits for security"
                    ]
                ).dict()
            )
        
        return rate_info
    
    return check_rate_limit