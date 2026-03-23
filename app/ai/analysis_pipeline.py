"""Analysis pipeline for processing comic jobs."""

import logging
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.schemas import (
    JobStatus, AnalysisResult, ComicAnalysis, Scene, 
    ProcessingOptions, AnalysisDepth, ModelInfo
)
from app.repository import JobRepository, get_job_repository
from .image_analyzer import ComicImageAnalyzer, BatchAnalysisResult
from .model_manager import ModelManager

logger = logging.getLogger(__name__)


class AnalysisPipeline:
    """Manages the complete analysis pipeline for comic processing jobs."""
    
    def __init__(self, model_manager: ModelManager, repository: JobRepository, 
                 max_workers: int = 1):
        self.model_manager = model_manager
        self.repository = repository
        self.image_analyzer = ComicImageAnalyzer(model_manager)
        self.max_workers = max_workers
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.logger = logging.getLogger(__name__)
        
        # Progress callback for real-time updates
        self.progress_callback: Optional[Callable[[str, float, str], None]] = None
        
    def set_progress_callback(self, callback: Callable[[str, float, str], None]) -> None:
        """Set callback function for progress updates."""
        self.progress_callback = callback
        
    def _update_progress(self, job_id: str, progress: float, current_task: str,
                        current_image: str = None, images_processed: int = 0,
                        total_images: int = 0, current_folder: str = None,
                        folders_processed: int = 0) -> None:
        """Update job progress with detailed information."""
        try:
            # Update database - convert progress from 0-100 to 0.0-1.0 for consistency
            progress_normalized = progress / 100.0
            self.repository.update_job_progress(job_id, progress_normalized)
            
            # Update current task and detailed progress metadata
            metadata = {
                "current_task": current_task,
                "current_image": current_image,
                "images_processed": images_processed,
                "total_images": total_images,
                "current_folder": current_folder,
                "folders_processed": folders_processed,
                "last_update": datetime.now().isoformat()
            }
            
            self.repository.update_job_status(job_id, None, current_task=current_task, custom_metadata=metadata)
            
            # Call progress callback if set
            if self.progress_callback:
                self.progress_callback(job_id, progress, current_task)
                
        except Exception as e:
            self.logger.warning(f"Failed to update progress for job {job_id}: {e}")
            
    async def process_job(self, job_id: str) -> bool:
        """Process a complete analysis job."""
        try:
            self.logger.info(f"Starting analysis pipeline for job {job_id}")
            
            # Get job details
            job = self.repository.get_job(job_id)
            if not job:
                self.logger.error(f"Job {job_id} not found")
                return False
                
            # Update job status to processing
            self.repository.update_job_status(job_id, JobStatus.PROCESSING)
            self._update_progress(job_id, 0.0, "Initializing analysis")
            
            # Validate model is loaded
            if not self.model_manager.is_model_loaded():
                error_msg = "No AI model loaded for analysis"
                self.logger.error(error_msg)
                self.repository.update_job_status(job_id, JobStatus.FAILED, error_msg)
                return False
                
            model_info = self.model_manager.get_current_model_info()
            if not (model_info and model_info.vision_enabled):
                error_msg = "Current model does not support vision analysis"
                self.logger.error(error_msg)
                self.repository.update_job_status(job_id, JobStatus.FAILED, error_msg)
                return False
                
            # Get comic folders to process
            comic_folders = self.repository.get_job_comic_folders(job_id)
            if not comic_folders:
                error_msg = "No comic folders found for job"
                self.logger.error(error_msg)
                self.repository.update_job_status(job_id, JobStatus.FAILED, error_msg)
                return False
                
            self._update_progress(job_id, 5.0, f"Processing {len(comic_folders)} comic folders",
                                total_images=sum(f.get("image_count", 0) for f in comic_folders),
                                current_folder=None, folders_processed=0)
            
            # Process each comic folder
            comic_analyses = []
            total_folders = len(comic_folders)
            total_images_all = sum(f.get("image_count", len(f.get("file_paths", []))) for f in comic_folders)
            images_processed_total = 0
            
            for i, folder_info in enumerate(comic_folders):
                try:
                    # Check for cancellation
                    if self.repository.is_job_cancelled(job_id):
                        self.logger.info(f"Job {job_id} was cancelled")
                        self.repository.update_job_status(job_id, JobStatus.CANCELLED)
                        return False
                        
                    folder_name = folder_info.get("name", f"folder_{i}")
                    folder_images = len(folder_info.get("file_paths", []))
                    
                    self._update_progress(
                        job_id, 
                        5.0 + (i * 80.0 / total_folders), 
                        f"Analyzing folder: {folder_name}",
                        current_folder=folder_name,
                        folders_processed=i,
                        images_processed=images_processed_total,
                        total_images=total_images_all
                    )
                    
                    # Process this comic folder
                    comic_analysis = await self._process_comic_folder(
                        job_id, folder_info, job.processing_options,
                        progress_callback=lambda img_name, img_idx, total: self._update_progress(
                            job_id,
                            5.0 + ((i + (img_idx / total)) * 80.0 / total_folders),
                            f"Analyzing: {img_name}",
                            current_image=img_name,
                            current_folder=folder_name,
                            folders_processed=i,
                            images_processed=images_processed_total + img_idx,
                            total_images=total_images_all
                        )
                    )
                    
                    if comic_analysis:
                        comic_analyses.append(comic_analysis)
                        images_processed_total += folder_images
                        self.logger.info(f"Completed analysis for folder: {folder_name}")
                    else:
                        self.logger.warning(f"Failed to analyze folder: {folder_name}")
                        
                except Exception as e:
                    self.logger.error(f"Error processing folder {i}: {e}")
                    continue
                    
            if not comic_analyses:
                error_msg = "No comic folders were successfully analyzed"
                self.logger.error(error_msg)
                self.repository.update_job_status(job_id, JobStatus.FAILED, progress=0.0, error_message=error_msg)
                return False
                
            self._update_progress(job_id, 85.0, "Generating final results")
            
            # Create final analysis result
            analysis_result = self._create_analysis_result(
                job_id, comic_analyses, model_info
            )
            
            # Store results
            self.repository.store_job_results(job_id, analysis_result)
            
            # Update job status to completed
            self.repository.update_job_status(job_id, JobStatus.COMPLETED)
            self._update_progress(job_id, 100.0, "Analysis completed")
            
            self.logger.info(f"Analysis pipeline completed successfully for job {job_id}")
            return True
            
        except Exception as e:
            error_msg = f"Analysis pipeline failed: {str(e)}"
            self.logger.error(error_msg)
            self.repository.update_job_status(job_id, JobStatus.FAILED, error_msg)
            return False
            
    async def _process_comic_folder(self, job_id: str, folder_info: Dict[str, Any], 
                                  processing_options: Dict[str, Any],
                                  progress_callback: callable = None) -> Optional[ComicAnalysis]:
        """Process a single comic folder."""
        try:
            folder_name = folder_info.get("name", "unknown")
            
            # Get image file paths directly from folder_info
            file_paths = folder_info.get("file_paths", [])
            if not file_paths:
                self.logger.warning(f"No file paths found for folder: {folder_name}")
                return None
                
            # Validate that files exist
            image_paths = []
            for file_path in file_paths:
                if file_path and Path(file_path).exists():
                    image_paths.append(file_path)
                else:
                    self.logger.warning(f"File not found: {file_path}")
                    
            if not image_paths:
                self.logger.warning(f"No valid image paths found for folder: {folder_name}")
                return None
                
            # Get analysis depth from processing options
            analysis_depth_str = getattr(processing_options, 'analysis_depth', 'detailed')
            try:
                analysis_depth = AnalysisDepth(analysis_depth_str)
            except ValueError:
                analysis_depth = AnalysisDepth.DETAILED
                
            # Validate images before processing
            validation_result = self.image_analyzer.validate_image_batch(image_paths)
            valid_images = validation_result["valid_images"]
            
            if not valid_images:
                self.logger.warning(f"No valid images found in folder: {folder_name}")
                return None
                
            if validation_result["invalid_images"]:
                self.logger.warning(f"Skipping {len(validation_result['invalid_images'])} invalid images in folder: {folder_name}")
            
            # Create a wrapper function that includes progress reporting
            def analyze_with_progress():
                # Set folder metadata first
                folder_path = folder_info.get("path") or (Path(valid_images[0]).parent if valid_images else None)
                if folder_path:
                    self.image_analyzer.set_folder_metadata(folder_path)
                
                # Analyze images one by one with progress updates
                from app.ai.image_analyzer import ImageAnalysisResult
                image_results = []
                
                for idx, image_path in enumerate(valid_images):
                    img_name = Path(image_path).name
                    
                    # Report progress
                    if progress_callback:
                        try:
                            progress_callback(img_name, idx, len(valid_images))
                        except:
                            pass
                    
                    # Analyze single image
                    result = self.image_analyzer.analyze_single_image(image_path, idx + 1, analysis_depth)
                    if result:
                        image_results.append(result)
                    else:
                        self.logger.warning(f"Failed to analyze image: {image_path}")
                
                if not image_results:
                    return None
                
                # Aggregate results
                batch_result = self.image_analyzer._aggregate_batch_results(image_results, folder_name)
                
                # Enhance with metadata
                if self.image_analyzer._current_metadata:
                    batch_result = self.image_analyzer._enhance_with_metadata(batch_result)
                
                return batch_result
            
            # Run analysis in executor
            batch_result = await asyncio.get_event_loop().run_in_executor(
                self.executor,
                analyze_with_progress
            )
            
            if not batch_result:
                self.logger.error(f"Batch analysis failed for folder: {folder_name}")
                return None
                
            # Convert to ComicAnalysis format
            comic_analysis = self._convert_batch_result_to_comic_analysis(batch_result)
            
            return comic_analysis
            
        except Exception as e:
            self.logger.error(f"Failed to process comic folder: {e}")
            return None
            
    def _convert_batch_result_to_comic_analysis(self, batch_result: BatchAnalysisResult) -> ComicAnalysis:
        """Convert BatchAnalysisResult to ComicAnalysis schema format."""
        try:
            # Convert image results to Scene objects
            scenes = []
            for img_result in batch_result.images:
                scene = Scene(
                    page_number=img_result.page_number,
                    description=img_result.description,
                    setting=img_result.setting,
                    mood=img_result.mood,
                    characters_present=img_result.characters,
                    tags=img_result.tags
                )
                scenes.append(scene)
                
            # Create ComicAnalysis
            comic_analysis = ComicAnalysis(
                folder_name=batch_result.folder_name,
                characters=batch_result.characters,
                scenes=scenes,
                story_summary=batch_result.story_summary,
                tags=batch_result.tags,
                rating=batch_result.content_rating,
                embeddings=None,  # TODO: Implement embeddings generation
                processing_time_seconds=batch_result.total_processing_time_seconds
            )
            
            return comic_analysis
            
        except Exception as e:
            self.logger.error(f"Failed to convert batch result: {e}")
            # Return minimal analysis on error
            return ComicAnalysis(
                folder_name=batch_result.folder_name,
                characters=[],
                scenes=[],
                story_summary="Analysis conversion failed",
                tags=[],
                rating=batch_result.content_rating,
                embeddings=None,
                processing_time_seconds=batch_result.total_processing_time_seconds
            )
            
    def _create_analysis_result(self, job_id: str, comic_analyses: List[ComicAnalysis], 
                              model_info) -> AnalysisResult:
        """Create final AnalysisResult from comic analyses."""
        try:
            # Calculate total processing time
            total_processing_time = sum(
                analysis.processing_time_seconds for analysis in comic_analyses
            )
            
            # Generate overall summary
            summary = self._generate_overall_summary(comic_analyses)
            
            # Convert model_info to ModelInfo schema format
            model_info_schema = ModelInfo(
                model_id=model_info.name,
                name=model_info.name,
                version="1.0",  # TODO: Get actual version
                type=model_info.model_type.value,
                quantization=model_info.quantization,
                size_mb=0,  # TODO: Get actual size
                vram_required_mb=0,  # TODO: Get actual VRAM usage
                parameters=model_info.parameter_count or 0,
                capabilities=["vision", "text"] if model_info.vision_enabled else ["text"],
                is_loaded=True,
                load_time_seconds=None
            )
            
            analysis_result = AnalysisResult(
                job_id=job_id,
                comics=comic_analyses,
                summary=summary,
                total_processing_time_seconds=total_processing_time,
                model_info=model_info_schema
            )
            
            return analysis_result
            
        except Exception as e:
            self.logger.error(f"Failed to create analysis result: {e}")
            # Return minimal result on error
            return AnalysisResult(
                job_id=job_id,
                comics=comic_analyses,
                summary=f"Analysis completed for {len(comic_analyses)} comics",
                total_processing_time_seconds=0.0,
                model_info=ModelInfo(
                    model_id="unknown",
                    name="Unknown Model",
                    version="1.0",
                    type="unknown",
                    quantization="unknown",
                    size_mb=0,
                    vram_required_mb=0,
                    parameters=0,
                    capabilities=[],
                    is_loaded=False
                )
            )
            
    def _generate_overall_summary(self, comic_analyses: List[ComicAnalysis]) -> str:
        """Generate an overall summary for the batch of comics."""
        try:
            if not comic_analyses:
                return "No comics were analyzed"
                
            total_comics = len(comic_analyses)
            total_scenes = sum(len(analysis.scenes) for analysis in comic_analyses)
            total_characters = sum(len(analysis.characters) for analysis in comic_analyses)
            
            # Collect common themes/tags
            all_tags = set()
            for analysis in comic_analyses:
                all_tags.update(analysis.tags)
                
            common_tags = list(all_tags)[:10]  # Top 10 tags
            
            # Generate summary using the model
            context = f"""
Generate a brief summary for a batch of {total_comics} analyzed comics.

Statistics:
- Total comics: {total_comics}
- Total scenes: {total_scenes}
- Total characters: {total_characters}
- Common themes: {', '.join(common_tags[:5])}

Comic titles: {', '.join([analysis.folder_name for analysis in comic_analyses[:5]])}

Generate a 2-3 sentence overall summary:
"""
            
            summary = self.model_manager.generate_text(
                context,
                max_tokens=150,
                temperature=0.7,
                stop=["\n\n", "Statistics:", "Comics:"]
            )
            
            if summary and len(summary.strip()) > 10:
                return summary.strip()
            else:
                # Fallback summary
                return f"Analyzed {total_comics} comics containing {total_scenes} scenes and {total_characters} characters. Common themes include {', '.join(common_tags[:3])}."
                
        except Exception as e:
            self.logger.warning(f"Failed to generate overall summary: {e}")
            return f"Analysis completed for {len(comic_analyses)} comics."
            
    def get_processing_estimate(self, comic_folders: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Estimate processing time and resource requirements."""
        try:
            total_images = 0
            total_size_mb = 0
            
            for folder in comic_folders:
                image_count = folder.get("image_count", 0)
                folder_size = folder.get("total_size_bytes", 0) / (1024 * 1024)
                
                total_images += image_count
                total_size_mb += folder_size
                
            # Estimate processing time (2 seconds per image baseline)
            base_time_per_image = 2.0
            
            # Adjust based on model and hardware
            if self.model_manager.is_model_loaded():
                model_info = self.model_manager.get_current_model_info()
                if model_info:
                    # Faster for smaller quantizations
                    if "Q4" in model_info.quantization:
                        base_time_per_image *= 0.8
                    elif "Q8" in model_info.quantization:
                        base_time_per_image *= 1.2
                        
            estimated_time_seconds = total_images * base_time_per_image
            
            # Estimate memory requirements
            estimated_vram_mb = 0
            estimated_ram_mb = 0
            
            if self.model_manager.is_model_loaded():
                memory_usage = self.model_manager.get_memory_usage()
                estimated_vram_mb = memory_usage.get("estimated_memory_mb", 4096)
                estimated_ram_mb = total_size_mb + 1024  # Image data + overhead
                
            return {
                "total_images": total_images,
                "total_size_mb": total_size_mb,
                "estimated_time_seconds": estimated_time_seconds,
                "estimated_time_minutes": estimated_time_seconds / 60,
                "estimated_vram_mb": estimated_vram_mb,
                "estimated_ram_mb": estimated_ram_mb,
                "can_process": self.model_manager.is_model_loaded(),
                "warnings": self._get_processing_warnings(total_images, total_size_mb, estimated_time_seconds)
            }
            
        except Exception as e:
            self.logger.error(f"Failed to estimate processing requirements: {e}")
            return {
                "total_images": 0,
                "total_size_mb": 0,
                "estimated_time_seconds": 0,
                "estimated_time_minutes": 0,
                "estimated_vram_mb": 0,
                "estimated_ram_mb": 0,
                "can_process": False,
                "warnings": [f"Estimation failed: {str(e)}"]
            }
            
    def _get_processing_warnings(self, total_images: int, total_size_mb: float, 
                               estimated_time_seconds: float) -> List[str]:
        """Get warnings about processing requirements."""
        warnings = []
        
        try:
            # Check image count
            if total_images > 100:
                warnings.append(f"Large batch: {total_images} images may take significant time")
                
            # Check file size
            if total_size_mb > 1024:  # 1GB
                warnings.append(f"Large files: {total_size_mb:.1f}MB may require significant memory")
                
            # Check estimated time
            if estimated_time_seconds > 300:  # 5 minutes
                warnings.append(f"Long processing time: estimated {estimated_time_seconds/60:.1f} minutes")
                
            # Check model status
            if not self.model_manager.is_model_loaded():
                warnings.append("No AI model loaded - processing will fail")
                
            # Check memory
            memory_usage = self.model_manager.get_memory_usage()
            available_memory = memory_usage.get("system_memory_available_mb", 0)
            if available_memory < 2048:  # 2GB
                warnings.append(f"Low system memory: {available_memory}MB available")
                
        except Exception as e:
            warnings.append(f"Warning check failed: {str(e)}")
            
        return warnings
        
    def cleanup(self) -> None:
        """Clean up pipeline resources."""
        try:
            self.logger.info("Cleaning up analysis pipeline...")
            
            # Shutdown executor
            if self.executor:
                self.executor.shutdown(wait=True)
                
            self.logger.info("Analysis pipeline cleanup completed")
            
        except Exception as e:
            self.logger.warning(f"Pipeline cleanup error: {e}")