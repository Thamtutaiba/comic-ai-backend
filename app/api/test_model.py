"""Test endpoint for model loading (development only)."""

import time
from fastapi import APIRouter, HTTPException
from app.ai.model_manager import ModelInfo, ModelType
from pathlib import Path

router = APIRouter(prefix="/api/test", tags=["test"])


@router.post("/load-model")
async def load_test_model() -> dict:
    """Load test model for development (no auth required)."""
    try:
        from app.ai.job_processor import get_ai_job_processor
        
        ai_processor = get_ai_job_processor()
        if not ai_processor:
            raise HTTPException(status_code=500, detail="AI processor not available")
        
        # Check if model file exists
        models_dir = Path.home() / ".cache" / "pc-backend-models"
        model_file = models_dir / "TinyLlama_v1.1-Q4_K_M.gguf"
        
        if not model_file.exists():
            raise HTTPException(
                status_code=404, 
                detail=f"Model file not found: {model_file}. Run 'python download_test_model.py' first."
            )
        
        # Create ModelInfo
        model_info = ModelInfo(
            name="TinyLlama 1.1B Test",
            model_type=ModelType.LLAMA,
            path=str(model_file),
            quantization="Q4_K_M",
            context_length=2048,
            parameter_count=1100000000,
            vision_enabled=False
        )
        
        # Load the model
        success = ai_processor.model_manager.load_model(model_info)
        
        if success:
            # Test text generation
            test_result = ai_processor.model_manager.generate_text("Hello", max_tokens=5)
            
            return {
                "success": True,
                "message": "Model loaded successfully",
                "model_name": model_info.name,
                "model_type": model_info.model_type.value,
                "quantization": model_info.quantization,
                "test_generation": test_result,
                "memory_usage": ai_processor.model_manager.get_memory_usage()
            }
        else:
            raise HTTPException(status_code=500, detail="Model loading failed")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading model: {str(e)}")


@router.get("/model-status")
async def get_model_status() -> dict:
    """Get current model status (no auth required)."""
    try:
        from app.ai.job_processor import get_ai_job_processor
        
        ai_processor = get_ai_job_processor()
        if not ai_processor:
            return {"success": False, "error": "AI processor not available"}
        
        is_loaded = ai_processor.model_manager.is_model_loaded()
        status = ai_processor.model_manager.get_model_status()
        
        result = {
            "success": True,
            "model_loaded": is_loaded,
            "model_status": status.value,
            "memory_usage": ai_processor.model_manager.get_memory_usage()
        }
        
        if is_loaded:
            model_info = ai_processor.model_manager.get_current_model_info()
            if model_info:
                result.update({
                    "model_name": model_info.name,
                    "model_type": model_info.model_type.value,
                    "quantization": model_info.quantization,
                    "vision_enabled": model_info.vision_enabled
                })
        
        return result
        
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/test-generation")
async def test_text_generation(request: dict) -> dict:
    """Test text generation with loaded model (no auth required)."""
    try:
        from app.ai.job_processor import get_ai_job_processor
        
        ai_processor = get_ai_job_processor()
        if not ai_processor:
            raise HTTPException(status_code=500, detail="AI processor not available")
        
        if not ai_processor.model_manager.is_model_loaded():
            raise HTTPException(status_code=400, detail="No model loaded")
        
        prompt = request.get("prompt", "Hello")
        max_tokens = request.get("max_tokens", 20)
        
        result = ai_processor.model_manager.generate_text(prompt, max_tokens=max_tokens)
        
        return {
            "success": True,
            "prompt": prompt,
            "generated_text": result,
            "model_info": {
                "name": ai_processor.model_manager.get_current_model_info().name,
                "status": ai_processor.model_manager.get_model_status().value
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@router.get("/job-status/{job_id}")
async def get_job_status_test(job_id: str) -> dict:
    """Get job status for testing (no auth required)."""
    try:
        from app.repository import get_job_repository
        
        repository = get_job_repository()
        job = repository.get_job(job_id)
        
        if not job:
            return {"success": False, "error": "Job not found"}
        
        return {
            "success": True,
            "job_id": job.job_id,
            "status": job.status,
            "progress": job.progress,
            "current_task": job.custom_metadata.get("current_task", ""),
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "claimed_by": job.claimed_by,
            "cancel_requested": job.cancel_requested,
            "error_message": job.error_message,
            "error_category": job.error_category,
            "comic_folders": job.comic_folders,
            "processing_options": job.processing_options
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/worker-status")
async def get_worker_status() -> dict:
    """Get worker status for debugging (no auth required)."""
    try:
        from app.job_queue import get_job_queue
        
        job_queue = get_job_queue()
        status = job_queue.get_queue_status()
        
        return {
            "success": True,
            "worker_status": status
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.post("/restart-workers")
async def restart_workers() -> dict:
    """Restart job workers for debugging (no auth required)."""
    try:
        from app.job_queue import get_job_queue
        from app.ai.job_processor import create_job_processor_function
        
        job_queue = get_job_queue()
        
        # Stop existing workers
        job_queue.stop()
        
        # Set processor and restart
        job_processor_func = create_job_processor_function()
        job_queue.set_job_processor(job_processor_func)
        job_queue.start()
        
        # Get new status
        status = job_queue.get_queue_status()
        
        return {
            "success": True,
            "message": "Workers restarted",
            "worker_status": status
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/submit-test-job")
async def submit_test_job() -> dict:
    """Submit a test job with PC path (no auth required)."""
    try:
        from app.job_queue import get_job_queue
        from app.repository import get_job_repository
        import tempfile
        import os
        
        # Create a test folder on PC
        test_dir = tempfile.mkdtemp(prefix="comic_test_")
        
        # Create some test files
        for i in range(3):
            test_file = os.path.join(test_dir, f"page_{i}.txt")
            with open(test_file, 'w') as f:
                f.write(f"Test comic page {i}")
        
        # Fix: Ensure device exists in database first
        repository = get_job_repository()
        device_id = "test-device"
        
        # Create device record if not exists (this fixes FOREIGN KEY constraint)
        try:
            with repository.db.transaction() as conn:
                conn.execute("""
                    INSERT OR IGNORE INTO paired_devices (device_id, device_name, is_active, created_at)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                """, (device_id, "Test Device", True))
        except Exception as e:
            return {"success": False, "error": f"Failed to create device: {str(e)}"}
        
        job_queue = get_job_queue()
        
        # Submit job with PC path
        job, is_duplicate = job_queue.submit_job(
            device_id=device_id,
            comic_folders=[{"path": test_dir, "name": "Test Comic"}],
            processing_options={
                "analysis_depth": "basic",
                "language": "en",
                "include_nsfw": False,
                "max_characters": 5
            },
            idempotency_key=f"test-{int(time.time())}",
            priority=5
        )
        
        return {
            "success": True,
            "job_id": job.job_id,
            "test_folder": test_dir,
            "is_duplicate": is_duplicate,
            "status": job.status
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.get("/debug-queue")
async def debug_queue() -> dict:
    """Debug job queue without restarting (no auth required)."""
    try:
        from app.job_queue import get_job_queue
        from app.ai.job_processor import get_ai_job_processor
        
        # Check job queue
        job_queue = get_job_queue()
        
        # Check AI processor
        ai_processor = get_ai_job_processor()
        
        debug_info = {
            "job_queue_exists": job_queue is not None,
            "ai_processor_exists": ai_processor is not None,
            "model_loaded": False,
            "job_processor_set": False
        }
        
        if ai_processor:
            debug_info["model_loaded"] = ai_processor.model_manager.is_model_loaded()
        
        if job_queue:
            debug_info["job_processor_set"] = job_queue.job_processor is not None
            debug_info["max_workers"] = job_queue.max_workers
            
            # Try to get status without lock
            try:
                status = job_queue.get_queue_status()
                debug_info["queue_status"] = status
            except Exception as e:
                debug_info["queue_status_error"] = str(e)
        
        return {
            "success": True,
            "debug_info": debug_info
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}