"""Benchmark suite for AI processing performance testing."""

import logging
import time
import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import tempfile
import shutil
from PIL import Image
import io
import base64

from .performance_monitor import PerformanceMonitor, BenchmarkResult
from .model_manager import ModelManager
from .image_analyzer import ComicImageAnalyzer
from app.schemas import AnalysisDepth

logger = logging.getLogger(__name__)


class BenchmarkSuite:
    """Comprehensive benchmark suite for AI processing performance."""
    
    def __init__(self, model_manager: ModelManager, performance_monitor: PerformanceMonitor):
        self.model_manager = model_manager
        self.performance_monitor = performance_monitor
        self.image_analyzer = ComicImageAnalyzer(model_manager)
        self.logger = logging.getLogger(__name__)
        
        # Test data directory
        self.test_data_dir = Path(tempfile.gettempdir()) / "ai_benchmark_data"
        self.test_data_dir.mkdir(exist_ok=True)
        
    def run_full_benchmark_suite(self) -> Dict[str, Any]:
        """Run the complete benchmark suite."""
        try:
            self.logger.info("Starting full AI benchmark suite")
            
            # Prepare test data
            if not self._prepare_test_data():
                return {"error": "Failed to prepare test data"}
                
            results = {
                "suite_start_time": time.time(),
                "benchmarks": {},
                "overall_success": True,
                "summary": {}
            }
            
            # Run individual benchmarks
            benchmarks = [
                ("single_image_processing", self._benchmark_single_image_processing),
                ("batch_image_processing", self._benchmark_batch_processing),
                ("chat_response_generation", self._benchmark_chat_response),
                ("memory_usage_test", self._benchmark_memory_usage),
                ("model_loading_performance", self._benchmark_model_loading),
                ("concurrent_processing", self._benchmark_concurrent_processing),
            ]
            
            for benchmark_name, benchmark_func in benchmarks:
                try:
                    self.logger.info(f"Running benchmark: {benchmark_name}")
                    benchmark_result = benchmark_func()
                    results["benchmarks"][benchmark_name] = benchmark_result
                    
                    if not benchmark_result.get("success", False):
                        results["overall_success"] = False
                        
                except Exception as e:
                    self.logger.error(f"Benchmark {benchmark_name} failed: {e}")
                    results["benchmarks"][benchmark_name] = {
                        "success": False,
                        "error": str(e)
                    }
                    results["overall_success"] = False
                    
            # Generate summary
            results["summary"] = self._generate_benchmark_summary(results["benchmarks"])
            results["suite_duration_seconds"] = time.time() - results["suite_start_time"]
            
            self.logger.info(f"Benchmark suite completed in {results['suite_duration_seconds']:.2f}s")
            return results
            
        except Exception as e:
            self.logger.error(f"Benchmark suite failed: {e}")
            return {"error": str(e), "overall_success": False}
        finally:
            self._cleanup_test_data()
            
    def _prepare_test_data(self) -> bool:
        """Prepare test images and data for benchmarks."""
        try:
            # Create test images of different sizes
            test_images = [
                ("small_image.jpg", (512, 512)),
                ("medium_image.jpg", (1024, 1024)),
                ("large_image.jpg", (2048, 2048)),
            ]
            
            for filename, size in test_images:
                # Create a simple test image
                image = Image.new('RGB', size, color='red')
                
                # Add some simple content to make it more realistic
                from PIL import ImageDraw
                draw = ImageDraw.Draw(image)
                draw.rectangle([size[0]//4, size[1]//4, 3*size[0]//4, 3*size[1]//4], fill='blue')
                draw.ellipse([size[0]//3, size[1]//3, 2*size[0]//3, 2*size[1]//3], fill='green')
                
                # Save image
                image_path = self.test_data_dir / filename
                image.save(image_path, 'JPEG', quality=85)
                
            # Create batch test data
            batch_dir = self.test_data_dir / "batch_test"
            batch_dir.mkdir(exist_ok=True)
            
            for i in range(5):
                image = Image.new('RGB', (800, 600), color=(i*50, 100, 200-i*30))
                draw = ImageDraw.Draw(image)
                draw.text((50, 50), f"Test Image {i+1}", fill='white')
                
                image_path = batch_dir / f"batch_image_{i+1}.jpg"
                image.save(image_path, 'JPEG', quality=85)
                
            self.logger.info("Test data prepared successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to prepare test data: {e}")
            return False
            
    def _cleanup_test_data(self) -> None:
        """Clean up test data."""
        try:
            if self.test_data_dir.exists():
                shutil.rmtree(self.test_data_dir)
            self.logger.info("Test data cleaned up")
        except Exception as e:
            self.logger.warning(f"Failed to cleanup test data: {e}")
            
    def _benchmark_single_image_processing(self) -> Dict[str, Any]:
        """Benchmark single image processing performance."""
        try:
            benchmark_id = self.performance_monitor.start_benchmark("single_image_processing")
            
            if not self.model_manager.is_model_loaded():
                return {
                    "success": False,
                    "error": "No model loaded for testing"
                }
                
            results = {
                "success": True,
                "processing_times": {},
                "memory_usage": {},
                "error_count": 0
            }
            
            # Test different image sizes
            test_images = ["small_image.jpg", "medium_image.jpg", "large_image.jpg"]
            
            for image_name in test_images:
                image_path = self.test_data_dir / image_name
                if not image_path.exists():
                    continue
                    
                try:
                    # Record memory before processing
                    memory_before = self.model_manager.get_memory_usage()
                    
                    # Process image
                    start_time = time.time()
                    result = self.image_analyzer.analyze_single_image(
                        image_path, 1, AnalysisDepth.DETAILED
                    )
                    processing_time = time.time() - start_time
                    
                    # Record memory after processing
                    memory_after = self.model_manager.get_memory_usage()
                    
                    if result:
                        results["processing_times"][image_name] = processing_time
                        results["memory_usage"][image_name] = {
                            "before_mb": memory_before.get("system_memory_available_mb", 0),
                            "after_mb": memory_after.get("system_memory_available_mb", 0),
                            "vram_used_mb": memory_after.get("gpu_memory_used_mb", 0)
                        }
                        
                        # Record performance metric
                        self.performance_monitor.record_metric(
                            "image_processing_time_seconds",
                            processing_time,
                            "seconds",
                            {"image_size": image_name, "analysis_depth": "detailed"}
                        )
                    else:
                        results["error_count"] += 1
                        
                except Exception as e:
                    self.logger.warning(f"Failed to process {image_name}: {e}")
                    results["error_count"] += 1
                    
            # Calculate statistics
            if results["processing_times"]:
                times = list(results["processing_times"].values())
                results["statistics"] = {
                    "average_time_seconds": sum(times) / len(times),
                    "min_time_seconds": min(times),
                    "max_time_seconds": max(times),
                    "total_images": len(times)
                }
                
            # End benchmark
            benchmark_result = self.performance_monitor.end_benchmark(
                benchmark_id, 
                success=(results["error_count"] == 0)
            )
            
            if benchmark_result:
                results["performance_level"] = benchmark_result.performance_level.value
                
            return results
            
        except Exception as e:
            self.logger.error(f"Single image processing benchmark failed: {e}")
            return {"success": False, "error": str(e)}
            
    def _benchmark_batch_processing(self) -> Dict[str, Any]:
        """Benchmark batch processing performance."""
        try:
            benchmark_id = self.performance_monitor.start_benchmark("batch_processing")
            
            if not self.model_manager.is_model_loaded():
                return {
                    "success": False,
                    "error": "No model loaded for testing"
                }
                
            batch_dir = self.test_data_dir / "batch_test"
            if not batch_dir.exists():
                return {
                    "success": False,
                    "error": "Batch test data not found"
                }
                
            # Get all test images
            image_paths = list(batch_dir.glob("*.jpg"))
            if not image_paths:
                return {
                    "success": False,
                    "error": "No test images found"
                }
                
            try:
                # Record memory before processing
                memory_before = self.model_manager.get_memory_usage()
                
                # Process batch
                start_time = time.time()
                batch_result = self.image_analyzer.analyze_comic_batch(
                    image_paths, "test_batch", AnalysisDepth.DETAILED
                )
                processing_time = time.time() - start_time
                
                # Record memory after processing
                memory_after = self.model_manager.get_memory_usage()
                
                if batch_result:
                    # Calculate throughput
                    images_per_second = len(image_paths) / processing_time
                    
                    results = {
                        "success": True,
                        "total_images": len(image_paths),
                        "processing_time_seconds": processing_time,
                        "images_per_second": images_per_second,
                        "average_time_per_image": processing_time / len(image_paths),
                        "memory_usage": {
                            "before_available_mb": memory_before.get("system_memory_available_mb", 0),
                            "after_available_mb": memory_after.get("system_memory_available_mb", 0),
                            "vram_used_mb": memory_after.get("gpu_memory_used_mb", 0)
                        },
                        "analysis_results": {
                            "characters_found": len(batch_result.characters),
                            "scenes_analyzed": len(batch_result.images),
                            "total_tags": len(batch_result.tags)
                        }
                    }
                    
                    # Record performance metrics
                    self.performance_monitor.record_metric(
                        "batch_processing_time_seconds",
                        processing_time,
                        "seconds",
                        {"image_count": len(image_paths), "analysis_depth": "detailed"}
                    )
                    
                    self.performance_monitor.record_metric(
                        "images_per_second",
                        images_per_second,
                        "images/second",
                        {"batch_size": len(image_paths)}
                    )
                    
                else:
                    results = {
                        "success": False,
                        "error": "Batch processing returned no results"
                    }
                    
            except Exception as e:
                results = {
                    "success": False,
                    "error": str(e)
                }
                
            # End benchmark
            benchmark_result = self.performance_monitor.end_benchmark(
                benchmark_id, 
                success=results["success"]
            )
            
            if benchmark_result:
                results["performance_level"] = benchmark_result.performance_level.value
                
            return results
            
        except Exception as e:
            self.logger.error(f"Batch processing benchmark failed: {e}")
            return {"success": False, "error": str(e)}
            
    def _benchmark_chat_response(self) -> Dict[str, Any]:
        """Benchmark chat response generation performance."""
        try:
            benchmark_id = self.performance_monitor.start_benchmark("chat_response_generation")
            
            if not self.model_manager.is_model_loaded():
                return {
                    "success": False,
                    "error": "No model loaded for testing"
                }
                
            test_prompts = [
                "Hello, how are you?",
                "Describe what you see in this comic panel.",
                "What characters are present in this scene?",
                "Analyze the mood and atmosphere of this image.",
                "Generate a brief summary of this comic story."
            ]
            
            results = {
                "success": True,
                "response_times": {},
                "error_count": 0,
                "total_prompts": len(test_prompts)
            }
            
            for i, prompt in enumerate(test_prompts):
                try:
                    start_time = time.time()
                    response = self.model_manager.generate_text(
                        prompt,
                        max_tokens=100,
                        temperature=0.7
                    )
                    response_time = time.time() - start_time
                    
                    if response:
                        results["response_times"][f"prompt_{i+1}"] = response_time
                        
                        # Record performance metric
                        self.performance_monitor.record_metric(
                            "chat_response_time_seconds",
                            response_time,
                            "seconds",
                            {"prompt_length": len(prompt), "max_tokens": 100}
                        )
                    else:
                        results["error_count"] += 1
                        
                except Exception as e:
                    self.logger.warning(f"Failed to generate response for prompt {i+1}: {e}")
                    results["error_count"] += 1
                    
            # Calculate statistics
            if results["response_times"]:
                times = list(results["response_times"].values())
                results["statistics"] = {
                    "average_response_time_seconds": sum(times) / len(times),
                    "min_response_time_seconds": min(times),
                    "max_response_time_seconds": max(times),
                    "successful_responses": len(times)
                }
                
            # End benchmark
            benchmark_result = self.performance_monitor.end_benchmark(
                benchmark_id, 
                success=(results["error_count"] == 0)
            )
            
            if benchmark_result:
                results["performance_level"] = benchmark_result.performance_level.value
                
            return results
            
        except Exception as e:
            self.logger.error(f"Chat response benchmark failed: {e}")
            return {"success": False, "error": str(e)}
            
    def _benchmark_memory_usage(self) -> Dict[str, Any]:
        """Benchmark memory usage patterns."""
        try:
            benchmark_id = self.performance_monitor.start_benchmark("memory_usage_test")
            
            results = {
                "success": True,
                "memory_snapshots": {},
                "peak_usage": {},
                "memory_efficiency": {}
            }
            
            # Take initial memory snapshot
            initial_memory = self.model_manager.get_memory_usage()
            results["memory_snapshots"]["initial"] = initial_memory
            
            # Record initial memory metrics
            if "system_memory_available_mb" in initial_memory:
                self.performance_monitor.record_metric(
                    "memory_usage_mb",
                    initial_memory.get("system_memory_total_mb", 0) - initial_memory.get("system_memory_available_mb", 0),
                    "MB",
                    {"stage": "initial"}
                )
                
            if "gpu_memory_used_mb" in initial_memory:
                self.performance_monitor.record_metric(
                    "vram_usage_mb",
                    initial_memory.get("gpu_memory_used_mb", 0),
                    "MB",
                    {"stage": "initial"}
                )
                
            # Simulate memory-intensive operations
            if self.model_manager.is_model_loaded():
                # Generate multiple responses to test memory accumulation
                for i in range(3):
                    try:
                        response = self.model_manager.generate_text(
                            f"Generate a detailed description of image {i+1}",
                            max_tokens=200
                        )
                        
                        memory_snapshot = self.model_manager.get_memory_usage()
                        results["memory_snapshots"][f"after_generation_{i+1}"] = memory_snapshot
                        
                    except Exception as e:
                        self.logger.warning(f"Memory test generation {i+1} failed: {e}")
                        
            # Take final memory snapshot
            final_memory = self.model_manager.get_memory_usage()
            results["memory_snapshots"]["final"] = final_memory
            
            # Calculate memory efficiency metrics
            if initial_memory and final_memory:
                initial_used = initial_memory.get("system_memory_total_mb", 0) - initial_memory.get("system_memory_available_mb", 0)
                final_used = final_memory.get("system_memory_total_mb", 0) - final_memory.get("system_memory_available_mb", 0)
                
                results["memory_efficiency"] = {
                    "initial_used_mb": initial_used,
                    "final_used_mb": final_used,
                    "memory_increase_mb": final_used - initial_used,
                    "memory_increase_percent": ((final_used - initial_used) / initial_used * 100) if initial_used > 0 else 0
                }
                
            # End benchmark
            benchmark_result = self.performance_monitor.end_benchmark(benchmark_id, success=True)
            
            if benchmark_result:
                results["performance_level"] = benchmark_result.performance_level.value
                
            return results
            
        except Exception as e:
            self.logger.error(f"Memory usage benchmark failed: {e}")
            return {"success": False, "error": str(e)}
            
    def _benchmark_model_loading(self) -> Dict[str, Any]:
        """Benchmark model loading performance."""
        try:
            benchmark_id = self.performance_monitor.start_benchmark("model_loading_performance")
            
            results = {
                "success": True,
                "model_status": self.model_manager.get_model_status().value,
                "loading_metrics": {}
            }
            
            # Get current model info if loaded
            if self.model_manager.is_model_loaded():
                model_info = self.model_manager.get_current_model_info()
                if model_info:
                    results["current_model"] = {
                        "name": model_info.name,
                        "type": model_info.model_type.value,
                        "quantization": model_info.quantization,
                        "vision_enabled": model_info.vision_enabled
                    }
                    
                    # Test model responsiveness
                    start_time = time.time()
                    response = self.model_manager.generate_text("Test", max_tokens=5)
                    response_time = time.time() - start_time
                    
                    results["loading_metrics"]["model_responsiveness_seconds"] = response_time
                    results["loading_metrics"]["model_responsive"] = response is not None
                    
            # Get memory usage with model loaded
            memory_usage = self.model_manager.get_memory_usage()
            results["loading_metrics"]["memory_usage"] = memory_usage
            
            # Record metrics
            if memory_usage.get("estimated_memory_mb"):
                self.performance_monitor.record_metric(
                    "model_memory_usage_mb",
                    memory_usage["estimated_memory_mb"],
                    "MB",
                    {"model_loaded": self.model_manager.is_model_loaded()}
                )
                
            # End benchmark
            benchmark_result = self.performance_monitor.end_benchmark(benchmark_id, success=True)
            
            if benchmark_result:
                results["performance_level"] = benchmark_result.performance_level.value
                
            return results
            
        except Exception as e:
            self.logger.error(f"Model loading benchmark failed: {e}")
            return {"success": False, "error": str(e)}
            
    def _benchmark_concurrent_processing(self) -> Dict[str, Any]:
        """Benchmark concurrent processing capabilities."""
        try:
            benchmark_id = self.performance_monitor.start_benchmark("concurrent_processing")
            
            if not self.model_manager.is_model_loaded():
                return {
                    "success": False,
                    "error": "No model loaded for testing"
                }
                
            results = {
                "success": True,
                "concurrent_requests": 3,
                "request_results": {},
                "timing_analysis": {}
            }
            
            # Test concurrent text generation (simulated)
            # Note: Most models don't support true concurrency, so this tests sequential performance
            prompts = [
                "Describe this scene briefly.",
                "What characters do you see?",
                "Analyze the mood of this image."
            ]
            
            # Sequential processing (simulating concurrent load)
            start_time = time.time()
            
            for i, prompt in enumerate(prompts):
                try:
                    request_start = time.time()
                    response = self.model_manager.generate_text(
                        prompt,
                        max_tokens=50,
                        temperature=0.7
                    )
                    request_time = time.time() - request_start
                    
                    results["request_results"][f"request_{i+1}"] = {
                        "success": response is not None,
                        "response_time_seconds": request_time,
                        "prompt": prompt
                    }
                    
                except Exception as e:
                    results["request_results"][f"request_{i+1}"] = {
                        "success": False,
                        "error": str(e),
                        "prompt": prompt
                    }
                    
            total_time = time.time() - start_time
            
            # Analyze timing
            successful_requests = [r for r in results["request_results"].values() if r["success"]]
            if successful_requests:
                response_times = [r["response_time_seconds"] for r in successful_requests]
                
                results["timing_analysis"] = {
                    "total_time_seconds": total_time,
                    "average_response_time_seconds": sum(response_times) / len(response_times),
                    "successful_requests": len(successful_requests),
                    "failed_requests": len(prompts) - len(successful_requests),
                    "requests_per_second": len(successful_requests) / total_time if total_time > 0 else 0
                }
                
                # Record performance metric
                self.performance_monitor.record_metric(
                    "concurrent_requests_per_second",
                    results["timing_analysis"]["requests_per_second"],
                    "requests/second",
                    {"concurrent_requests": len(prompts)}
                )
                
            # End benchmark
            benchmark_result = self.performance_monitor.end_benchmark(
                benchmark_id, 
                success=(len(successful_requests) > 0)
            )
            
            if benchmark_result:
                results["performance_level"] = benchmark_result.performance_level.value
                
            return results
            
        except Exception as e:
            self.logger.error(f"Concurrent processing benchmark failed: {e}")
            return {"success": False, "error": str(e)}
            
    def _generate_benchmark_summary(self, benchmark_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary of all benchmark results."""
        try:
            summary = {
                "total_benchmarks": len(benchmark_results),
                "successful_benchmarks": 0,
                "failed_benchmarks": 0,
                "performance_levels": {},
                "key_metrics": {},
                "recommendations": []
            }
            
            # Count successes and failures
            for result in benchmark_results.values():
                if result.get("success", False):
                    summary["successful_benchmarks"] += 1
                    
                    # Track performance levels
                    perf_level = result.get("performance_level", "unknown")
                    summary["performance_levels"][perf_level] = summary["performance_levels"].get(perf_level, 0) + 1
                else:
                    summary["failed_benchmarks"] += 1
                    
            # Extract key metrics
            if "single_image_processing" in benchmark_results:
                single_result = benchmark_results["single_image_processing"]
                if single_result.get("statistics"):
                    summary["key_metrics"]["average_image_processing_time"] = single_result["statistics"]["average_time_seconds"]
                    
            if "batch_processing" in benchmark_results:
                batch_result = benchmark_results["batch_processing"]
                if batch_result.get("images_per_second"):
                    summary["key_metrics"]["images_per_second"] = batch_result["images_per_second"]
                    
            if "chat_response_generation" in benchmark_results:
                chat_result = benchmark_results["chat_response_generation"]
                if chat_result.get("statistics"):
                    summary["key_metrics"]["average_chat_response_time"] = chat_result["statistics"]["average_response_time_seconds"]
                    
            # Generate recommendations
            if summary["failed_benchmarks"] > 0:
                summary["recommendations"].append("Some benchmarks failed - check system resources and model configuration")
                
            if "poor" in summary["performance_levels"] or "unacceptable" in summary["performance_levels"]:
                summary["recommendations"].append("Performance issues detected - consider hardware upgrade or model optimization")
                
            if summary["successful_benchmarks"] == summary["total_benchmarks"]:
                summary["recommendations"].append("All benchmarks passed successfully - system is performing well")
                
            return summary
            
        except Exception as e:
            self.logger.error(f"Failed to generate benchmark summary: {e}")
            return {"error": str(e)}
            
    def run_quick_performance_check(self) -> Dict[str, Any]:
        """Run a quick performance check with minimal test data."""
        try:
            self.logger.info("Running quick performance check")
            
            if not self.model_manager.is_model_loaded():
                return {
                    "success": False,
                    "error": "No model loaded for testing"
                }
                
            results = {
                "success": True,
                "checks": {}
            }
            
            # Quick model responsiveness test
            start_time = time.time()
            response = self.model_manager.generate_text("Hello", max_tokens=5)
            response_time = time.time() - start_time
            
            results["checks"]["model_responsiveness"] = {
                "response_time_seconds": response_time,
                "responsive": response is not None,
                "status": "good" if response_time < 2.0 else "slow"
            }
            
            # Quick memory check
            memory_usage = self.model_manager.get_memory_usage()
            results["checks"]["memory_usage"] = {
                "system_memory_available_mb": memory_usage.get("system_memory_available_mb", 0),
                "model_loaded": memory_usage.get("model_loaded", False),
                "status": "good" if memory_usage.get("system_memory_available_mb", 0) > 2048 else "low"
            }
            
            # Overall status
            all_good = (
                results["checks"]["model_responsiveness"]["status"] == "good" and
                results["checks"]["memory_usage"]["status"] == "good"
            )
            
            results["overall_status"] = "good" if all_good else "issues_detected"
            
            return results
            
        except Exception as e:
            self.logger.error(f"Quick performance check failed: {e}")
            return {"success": False, "error": str(e)}