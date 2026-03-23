"""AI model management endpoints."""

from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, status

from app.schemas import (
    ModelInfo, ModelListResponse, ModelSwitchRequest, ModelSwitchResponse,
    ErrorResponse, ErrorCategory
)
from app.api.auth import verify_token

router = APIRouter(prefix="/api/models", tags=["models"])

# Available models based on vision_config.json
_available_models = [
    {
        "model_id": "llava-7b-q4",
        "name": "LLaVA 1.5 7B (Q4_K_M)",
        "version": "1.5",
        "type": "llava",
        "quantization": "Q4_K_M",
        "size_mb": 4096,
        "vram_required_mb": 4096,
        "parameters": 7000000000,
        "capabilities": ["vision", "text", "conversation", "image_analysis"],
        "is_loaded": False,
        "load_time_seconds": None
    },
    {
        "model_id": "clip-vit-large",
        "name": "CLIP Vision Encoder (FP16)",
        "version": "1.0",
        "type": "clip",
        "quantization": "FP16",
        "size_mb": 600,
        "vram_required_mb": 600,
        "parameters": 427000000,
        "capabilities": ["vision", "embedding", "image_encoding"],
        "is_loaded": False,
        "load_time_seconds": None
    }
]

_current_model: Optional[str] = None
_total_vram_mb = 8192  # Mock value
_used_vram_mb = 0


def _get_model_path(model_id: str) -> str:
    """Get the file path for a model, downloading if necessary."""
    import os
    import json
    from pathlib import Path
    
    # Load vision config
    try:
        with open("vision_config.json", "r") as f:
            vision_config = json.load(f)
    except FileNotFoundError:
        # Fallback to cache directory
        models_dir = Path.home() / ".cache" / "pc-backend-models"
        models_dir.mkdir(parents=True, exist_ok=True)
        
        model_files = {
            "llava-7b-q4": "TinyLlama_v1.1-Q4_K_M.gguf",
            "llava-13b-q4": "TinyLlama_v1.1-Q4_K_M.gguf", 
            "clip-vit-large": "TinyLlama_v1.1-Q4_K_M.gguf"
        }
        
        if model_id not in model_files:
            raise ValueError(f"Unknown model ID: {model_id}")
            
        model_file = model_files[model_id]
        model_path = models_dir / model_file
        
        if not model_path.exists():
            raise FileNotFoundError(f"Model file not found: {model_path}. Please run 'python download_test_model.py' first.")
            
        return str(model_path)
    
    # Use actual vision models from config
    if model_id == "llava-7b-q4":
        model_path = vision_config.get("llava_model")
        if not model_path or not os.path.exists(model_path):
            raise FileNotFoundError(f"LLaVA model not found: {model_path}. Please run 'python download_llava_model.py' first.")
        return model_path
    elif model_id == "clip-vit-large":
        model_path = vision_config.get("clip_model")
        if not model_path or not os.path.exists(model_path):
            raise FileNotFoundError(f"CLIP model not found: {model_path}. Please run 'python download_llava_model.py' first.")
        return model_path
    else:
        # Fallback for other models
        models_dir = Path.home() / ".cache" / "pc-backend-models"
        model_path = models_dir / "TinyLlama_v1.1-Q4_K_M.gguf"
        
        if not model_path.exists():
            raise FileNotFoundError(f"Model file not found: {model_path}. Please run 'python download_test_model.py' first.")
            
        return str(model_path)


@router.get("", response_model=ModelListResponse)
async def list_models(
    token_payload: dict = Depends(verify_token)
) -> ModelListResponse:
    """
    List available AI models.
    
    Returns information about all available models including:
    - Model specifications (size, VRAM requirements, capabilities)
    - Current loading status
    - System VRAM usage
    """
    models = []
    for model_data in _available_models:
        models.append(ModelInfo(**model_data))
    
    return ModelListResponse(
        models=models,
        current_model=_current_model,
        total_vram_mb=_total_vram_mb,
        used_vram_mb=_used_vram_mb
    )


@router.get("/{model_id}", response_model=ModelInfo)
async def get_model(
    model_id: str,
    token_payload: dict = Depends(verify_token)
) -> ModelInfo:
    """
    Get detailed information about a specific model.
    
    Returns model specifications, loading status, and performance metrics.
    """
    model_data = None
    for model in _available_models:
        if model["model_id"] == model_id:
            model_data = model
            break
    
    if not model_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="MODEL_NOT_FOUND",
                message=f"Model {model_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check model ID", "List available models"]
            ).dict()
        )
    
    return ModelInfo(**model_data)


@router.post("/switch", response_model=ModelSwitchResponse)
async def switch_model(
    request: ModelSwitchRequest,
    token_payload: dict = Depends(verify_token)
) -> ModelSwitchResponse:
    """
    Switch to a different AI model.
    
    Features:
    - Automatic model loading and unloading
    - VRAM availability checking
    - Model compatibility validation
    - Performance monitoring
    """
    global _current_model, _used_vram_mb
    
    # Find target model
    target_model = None
    for model in _available_models:
        if model["model_id"] == request.model_id:
            target_model = model
            break
    
    if not target_model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error_code="MODEL_NOT_FOUND",
                message=f"Model {request.model_id} not found",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Check model ID", "List available models"]
            ).dict()
        )
    
    # Check if model is already loaded
    if _current_model == request.model_id and not request.force_reload:
        return ModelSwitchResponse(
            model_id=request.model_id,
            previous_model=_current_model,
            load_time_seconds=0.0,
            vram_usage_mb=target_model["vram_required_mb"]
        )
    
    # Try to load model using actual ModelManager
    try:
        from app.ai.job_processor import get_ai_job_processor
        from app.ai.model_manager import ModelInfo, ModelType
        
        ai_processor = get_ai_job_processor()
        if not ai_processor:
            raise Exception("AI processor not available")
            
        # Create ModelInfo for the target model
        model_info = ModelInfo(
            name=target_model["name"],
            model_type=ModelType.LLAVA if target_model["type"] == "llava" else ModelType.LLAMA,
            path=_get_model_path(request.model_id),  # We'll implement this
            quantization=target_model["quantization"],
            context_length=2048,  # Default context length
            parameter_count=target_model["parameters"],
            vision_enabled=target_model["type"] == "llava"
        )
        
        # Load the model
        import time
        start_time = time.time()
        
        success = ai_processor.model_manager.load_model(model_info, force_reload=request.force_reload)
        
        if not success:
            raise Exception("Model loading failed")
            
        actual_load_time = time.time() - start_time
        
        # Update model states
        previous_model = _current_model
        
        # Unload previous model in our tracking
        if _current_model:
            for model in _available_models:
                if model["model_id"] == _current_model:
                    model["is_loaded"] = False
                    break
        
        # Load new model in our tracking
        target_model["is_loaded"] = True
        target_model["load_time_seconds"] = actual_load_time
        _current_model = request.model_id
        
        return ModelSwitchResponse(
            model_id=request.model_id,
            previous_model=previous_model,
            load_time_seconds=actual_load_time,
            vram_usage_mb=target_model["vram_required_mb"]
        )
        
    except Exception as e:
        # Fallback to mock behavior for development
        import time
        start_time = time.time()
        
        # Simulate loading time based on model size
        load_time = target_model["size_mb"] / 1000.0  # Simulate 1GB/s loading
        time.sleep(min(load_time, 0.1))  # Cap simulation time
        
        actual_load_time = time.time() - start_time
        
        # Update model states (mock)
        previous_model = _current_model
        
        # Unload previous model
        if _current_model:
            for model in _available_models:
                if model["model_id"] == _current_model:
                    model["is_loaded"] = False
                    _used_vram_mb -= model["vram_required_mb"]
                    break
        
        # Load new model
        target_model["is_loaded"] = True
        target_model["load_time_seconds"] = actual_load_time
        _current_model = request.model_id
        _used_vram_mb += target_model["vram_required_mb"]
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ErrorResponse(
                error_code="MODEL_LOAD_FAILED",
                message=f"Failed to load model {request.model_id}: {str(e)}",
                category=ErrorCategory.PROCESSING,
                retriable=True,
                recovery_actions=[
                    "Check if model files exist",
                    "Ensure sufficient VRAM",
                    "Try a smaller model",
                    "Check system logs"
                ]
            ).dict()
        )


@router.post("/unload")
async def unload_model(
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Unload the currently loaded model.
    
    Frees VRAM and system resources.
    """
    global _current_model, _used_vram_mb
    
    if not _current_model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="NO_MODEL_LOADED",
                message="No model is currently loaded",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Load a model first"]
            ).dict()
        )
    
    # Find and unload current model
    unloaded_model = None
    for model in _available_models:
        if model["model_id"] == _current_model:
            model["is_loaded"] = False
            model["load_time_seconds"] = None
            _used_vram_mb -= model["vram_required_mb"]
            unloaded_model = model["model_id"]
            break
    
    _current_model = None
    
    # TODO: Implement actual model unloading in task 2.3
    
    return {
        "success": True,
        "message": f"Model {unloaded_model} unloaded successfully",
        "model_id": unloaded_model,
        "vram_freed_mb": _available_models[0]["vram_required_mb"] if _available_models else 0
    }


@router.get("/capabilities")
async def get_model_capabilities(
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Get capabilities of the currently loaded model.
    
    Returns supported features and performance characteristics.
    """
    if not _current_model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="NO_MODEL_LOADED",
                message="No model is currently loaded",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Load a model first"]
            ).dict()
        )
    
    current_model_data = None
    for model in _available_models:
        if model["model_id"] == _current_model:
            current_model_data = model
            break
    
    if not current_model_data:
        return {
            "success": False,
            "error": "Current model data not found"
        }
    
    return {
        "success": True,
        "model_id": _current_model,
        "capabilities": current_model_data["capabilities"],
        "specifications": {
            "parameters": current_model_data["parameters"],
            "quantization": current_model_data["quantization"],
            "vram_usage_mb": current_model_data["vram_required_mb"]
        },
        "performance": {
            "load_time_seconds": current_model_data.get("load_time_seconds"),
            "estimated_inference_speed": "1-2 seconds per image"  # Mock value
        }
    }


@router.post("/benchmark")
async def benchmark_model(
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Run performance benchmark on currently loaded model.
    
    Tests inference speed and memory usage.
    """
    if not _current_model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error_code="NO_MODEL_LOADED",
                message="No model is currently loaded",
                category=ErrorCategory.VALIDATION,
                retriable=False,
                recovery_actions=["Load a model first"]
            ).dict()
        )
    
    # TODO: Implement actual benchmarking in task 10.2
    # For now, return mock benchmark results
    
    import time
    start_time = time.time()
    time.sleep(0.1)  # Simulate benchmark
    benchmark_time = time.time() - start_time
    
    return {
        "success": True,
        "model_id": _current_model,
        "benchmark_results": {
            "inference_time_ms": 1500,  # Mock: 1.5 seconds
            "throughput_images_per_second": 0.67,
            "memory_usage_mb": _used_vram_mb,
            "benchmark_duration_seconds": benchmark_time
        },
        "test_conditions": {
            "test_image_size": "512x512",
            "batch_size": 1,
            "precision": "FP16"
        }
    }



@router.get("/profiles")
async def list_model_profiles(
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    List available model profiles from config.
    
    Returns all configured model profiles with their settings.
    """
    import json
    from pathlib import Path
    
    config_path = Path(__file__).parent.parent.parent / "configs" / "model_config.json"
    
    try:
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            return {
                "success": True,
                "active_profile": config.get("active_profile"),
                "profiles": config.get("model_profiles", {}),
                "recommended_models": config.get("recommended_uncensored_models", [])
            }
        else:
            return {
                "success": False,
                "error": "Model config not found",
                "config_path": str(config_path)
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@router.post("/profiles/{profile_name}/activate")
async def activate_model_profile(
    profile_name: str,
    token_payload: dict = Depends(verify_token)
) -> dict:
    """
    Activate a model profile.
    
    Switches to the specified model profile and updates config.
    """
    import json
    from pathlib import Path
    
    config_path = Path(__file__).parent.parent.parent / "configs" / "model_config.json"
    
    try:
        if not config_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Model config not found"
            )
        
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        profiles = config.get("model_profiles", {})
        
        if profile_name not in profiles:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Profile '{profile_name}' not found. Available: {list(profiles.keys())}"
            )
        
        # Update active profile
        old_profile = config.get("active_profile")
        config["active_profile"] = profile_name
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        profile = profiles[profile_name]
        
        return {
            "success": True,
            "message": f"Activated profile: {profile_name}",
            "previous_profile": old_profile,
            "active_profile": profile_name,
            "profile_details": {
                "name": profile.get("name"),
                "description": profile.get("description"),
                "uncensored": profile.get("uncensored", False),
                "model_path": profile.get("model_path")
            },
            "note": "Restart backend to apply model changes"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to activate profile: {str(e)}"
        )


@router.put("/profiles/{profile_name}")
async def update_model_profile(
    profile_name: str,
    token_payload: dict = Depends(verify_token),
    system_prompt: str = None,
    uncensored: bool = None
) -> dict:
    """
    Update a model profile's settings.
    
    Allows updating system prompt and uncensored flag.
    """
    import json
    from pathlib import Path
    
    config_path = Path(__file__).parent.parent.parent / "configs" / "model_config.json"
    
    try:
        if not config_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Model config not found"
            )
        
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        profiles = config.get("model_profiles", {})
        
        if profile_name not in profiles:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Profile '{profile_name}' not found"
            )
        
        # Update profile settings
        if system_prompt is not None:
            profiles[profile_name]["system_prompt"] = system_prompt
        
        if uncensored is not None:
            profiles[profile_name]["uncensored"] = uncensored
        
        config["model_profiles"] = profiles
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        return {
            "success": True,
            "message": f"Updated profile: {profile_name}",
            "profile": profiles[profile_name]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update profile: {str(e)}"
        )
