"""Main entry point for PC Backend AI System."""

import uvicorn

from app.config import get_settings
from app.logging_config import get_logger
from app.server import create_app, setup_signal_handlers

logger = get_logger(__name__)

# Create FastAPI app at module level for uvicorn
app = create_app()

def main() -> None:
    """Main application entry point."""
    settings = get_settings()
    
    # Setup signal handlers
    setup_signal_handlers()
    
    # Run server
    logger.info(f"Starting server on {settings.host}:{settings.port}")
    
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_config=None,  # We handle logging ourselves
        access_log=False,  # Disable uvicorn access logs
    )


if __name__ == "__main__":
    main()