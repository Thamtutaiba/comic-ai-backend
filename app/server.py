"""FastAPI server initialization and configuration."""

import asyncio
import signal
import sys
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings, validate_config
from app.logging_config import get_logger, setup_logging
from app.api.router import api_router, v1_router
from app.websocket import websocket_endpoint, connection_maintenance_task
from app.security.rate_limiting import RateLimitMiddleware
from app.security.network_security import NetworkSecurityMiddleware
from app.background_tasks import start_background_tasks, stop_background_tasks

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager."""
    logger.info("Starting PC Backend AI System...")
    
    # Validate configuration
    if not validate_config():
        logger.error("Configuration validation failed")
        sys.exit(1)
    
    # Initialize application components
    await initialize_components()
    
    # Start background tasks
    maintenance_task = asyncio.create_task(connection_maintenance_task())
    
    # Start storage management background tasks
    await start_background_tasks()
    
    logger.info("PC Backend AI System started successfully")
    
    yield
    
    # Cleanup on shutdown
    logger.info("Shutting down PC Backend AI System...")
    
    # Stop background tasks
    await stop_background_tasks()
    
    # Cancel maintenance task
    maintenance_task.cancel()
    try:
        await maintenance_task
    except asyncio.CancelledError:
        pass
    
    await cleanup_components()
    logger.info("PC Backend AI System shutdown complete")


async def initialize_components() -> None:
    """Initialize application components."""
    settings = get_settings()
    
    # Create temp directory
    import os
    os.makedirs(settings.temp_dir, exist_ok=True)
    logger.info(f"Temporary directory created: {settings.temp_dir}")
    
    # Start mDNS service advertisement
    if settings.enable_mdns:
        from app.service_discovery import start_service_advertisement
        if await start_service_advertisement():
            logger.info("mDNS service advertisement started")
        else:
            logger.warning("Failed to start mDNS service advertisement")
    
    # Initialize AI job processor
    from app.ai.job_processor import get_ai_job_processor, create_job_processor_function
    from app.job_queue import get_job_queue
    from app.chat_service import initialize_chat_service
    from app.ai.performance_monitor import PerformanceMonitor
    
    try:
        # Initialize AI job processor (this will set up model manager)
        ai_processor = get_ai_job_processor()
        if ai_processor.initialize():
            logger.info("AI job processor initialized successfully")
            
            # Auto-load model if available
            try:
                from pathlib import Path
                import json
                from app.ai.model_manager import ModelInfo, ModelType
                
                models_dir = Path.home() / ".cache" / "pc-backend-models"
                
                # Load model config
                config_path = Path(__file__).parent.parent / "configs" / "model_config.json"
                model_config = {}
                active_profile = None
                
                if config_path.exists():
                    try:
                        with open(config_path, 'r', encoding='utf-8') as f:
                            model_config = json.load(f)
                        active_profile = model_config.get("active_profile")
                        logger.info(f"Loaded model config, active profile: {active_profile}")
                    except Exception as e:
                        logger.warning(f"Failed to load model config: {e}")
                
                # Get model info from active profile
                profile = None
                if active_profile and "model_profiles" in model_config:
                    profile = model_config["model_profiles"].get(active_profile)
                
                if profile:
                    # Use model from config
                    model_path = Path(profile.get("model_path", ""))
                    projector_path_str = profile.get("projector_path")
                    projector_path = Path(projector_path_str) if projector_path_str else None
                    
                    # Check if model exists
                    if model_path.exists():
                        # For MiniCPM-V models, projector is not needed
                        model_type_str = profile.get("model_type", "llava")
                        if model_type_str == "minicpm-v":
                            model_type = ModelType.MINICPM_V
                            projector_required = False
                        else:
                            model_type = ModelType.LLAVA
                            projector_required = True
                        
                        # Check projector requirement
                        if projector_required and (not projector_path or not projector_path.exists()):
                            logger.warning(f"Projector file required but not found for {model_type_str} model")
                            logger.warning(f"  Model path: {model_path} (exists: {model_path.exists()})")
                            logger.warning(f"  Projector path: {projector_path} (exists: {projector_path.exists() if projector_path else False})")
                        else:
                            logger.info(f"Auto-loading {profile.get('name', 'Unknown')} model...")
                            model_info = ModelInfo(
                                name=profile.get("name", "Unknown Model"),
                                model_type=model_type,
                                path=str(model_path),
                                projector_path=str(projector_path) if projector_path else None,
                                quantization=profile.get("quantization", "Q4_K_M"),
                                context_length=profile.get("context_length", 4096),
                                parameter_count=7000000000,
                                vision_enabled=profile.get("vision_enabled", True)
                            )
                            
                            success = ai_processor.model_manager.load_model(model_info)
                            if success:
                                logger.info(f"{profile.get('name')} model auto-loaded successfully")
                            else:
                                logger.warning(f"Failed to auto-load {profile.get('name')} model")
                    else:
                        logger.warning(f"Model file not found for profile {active_profile}")
                        logger.warning(f"  Model path: {model_path} (exists: {model_path.exists()})")
                else:
                    # Fallback to legacy config (vision_config.json)
                    vision_config_path = Path(__file__).parent.parent / "configs" / "vision_config.json"
                    if vision_config_path.exists():
                        try:
                            with open(vision_config_path, 'r', encoding='utf-8') as f:
                                vision_config = json.load(f)
                            
                            llava_model_file = Path(vision_config.get("llava_model", ""))
                            clip_model_file = Path(vision_config.get("clip_model", ""))
                            
                            if llava_model_file.exists() and clip_model_file.exists():
                                model_name = "BakLLaVA Uncensored" if "bakllava" in str(llava_model_file).lower() else "LLaVA 1.5 7B Vision"
                                logger.info(f"Auto-loading {model_name} from vision_config...")
                                model_info = ModelInfo(
                                    name=model_name,
                                    model_type=ModelType.LLAVA,
                                    path=str(llava_model_file),
                                    projector_path=str(clip_model_file),
                                    quantization="Q4_K_M",
                                    context_length=4096,
                                    parameter_count=7000000000,
                                    vision_enabled=True
                                )
                                
                                success = ai_processor.model_manager.load_model(model_info)
                                if success:
                                    logger.info(f"{model_name} model auto-loaded successfully")
                                else:
                                    logger.warning(f"Failed to auto-load {model_name} model")
                        except Exception as e:
                            logger.warning(f"Failed to load vision_config: {e}")
                    else:
                        logger.info("No model config found for auto-loading")
            except Exception as e:
                logger.warning(f"Model auto-loading failed: {e}")
            
            # Initialize and start job queue with AI processor
            job_queue = get_job_queue()
            job_processor_func = create_job_processor_function()
            job_queue.set_job_processor(job_processor_func)
            job_queue.start()
            logger.info("Job queue started with AI processor")
            
            # Update service capabilities after AI initialization
            if settings.enable_mdns:
                from app.service_discovery import update_service_capabilities
                capabilities = {
                    'version': '0.1.0',
                    'api_version': 'v1',
                    'hasGPU': ai_processor.model_manager.has_gpu_support() if ai_processor.model_manager else False,
                    'modelLoaded': ai_processor.model_manager.is_model_loaded() if ai_processor.model_manager else False,
                    'maxConcurrentJobs': 2 if ai_processor.model_manager and ai_processor.model_manager.has_gpu_support() else 1,
                    'supportedFormats': 'jpg,png,webp,jpeg',
                    'features': 'chat,analysis,batch_processing',
                }
                await update_service_capabilities(capabilities)
            
            # Initialize chat service with model manager
            performance_monitor = PerformanceMonitor(ai_processor.model_manager)
            initialize_chat_service(
                model_manager=ai_processor.model_manager,
                performance_monitor=performance_monitor
            )
            logger.info("Chat service initialized with AI integration")
        else:
            logger.warning("AI job processor initialization failed - chat will use mock responses")
            # Initialize chat service without AI (will use mock generator)
            initialize_chat_service(model_manager=None, performance_monitor=None)
            
    except Exception as e:
        logger.error(f"Failed to initialize AI components: {e}")
        # Initialize chat service without AI as fallback
        initialize_chat_service(model_manager=None, performance_monitor=None)
        logger.info("Chat service initialized with mock responses as fallback")


async def cleanup_components() -> None:
    """Cleanup application components."""
    try:
        # Stop job queue
        from app.job_queue import get_job_queue
        job_queue = get_job_queue()
        job_queue.stop()
        logger.info("Job queue stopped")
        
        # Stop mDNS service advertisement
        from app.service_discovery import stop_service_advertisement
        await stop_service_advertisement()
        logger.info("mDNS service advertisement stopped")
        
        # Cleanup AI job processor
        from app.ai.job_processor import get_ai_job_processor
        ai_processor = get_ai_job_processor()
        ai_processor.cleanup()
        logger.info("AI components cleaned up")
        
    except Exception as e:
        logger.warning(f"Error during cleanup: {e}")
        
    # TODO: Cleanup WebSocket connections
    # TODO: Cleanup temporary files


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    # Setup logging first
    setup_logging()
    
    app = FastAPI(
        title="PC Backend AI System",
        description="GPU-accelerated AI processing backend for ComicReaderApp",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json"
    )
    
    # Add security middleware (order matters - most specific first)
    
    # 1. Network security middleware (LAN-only access, CORS)
    app.add_middleware(
        NetworkSecurityMiddleware,
        allowed_networks=[
            "127.0.0.0/8",      # Localhost
            "10.0.0.0/8",       # Private Class A
            "172.16.0.0/12",    # Private Class B
            "192.168.0.0/16",   # Private Class C
            "169.254.0.0/16",   # Link-local
            "::1/128",          # IPv6 localhost
            "fc00::/7",         # IPv6 unique local
            "fe80::/10"         # IPv6 link-local
        ],
        allowed_origins=[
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
        ]
    )
    
    # 2. Rate limiting middleware
    app.add_middleware(RateLimitMiddleware)
    
    # 3. CORS middleware (fallback for any requests that pass network security)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:*",
            "http://127.0.0.1:*",
            "http://192.168.*",
            "http://10.*"
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
        expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"]
    )
    
    # Include API routers
    app.include_router(api_router)
    app.include_router(v1_router)  # Versioned API
    
    # Mount static files
    import os
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if os.path.exists(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")
        logger.info(f"Static files mounted from: {static_dir}")
    
    # Mount admin static files
    admin_static_dir = os.path.join(static_dir, "admin")
    if os.path.exists(admin_static_dir):
        app.mount("/admin/static", StaticFiles(directory=admin_static_dir), name="admin_static")
        logger.info(f"Admin static files mounted from: {admin_static_dir}")
    
    # WebSocket endpoint
    @app.websocket("/ws/{device_id}")
    async def websocket_handler(websocket: WebSocket, device_id: str):
        """WebSocket endpoint for real-time communication."""
        await websocket_endpoint(websocket, device_id)
    
    # Root endpoint - redirect to admin dashboard
    @app.get("/")
    async def root():
        """Root endpoint - redirect to admin dashboard."""
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/admin")
    
    @app.get("/api/status")
    async def api_status():
        """API status endpoint with system information."""
        return {
            "name": "PC Backend AI System",
            "version": "0.1.0",
            "description": "GPU-accelerated AI processing backend for ComicReaderApp",
            "docs_url": "/docs",
            "websocket_url": "/ws/{device_id}",
            "api_version": "v1",
            "status": "running",
            "security_features": {
                "lan_only_access": True,
                "rate_limiting": True,
                "cors_protection": True,
                "secure_pairing": True
            }
        }
    
    # Add exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request, exc):
        logger.error(f"Unhandled exception: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "Internal server error",
                "details": str(exc) if app.debug else None
            }
        )
    
    # Store start time
    app.state.start_time = time.time()
    
    return app


def setup_signal_handlers() -> None:
    """Setup signal handlers for graceful shutdown."""
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}, initiating shutdown...")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)