"""Configuration management for PC Backend AI System."""

import os
from pathlib import Path
from typing import Optional
from pydantic import Field, ConfigDict
from pydantic_settings import BaseSettings

# Root directory of the project (D:\1\pc-backend\)
_PROJECT_ROOT = Path(__file__).parent.parent


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False
    )
    
    # Server Configuration
    host: str = Field(default="0.0.0.0", description="Server host address")
    port: int = Field(default=8888, description="Server port")
    
    # Logging Configuration
    log_level: str = Field(default="INFO", description="Logging level")
    log_format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        description="Log format string"
    )
    
    # Security Configuration
    secret_key: str = Field(
        default="your-secret-key-change-in-production",
        description="Secret key for JWT tokens"
    )
    enable_tls: bool = Field(default=False, description="Enable TLS/HTTPS")
    tls_cert_file: Optional[str] = Field(None, description="TLS certificate file path")
    tls_key_file: Optional[str] = Field(None, description="TLS private key file path")
    trusted_networks_only: bool = Field(default=True, description="Only allow trusted local networks")
    
    # Rate Limiting Configuration
    enable_rate_limiting: bool = Field(default=True, description="Enable rate limiting")
    pairing_rate_limit: int = Field(default=5, description="Pairing requests per 5 minutes")
    api_rate_limit: int = Field(default=100, description="API requests per minute")
    
    # AI Configuration
    cuda_enabled: bool = Field(default=True, description="Enable CUDA acceleration")
    max_vram_usage: int = Field(default=4096, description="Maximum VRAM usage in MB")
    
    # Storage Configuration
    temp_dir: str = Field(default=str(_PROJECT_ROOT / "temp"), description="Temporary files directory")
    data_dir: str = Field(default=str(_PROJECT_ROOT / "data"), description="Persistent data directory")
    max_storage_gb: int = Field(default=10, description="Maximum storage usage in GB")
    
    # Service Discovery Configuration
    service_name: str = Field(default="PC-AI-Backend", description="mDNS service name")
    enable_mdns: bool = Field(default=True, description="Enable mDNS service advertisement")


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get application settings."""
    return settings


def validate_config() -> bool:
    """Validate configuration settings."""
    try:
        # Validate port range
        if not (1 <= settings.port <= 65535):
            raise ValueError(f"Invalid port: {settings.port}")
        
        # Validate log level
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if settings.log_level.upper() not in valid_levels:
            raise ValueError(f"Invalid log level: {settings.log_level}")
        
        # Validate VRAM usage
        if settings.max_vram_usage < 1024:
            raise ValueError(f"VRAM usage too low: {settings.max_vram_usage}MB")
        
        # Validate storage limit
        if settings.max_storage_gb < 1:
            raise ValueError(f"Storage limit too low: {settings.max_storage_gb}GB")
        
        return True
    except Exception as e:
        print(f"Configuration validation failed: {e}")
        return False