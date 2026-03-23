"""Job processor that integrates analysis pipeline with job queue."""

import logging
import asyncio
import os
from typing import Dict, Any, Optional
from datetime import datetime
from pathlib import Path

from app.job_schema import JobMetadata
from app.repository import get_job_repository
from app.ai.model_manager import ModelManager
from app.ai.analysis_pipeline import AnalysisPipeline
from app.hardware.fallback import get_hardware_manager

logger = logging.getLogger(__name__)


class AIJobProcessor:
    """Processes AI analysis jobs using the analysis pipeline."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.repository = get_job_repository()
        
        # Initialize AI components
        self.hardware_manager = get_hardware_manager()
        self.model_manager = ModelManager()
        self.analysis_pipeline = AnalysisPipeline(
            model_manager=self.model_manager,
            repository=self.repository,
            max_workers=1
        )
        
        # Set up progress callback
        self.analysis_pipeline.set_progress_callback(self._on_progress_update)
        
        self._initialized = False
        
    def initialize(self) -> bool:
        """Initialize the job processor with AI models."""
        try:
            if self._initialized:
                return True
                
            self.logger.info("Initializing AI job processor...")
            
            # Initialize hardware detection
            hardware_config = self.hardware_manager.get_primary_backend()
            if not hardware_config:
                self.logger.error("No suitable hardware backend found")
                return False
                
            self.model_manager.set_backend_config(hardware_config)
            self.logger.info(f"Using backend: {hardware_config.backend_type.value}")
            
            # TODO: Load default AI model
            # For now, we'll assume a model is loaded externally
            # In a full implementation, this would load a default LLaVA model
            
            self._initialized = True
            self.logger.info("AI job processor initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize AI job processor: {e}")
            return False
            
    def _resolve_folder_path(self, folder_path: str) -> str:
        """
        Resolve folder path, handling special upload:// paths.
        
        Args:
            folder_path: Original folder path (may be upload:// format)
            
        Returns:
            Resolved file system path
        """
        if folder_path.startswith('upload://'):
            # Extract upload session ID
            upload_id = folder_path.replace('upload://', '')
            
            # Get upload directory (same as in uploads.py)
            upload_dir = Path.home() / ".cache" / "pc-backend-uploads" / upload_id
            
            self.logger.info(f"Resolved upload path {folder_path} -> {upload_dir}")
            return str(upload_dir)
        
        return folder_path
    
    def process_job(self, job: JobMetadata) -> Dict[str, Any]:
        """
        Process a single AI analysis job.
        
        This is the main entry point called by the job queue worker.
        """
        try:
            self.logger.info(f"Processing AI job {job.job_id}")
            
            # Ensure processor is initialized
            if not self._initialized:
                if not self.initialize():
                    raise RuntimeError("Failed to initialize AI job processor")
                    
            # Check if model is loaded
            if not self.model_manager.is_model_loaded():
                raise RuntimeError("No AI model loaded for processing")
                
            # Check if comic folders exist (handle Android vs PC path mismatch)
            for folder in job.comic_folders:
                folder_path = folder.get('path') if isinstance(folder, dict) else folder
                
                # Resolve upload:// paths to actual file system paths
                resolved_path = self._resolve_folder_path(folder_path)
                
                if isinstance(resolved_path, str) and not os.path.exists(resolved_path):
                    # Android path detected - emit error instead of hanging
                    if folder_path.startswith('/storage/emulated/') or folder_path.startswith('/sdcard/'):
                        error_msg = f"Android path detected: {folder_path}. Please use file upload or PC-accessible path."
                        self.repository.update_job_status(
                            job.job_id,
                            "failed",
                            error_message=error_msg,
                            error_category="path_not_found"
                        )
                        return {
                            "success": False,
                            "error": error_msg,
                            "recovery_actions": [
                                "Use file upload feature",
                                "Map Android folder to PC via SMB/shared folder",
                                "Copy files to PC-accessible location"
                            ]
                        }
                    else:
                        error_msg = f"Path not found: {folder_path} (resolved to: {resolved_path})"
                        self.repository.update_job_status(
                            job.job_id,
                            "failed", 
                            error_message=error_msg,
                            error_category="path_not_found"
                        )
                        return {
                            "success": False,
                            "error": error_msg
                        }
                
                # Update the folder path in the job metadata to use resolved path
                if isinstance(folder, dict):
                    folder['path'] = resolved_path
                
            # Run the analysis pipeline asynchronously
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                success = loop.run_until_complete(
                    self.analysis_pipeline.process_job(job.job_id)
                )
                
                if success:
                    # Get the results from the repository
                    updated_job = self.repository.get_job(job.job_id)
                    if updated_job and updated_job.results:
                        return {
                            "success": True,
                            "results": updated_job.results,
                            "processing_time": (
                                updated_job.completed_at - updated_job.started_at
                            ).total_seconds() if updated_job.completed_at and updated_job.started_at else 0
                        }
                    else:
                        return {
                            "success": True,
                            "results": None,
                            "message": "Job completed but no results found"
                        }
                else:
                    # Pipeline failed - mark job as failed
                    self.repository.update_job_status(
                        job.job_id,
                        "failed",
                        error_message="Analysis pipeline failed",
                        error_category="processing_error"
                    )
                    return {
                        "success": False,
                        "error": "Analysis pipeline failed",
                        "results": None
                    }
                    
            finally:
                loop.close()
                
        except Exception as e:
            self.logger.error(f"Job processing failed for {job.job_id}: {e}", exc_info=True)
            
            # CRITICAL FIX: Mark job as FAILED, not completed
            try:
                self.repository.update_job_status(
                    job.job_id,
                    "failed",
                    error_message=str(e),
                    error_category="processing_error"
                )
            except Exception as update_error:
                self.logger.error(f"Failed to update job status to failed: {update_error}")
            
            return {
                "success": False,
                "error": str(e),
                "results": None
            }
            
    def _on_progress_update(self, job_id: str, progress: float, current_task: str) -> None:
        """Handle progress updates from the analysis pipeline."""
        try:
            # The repository update is already handled by the pipeline
            # This callback can be used for additional notifications (e.g., WebSocket)
            self.logger.debug(f"Job {job_id} progress: {progress:.1f}% - {current_task}")
            
        except Exception as e:
            self.logger.warning(f"Failed to handle progress update for job {job_id}: {e}")
            
    def get_processing_estimate(self, comic_folders: list) -> Dict[str, Any]:
        """Get processing time estimate for a batch of comic folders."""
        try:
            if not self._initialized:
                return {
                    "can_process": False,
                    "error": "Processor not initialized"
                }
                
            return self.analysis_pipeline.get_processing_estimate(comic_folders)
            
        except Exception as e:
            self.logger.error(f"Failed to get processing estimate: {e}")
            return {
                "can_process": False,
                "error": str(e)
            }
            
    def get_status(self) -> Dict[str, Any]:
        """Get current processor status."""
        try:
            model_status = {
                "model_loaded": self.model_manager.is_model_loaded(),
                "model_status": self.model_manager.get_model_status().value,
                "model_info": None
            }
            
            if self.model_manager.is_model_loaded():
                model_info = self.model_manager.get_current_model_info()
                if model_info:
                    model_status["model_info"] = {
                        "name": model_info.name,
                        "type": model_info.model_type.value,
                        "quantization": model_info.quantization,
                        "vision_enabled": model_info.vision_enabled
                    }
                    
            memory_usage = self.model_manager.get_memory_usage()
            
            return {
                "initialized": self._initialized,
                "model_status": model_status,
                "memory_usage": memory_usage,
                "hardware_backend": (
                    self.hardware_manager.get_primary_backend().backend_type.value
                    if self.hardware_manager.get_primary_backend() else "unknown"
                )
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get processor status: {e}")
            return {
                "initialized": self._initialized,
                "error": str(e)
            }
            
    def cleanup(self) -> None:
        """Clean up processor resources."""
        try:
            self.logger.info("Cleaning up AI job processor...")
            
            # Clean up analysis pipeline
            if hasattr(self, 'analysis_pipeline'):
                self.analysis_pipeline.cleanup()
                
            # Clean up model manager
            if hasattr(self, 'model_manager'):
                self.model_manager.cleanup()
                
            self._initialized = False
            self.logger.info("AI job processor cleanup completed")
            
        except Exception as e:
            self.logger.warning(f"Error during processor cleanup: {e}")


# Global processor instance
_ai_job_processor: Optional[AIJobProcessor] = None


def get_ai_job_processor() -> AIJobProcessor:
    """Get global AI job processor instance."""
    global _ai_job_processor
    if _ai_job_processor is None:
        _ai_job_processor = AIJobProcessor()
    return _ai_job_processor


def create_job_processor_function():
    """Create a job processor function for the job queue."""
    processor = get_ai_job_processor()
    
    def process_job_wrapper(job: JobMetadata) -> Dict[str, Any]:
        """Wrapper function that matches the job queue processor signature."""
        return processor.process_job(job)
        
    return process_job_wrapper